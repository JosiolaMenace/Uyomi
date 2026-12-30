"""What happens when things overlap: a read given up and started again, a lookup while the dictionaries change, an
answer of Anki that comes late, a shortcut being typed, an install cut short."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog

from uyomi import app as app_main
from uyomi import app_dialogs, app_mouse, app_reading
from uyomi.anki import AnkiResult
from uyomi.app import App
from uyomi.app_base import HK_READ, HK_REGION, Bridge
from uyomi.app_card import Shown
from uyomi.config import Settings
from uyomi.dictionary import LocalDictionary


class FakePool:
    """Worker whose tasks wait for run()."""

    def __init__(self):
        self.tasks = []

    def submit(self, fn, *args):
        self.tasks.append((fn, args))

    def run(self):
        tasks, self.tasks = self.tasks, []
        for fn, args in tasks:
            fn(*args)


class FakeOverlay:
    excluded, has_popup, selecting, copied, span, hover = True, False, False, False, [], None

    def __init__(self):
        self.banners, self.page, self.cards, self.visible = [], None, [], False

    def cover(self, *a):
        pass

    def set_page(self, page):
        self.page = page

    def show_banner(self, text, ms=0):
        self.banners.append(text)

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def isVisible(self):  # noqa: N802
        return self.visible

    def set_hover(self, char, span, html, vertical, unfolded=None):
        self.cards.append(html)


class Hotkeys:
    def __init__(self):
        self.on = {}

    def register(self, hid, spec):
        self.on[hid] = spec
        return True

    def unregister(self, hid):
        self.on.pop(hid, None)


from uyomi import app_window  # noqa: E402


@pytest.fixture
def app(monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(Settings, "save", lambda self, path=None: None)
    for part in (app_reading, app_mouse):
        monkeypatch.setattr(part, "cursor_pos", lambda: (50, 50))
    monkeypatch.setattr(app_reading, "mss_monitor_at",
                        lambda x, y: (1, {"left": 0, "top": 0, "width": 800, "height": 600}))
    monkeypatch.setattr(app_reading, "window_rect_at", lambda x, y: None)
    monkeypatch.setattr(app_window, "window_at", lambda x, y: None)
    monkeypatch.setattr(app_window, "front_window", lambda: None)
    a = App.__new__(App)
    a.s, a.bridge, a.overlay, a.hotkeys = Settings(), Bridge(), FakeOverlay(), Hotkeys()
    a.ocr_pool, a.lookup_pool, a.anki_pool, a.links_pool = FakePool(), FakePool(), FakePool(), FakePool()
    a.click_reread, a.poll, a.watch = QTimer(), QTimer(), QTimer()
    a.active = a.busy = a._watch_busy = False
    a.page = a.cap = a.cur_key = a.shown = a.sel = a.detector = a._picker = None
    a.lookup_vk = a.sel_vk = None
    a._esc_registered = a._anki_registered = a._adjust_registered = False
    a.cache, a.kanji_cache, a.anki_known, a.seen_dictionaries = {}, {}, {}, []
    a._yomitan_down_until, a._yomitan_error = 0.0, None
    a.links, a._check_links = {"yomitan": None, "anki": None}, lambda: None
    a.told = []
    a.notify = lambda text, error=False: a.told.append(text)
    a.bridge.ocr_done.connect(a._on_ocr_done)
    a.bridge.ocr_failed.connect(a._on_ocr_failed)
    a.bridge.lookup_done.connect(a._on_lookup_done)
    a.bridge.anki_done.connect(a._on_anki_done)
    a.bridge.kanji_done.connect(a._on_kanji_done)
    a.read = []                                    # areas really read, and what the engine answers

    def ocr(rect):
        from PIL import Image

        from uyomi.capture import Capture
        a.read.append(rect)
        return Capture(Image.new("RGB", (800, 600), "white"), 0, 0)
    monkeypatch.setattr(app_reading, "capture_screen", lambda region=None: ocr(region))
    monkeypatch.setattr(app_reading, "ocr_image", lambda image, engine, origin: page("食べ物"))
    a._ensure_engine = lambda: None
    return a


def page(text):
    from uyomi.engines import RawLine, RawWord
    from uyomi.layout import build_page
    from uyomi.model import Box
    words = [RawWord(c, Box(65 + 60 * i, 105, 50, 50)) for i, c in enumerate(text)]
    return build_page([RawLine(text, Box(35 + 30 * len(text), 105, 60 * len(text), 50), words)], 800, 600)


def entry(term, reading, dictionary="Jitendex", length=1):
    return {"headwords": [{"term": term, "reading": reading, "sources": [{"originalText": term}]}],
            "definitions": [{"dictionary": dictionary, "entries": ["meaning"]}], "maxOriginalTextLength": length}


# ------------------------------------------------------------------ reading
def test_a_read_given_up_does_not_block_the_next_one(app):
    app.read_screen()
    app.close_overlay()                                   # Esc before the text recognition had its turn…
    app.read_screen()                                     # … and Alt+S again, at once
    assert app.busy
    app.ocr_pool.run()
    assert len(app.read) == 1                             # the first one was not even started
    assert app.active and app.page is not None and not app.busy


def test_the_result_of_a_read_given_up_is_ignored(app):
    app.read_screen()
    first = app.ocr_pool.tasks.pop()
    app._ensure_engine = app.close_overlay                # Esc while the text is being recognized
    first[0](*first[1])
    assert not app.active and app.page is None and app.overlay.page is None and not app.busy
    app._ensure_engine = lambda: None


def test_a_read_that_fails_closes_the_overlay_and_says_it_once(app):
    """Also for the automatic re-read, whose earlier text is gone: it would otherwise fail again and again."""
    app.read_screen()
    app.ocr_pool.run()
    app._drop_page()                                      # the text changed on the screen: read again
    app.read_screen(auto=True)

    def broken():
        raise RuntimeError("no engine")
    app._ensure_engine = broken
    app.ocr_pool.run()
    assert not app.active and not app.overlay.visible and not app.watch.isActive()
    assert len(app.told) == 1 and "no engine" in app.told[0]


def test_a_text_change_seen_late_does_not_cancel_a_read_asked_by_hand(app):
    app.read_screen()
    app.ocr_pool.run()
    app.watch.stop()
    detector = app.detector = object()
    app.read_screen()                                     # Alt+S over the text that has just changed
    app._on_screen_checked(detector, True)                # the check started before it ends now
    assert app.busy
    app.ocr_pool.run()
    assert app.active and app.page is not None


def test_waiting_for_a_still_text_leaves_the_thread_to_a_new_read(app, monkeypatch):
    monkeypatch.setattr(app_reading, "still", lambda a, b: False)          # text that never stops moving
    detector = app.detector = object()
    app.busy = True                                                    # Alt+S meanwhile
    t = time.monotonic()
    app._settle_task(detector, (0, 0, 10, 10))
    app.busy, app.detector = False, None                               # or closed meanwhile
    app._settle_task(detector, (0, 0, 10, 10))
    assert time.monotonic() - t < 0.6


# ------------------------------------------------------------------ lookups
def test_an_error_card_never_adds_the_word_before_it_to_anki(app):
    app.read_screen()
    app.ocr_pool.run()
    p = app.page
    app.yomitan = SimpleNamespace(term_entries=lambda text: [entry("食べ物", "たべもの", length=3)])
    hit = p.hit(65, 105)
    app.cur_key = (id(hit.block), hit.offset)
    app._lookup(hit)
    app.lookup_pool.run()
    assert app.shown is not None and app.shown.word[0] == "食べ物"
    app._yomitan_down_until, app._yomitan_error = time.monotonic() + 60, RuntimeError("browser closed")
    app._lookup(p.hit(185, 105))                          # the next word: the browser does not answer
    assert "browser closed" in app.overlay.cards[-1] and app.shown is None
    app.anki_pool.tasks.clear()
    app.add_to_anki()                                     # Alt+A: nothing to add
    assert app.anki_pool.tasks == []


def test_an_answer_of_the_former_dictionaries_is_not_kept(app, monkeypatch):
    app.read_screen()
    app.ocr_pool.run()
    old = SimpleNamespace(term_entries=lambda text: [entry("食", "しょく", "Old")], kanji_entries=lambda c: [])
    new = SimpleNamespace(term_entries=lambda text: [entry("食べ物", "たべもの", "New")], kanji_entries=lambda c: [])
    app.yomitan, app.adder = old, SimpleNamespace(yomitan=old, forget_formats=lambda: None)
    hit = app.page.hit(65, 105)
    app.cur_key = (id(hit.block), hit.offset)
    app._lookup(hit)
    task = app.lookup_pool.tasks.pop()
    monkeypatch.setattr(app_main, "make_source", lambda settings, timeout: new)
    late = []
    app.bridge.lookup_done.disconnect(app._on_lookup_done)
    app.bridge.lookup_done.connect(lambda *a: late.append(a))
    task[0](*task[1])                                     # looked up in the former one…
    app._apply_source()                                   # … the source changes…
    app._on_lookup_done(*late[0])                         # … the answer arrives
    assert app.cache == {} and app.shown is None and app.seen_dictionaries == []
    assert app.cur_key is None                            # the word under the mouse will be looked up again


def test_a_read_that_cannot_start_does_not_block_the_next_ones(app, monkeypatch):
    """No screen for a moment (locked session, monitor unplugged): Alt+S no longer did anything afterwards."""

    def none(x, y):
        raise IndexError("no screen")
    there = app_reading.mss_monitor_at
    monkeypatch.setattr(app_reading, "mss_monitor_at", none)
    app.read_screen()
    assert not app.busy and "no screen" in app.told[-1]
    monkeypatch.setattr(app_reading, "mss_monitor_at", there)
    app.read_screen()
    assert app.busy and len(app.told) == 1


def test_nothing_is_read_under_the_veil_of_the_area_being_drawn(app, monkeypatch):
    closed = []
    app._picker = SimpleNamespace(close=lambda: closed.append(True))
    app.read_screen()
    assert not app.busy and not app.read
    settings_window(app, monkeypatch)                     # opened from the icon's menu: the veil goes away
    assert closed == [True]


# ------------------------------------------------------------------ Anki
def test_a_late_check_does_not_hide_an_addition_in_progress(app):
    hit = page("食べ物").hit(65, 105)
    app.active = True
    app.shown = shown = Shown(None, hit, "食べ物", [entry("食べ物", "たべもの")])
    shown.anki = AnkiResult("adding")
    app._on_anki_done(shown, AnkiResult("present", source="Basic", note_ids=[1]))
    assert shown.anki.status == "adding"                  # otherwise ＋ would add it a second time
    app._on_anki_done(shown, AnkiResult("added", source="Uyomi", note_ids=[2]))
    assert shown.anki.status == "added"


def two_matches(app):
    """Card of 食べ物, the wheel can shorten it to 食べ."""
    hit = page("食べ物").hit(65, 105)
    app.active = True
    app.shown = Shown(None, hit, "食べ物", [{**entry(term, reading), "maxOriginalTextLength": len(term)}
                                            for term, reading in (("食べ物", "たべもの"), ("食べ", "たべ"))])
    return app.shown


def test_the_answer_of_anki_is_for_the_word_asked_about(app):
    """The wheel changed the card's word before Anki answered: ✓ (and the addition itself) went to the other word."""
    shown, asked = two_matches(app), []
    app.adder = SimpleNamespace(
        probe=lambda term, reading, kana=False: AnkiResult("present" if term == "食べ物" else "absent", source="Basic"),
        add=lambda lookup, block, offset, length, entries, force=False, kana=False: asked.append(
            (lookup, length, entries[0]["headwords"][0]["term"])) or AnkiResult("added", source="Uyomi", note_ids=[5]))
    late = []
    app.bridge.anki_done.disconnect(app._on_anki_done)
    app.bridge.anki_done.connect(lambda *a: late.append(a))
    app._probe_task(shown)                                # is 食べ物 in Anki?…
    app.adjust_match(-1)                                  # … the wheel shows 食べ…
    assert shown.word[0] == "食べ"
    app._on_anki_done(*late.pop())                        # … the answer arrives
    assert shown.anki is None and set(app.anki_known) == {("食べ物", "たべもの")}
    app.adjust_match(+1)
    assert shown.anki.status == "present"                 # back on 食べ物: its ✓

    app.anki_known.clear()
    shown.anki, app.anki_pool.tasks = None, []
    app.add_to_anki()
    app.adjust_match(-1)                                  # changed before the addition even starts
    app.anki_pool.run()
    assert asked == [("食べ物", 3, "食べ物")]
    result = next(a for a in late if a[1].status == "added")
    app._on_anki_done(*result)
    assert shown.anki is None and app.anki_known[("食べ物", "たべもの")].note_ids == [5]


def test_an_addition_that_failed_is_told_even_when_its_card_is_gone(app):
    shown = two_matches(app)
    app.adder = SimpleNamespace(add=lambda *a, **k: AnkiResult("error", "Anki is closed"))
    app.add_to_anki()
    app.anki_pool.run()
    assert shown.anki.message == "Anki is closed" and not app.told          # on the card
    app.add_to_anki()
    app.shown = None                                      # the mouse left the word before the answer
    app.anki_pool.run()
    assert app.told == ["« 食べ物 » n'a pas été ajouté à Anki : Anki is closed"]


# ------------------------------------------------------------------ kanji
def test_readings_of_the_kanji_belong_to_the_word_shown(app):
    kanji = {"食": {"character": "食", "onyomi": ["ショク"], "kunyomi": [], "definitions": ["eat"]},
             "物": {"character": "物", "onyomi": ["ブツ"], "kunyomi": [], "definitions": ["thing"]}}
    hit = page("食べ物").hit(65, 105)
    app.active, app.cur_key, app.yomitan = True, None, SimpleNamespace(kanji_entries=lambda c: [kanji[c]])
    app.shown = shown = Shown(None, hit, "食べ物", [entry("物", "もの"), entry("食", "しょく")])
    app.toggle_kanji()                                    # readings of 物 asked for…
    app._select_entry(shown, shown.all_entries[1])        # … another word chosen before they arrive
    former, own = app.lookup_pool.tasks
    app.lookup_pool.tasks = []
    former[0](*former[1])
    assert shown.kanji is None and "ブツ" not in app.overlay.cards[-1]
    own[0](*own[1])
    assert set(shown.kanji) == {"食"} and "ショク" in app.overlay.cards[-1]


def test_a_kanji_without_reading_says_so_and_a_failure_is_tried_again(app):
    shown = two_matches(app)

    def closed(c):
        raise OSError("closed")
    app.yomitan = SimpleNamespace(kanji_entries=closed)
    app.toggle_kanji()
    app.lookup_pool.run()
    app.yomitan = SimpleNamespace(kanji_entries=lambda c: [])      # no kanji dictionary
    app.toggle_kanji()                                             # the very next click asks again
    assert app.lookup_pool.tasks and not app.overlay.banners
    app.lookup_pool.run()
    assert "KANJIDIC" in app.overlay.banners[-1] and not shown.kanji_open


# ------------------------------------------------------------------ settings
def settings_window(app, monkeypatch, **kwargs):
    monkeypatch.setattr(app_dialogs, "autostart_enabled", lambda: False)
    monkeypatch.setattr(app_dialogs, "set_autostart", lambda on: None)
    app._refresh_menu = lambda: None
    app.overlay.popup = SimpleNamespace(set_style=lambda *a: None)
    app._selftest, app.layer = False, None
    app.bridge.settings_lists.connect(app._on_settings_lists)
    app._known_dictionaries = lambda ask_yomitan=True: ["Jitendex.org", "JMdict"] if ask_yomitan else ["Jitendex.org"]
    asked = []
    app.adder = SimpleNamespace(
        yomitan=None, forget_formats=lambda: None, known=SimpleNamespace(query="deck:*"),
        formats=lambda refresh=False: asked.append("formats") or [{"name": "Expression"}],
        anki=SimpleNamespace(listening=lambda: True, invoke=lambda action: asked.append(action) or [
            "Default", "Japanese", "Japanese::Vocab"]))
    app.yomitan = SimpleNamespace(listening=lambda: True)
    app.s = Settings(dictionary_source="yomitan", **kwargs)
    app._register_hotkeys()
    app.open_settings()
    return app._settings_dlg, asked


def test_the_settings_open_before_anki_and_yomitan_answer(app, monkeypatch):
    dlg, asked = settings_window(app, monkeypatch, anki_deck="Mine", anki_known_query="deck:Japanese")
    assert dlg.isVisible() and asked == []                # nothing asked in the interface's thread
    dlg.anki_deck.setEditText("Typed meanwhile")
    dlg.backup_dict.setCurrentIndex(dlg.backup_dict.findData("Jitendex.org"))
    app.links_pool.run()
    assert dlg.anki_format.findData("Expression") > 0 and dlg.anki_deck.findText("Japanese::Vocab") > 0
    assert dlg.anki_deck.currentText() == "Typed meanwhile"            # the choices made meanwhile stay
    assert dlg.backup_dict.currentData() == "Jitendex.org" and dlg.main_dict.findData("JMdict") > 0
    assert dlg.known_decks.checked_decks() == ["Japanese"] and "Japanese::Vocab" in dlg.known_decks._items
    dlg._accept()
    assert app.s.anki_deck == "Typed meanwhile" and app.s.anki_known_query == "deck:Japanese"


def test_answers_for_a_settings_window_already_closed_are_ignored(app, monkeypatch):
    dlg, _ = settings_window(app, monkeypatch)
    dlg.reject()
    app.links_pool.run()
    assert app._settings_dlg is None


def test_a_shortcut_applied_while_its_field_is_in_use_stays_paused(app, monkeypatch):
    dlg, _ = settings_window(app, monkeypatch)
    from PySide6.QtGui import QKeySequence
    app._on_focus_changed(None, dlg.read_key)             # typing a shortcut: the global ones are paused
    assert not {HK_READ, HK_REGION} & set(app.hotkeys.on)
    dlg.read_key.setKeySequence(QKeySequence("Alt+R"))
    dlg.apply_button.click()                              # Mac: the button does not take the focus
    assert app.s.hotkey == "alt+r" and not {HK_READ, HK_REGION} & set(app.hotkeys.on)
    app._on_focus_changed(dlg.read_key, dlg.mode)
    assert app.hotkeys.on[HK_READ] == "alt+r"
    dlg.reject()


def test_settings_that_cannot_be_saved_are_told_and_still_used(app, monkeypatch):
    dlg, _ = settings_window(app, monkeypatch)

    def full(self, path=None):
        raise OSError("No space left on device")
    monkeypatch.setattr(Settings, "save", full)
    dlg.card_width.setValue(130)
    dlg._accept()
    assert app.s.card_width == 130 and "No space left on device" in app.told[-1]


# ------------------------------------------------------------------ first install
class SlowInstaller:
    """Installer whose files are done one by one, by the test."""

    def __init__(self, local, progress, finished, step):
        self.waiting, self.busy, self.last_failed, self.finished, self.step = [], True, [], finished, step

    def add(self, names):
        self.waiting += names

    def done(self, title=None, error=None):
        self.waiting.pop(0)
        self.step()
        if not self.waiting:
            self.finished([title] if title else [], [error] if error else [])


@pytest.fixture
def installing(app, monkeypatch, tmp_path):
    from uyomi import source, welcome
    local = LocalDictionary(tmp_path / "d.sqlite")
    monkeypatch.setattr(source, "_local", local)
    monkeypatch.setattr(welcome, "Installer", SlowInstaller)
    app.yomitan, app.adder = local, SimpleNamespace(yomitan=local, forget_formats=lambda: None)
    app.bridge.installed.connect(app._on_installed)
    app.bridge.install_step.connect(app._save_pending)
    yield app
    local.store.close()


def test_an_install_cut_short_goes_on_at_the_next_start(installing, monkeypatch):
    from uyomi.dictionary_ui import BASE_DICTIONARIES
    app = installing
    app.install_dictionaries([*BASE_DICTIONARIES, "JMdict_french.zip"])
    assert app.s.pending_dictionaries == [*BASE_DICTIONARIES, "JMdict_french.zip"]
    app._installer.done()                                 # the first one is in; then the computer is turned off
    left = app.s.pending_dictionaries
    assert left == [*BASE_DICTIONARIES[1:], "JMdict_french.zip"]

    app._installer, app._second_language = None, ""       # next start
    app.s.setup_shown, app.s.startup_notice = True, False
    app._has_word_dictionary = lambda: True
    app.qapp, app.shutdown = SimpleNamespace(exec=lambda: 0), lambda: None
    later = []
    monkeypatch.setattr(QTimer, "singleShot", lambda ms, fn: later.append(fn))
    monkeypatch.setattr("uyomi.native.screen_readable", lambda: True, raising=False)
    app.start()
    assert len(later) == 1
    later[0]()
    assert app._installer.waiting == left
    for _ in range(2):
        app._installer.done()
    app._installer.done(title="JMdict (French) [2026-12-09]")
    assert app.s.pending_dictionaries == [] and app.s.backup_dictionary == "JMdict (French)"


def test_quitting_with_the_welcome_open_keeps_its_choice(installing):
    app = installing
    app.ocr_pool = FakePool()
    app.open_welcome()
    dlg = app._welcome_dlg
    dlg.language.setCurrentIndex(dlg.language.findData("german"))
    for name in ("ocr_pool", "lookup_pool", "anki_pool", "audio_pool", "links_pool"):
        setattr(app, name, SimpleNamespace(shutdown=lambda **k: None))
    app.hotkeys.stop, app.tray = lambda: None, SimpleNamespace(hide=lambda: None)
    app.shutdown()
    assert app.s.pending_dictionaries == ["JMdict_german.zip"]


def test_the_welcome_opens_at_once_and_shows_later_what_the_screen_needs(installing, monkeypatch):
    from uyomi import setup_check
    app = installing
    checked = []
    row = setup_check.Row("ocr", setup_check.BAD, "Screen", "no <access>", [("Allow", lambda: "asked")])
    monkeypatch.setattr(setup_check, "ocr_row", lambda: checked.append(1) or row)
    app.bridge.recognition_row.connect(app._on_recognition_row)
    app.open_welcome()
    dlg = app._welcome_dlg
    assert dlg.isVisible() and checked == []
    before = dlg.height()
    app.ocr_pool.run()
    from PySide6.QtWidgets import QLabel, QPushButton
    assert any("no &lt;access&gt;" in w.text() for w in dlg.findChildren(QLabel)) and dlg.height() > before
    next(b for b in dlg.findChildren(QPushButton) if b.text() == "Allow").click()
    assert dlg.screen_note.text() == "asked"
    dlg.done(0)
    app._on_recognition_row(row)                          # answered once the window is closed: nothing


def test_the_second_language_reaches_settings_opened_during_the_install(installing, tmp_path, monkeypatch):
    """OK in the settings used to put back "no second language", chosen by the welcome meanwhile."""
    from test_dictionary import FRENCH, TERMS, make_zip

    app = installing
    monkeypatch.setattr(app_dialogs, "autostart_enabled", lambda: False)
    monkeypatch.setattr(app_dialogs, "set_autostart", lambda on: None)
    app._refresh_menu, app.overlay.popup = lambda: None, SimpleNamespace(set_style=lambda *a: None)
    app._selftest, app.layer, app.adder.known = False, None, SimpleNamespace(query="deck:*")
    app.install_dictionaries(["JMdict_french.zip"])
    app.yomitan.installing = True
    app.open_settings()
    dlg = app._settings_dlg
    assert dlg.dict_status.text().startswith("Uyomi installe des dictionnaires")
    app.yomitan.store.import_zip(make_zip(tmp_path / "j.zip", "Jitendex.org [2026-01-01]", TERMS))
    app.yomitan.store.import_zip(make_zip(tmp_path / "f.zip", "JMdict (French) [2026-12-09]", FRENCH))
    app.yomitan.installing = False
    app._installer.done(title="JMdict (French) [2026-12-09]")
    assert dlg.dict_list.count() == 2 and dlg.dict_status.text() == ""
    assert dlg.backup_dict.currentData() == "JMdict (French)"
    dlg._accept()
    assert app.s.backup_dictionary == "JMdict (French)"


def test_a_window_fits_what_it_shows_within_its_screen(monkeypatch):
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

    from uyomi.dialogs import ScrollingPage, fit
    QApplication.instance() or QApplication([])
    dlg, page_ = QDialog(), QWidget()
    label = QLabel("short")
    label.setWordWrap(True)
    QVBoxLayout(page_).addWidget(label)
    QVBoxLayout(dlg).addWidget(ScrollingPage(page_))
    dlg.setMinimumWidth(300)
    fit(dlg)
    dlg.show()
    small = dlg.height()
    label.setText("a much longer text " * 30)
    fit(dlg)
    assert dlg.height() > small and label.height() >= label.heightForWidth(label.width())   # nothing cut
    monkeypatch.setattr(QDialog, "screen", lambda self: SimpleNamespace(
        availableGeometry=lambda: QRect(0, 0, 800, 400)))
    label.setText("a much longer text " * 300)
    fit(dlg)
    assert dlg.frameGeometry().height() <= 400            # small screen: the page scrolls instead
    dlg.done(0)


def test_choices_of_the_menu_are_not_undone_by_ok_in_the_settings(app, monkeypatch):
    from uyomi.settings_ui import SettingsDialog
    dlg, _ = settings_window(app, monkeypatch, capture_mode="window", card_scale=100)
    if not isinstance(dlg, SettingsDialog):
        pytest.fail("a real window is needed here")
    dlg.card_scale.setValue(120)                          # changed in the window
    app.set_capture_mode("screen")                        # and these from the icon's menu
    app.set_cursor_return("pointer")
    app.set_mouse_layer(True)
    app.set_lookup_key("ctrl")
    app._on_region_picked((10, 20, 300, 200))
    assert dlg.mode.currentData() == "region" and "300" in dlg.region_label.text()
    app.adder.audio = None
    assert dlg._collect()
    app._apply_settings(dlg)
    s = app.s
    assert (s.capture_mode, s.cursor_return, s.mouse_layer, s.lookup_key, s.region, s.card_scale) == (
        "region", "pointer", True, "ctrl", [10, 20, 300, 200], 120)


def test_the_key_that_quits_never_reaches_the_game(app):
    """⌘ to look up on an AZERTY Mac: ⌘Q shortens the word. Pressed just after the card is gone, it quit the game (or
    the browser) being read, since the shortcut goes back to the system with the card."""
    from uyomi.app_base import HK_LONGER, HK_SHORTER
    app.s.lookup_key, app.s.shorter_hotkey, app.s.longer_hotkey = "ctrl", "ctrl+q", "ctrl+d"
    app.read_screen()
    app.ocr_pool.run()
    assert app.active and app.hotkeys.on[HK_SHORTER] == "ctrl+q" and HK_LONGER not in app.hotkeys.on
    app._set_adjust_keys(True)
    assert app.hotkeys.on[HK_LONGER] == "ctrl+d"
    app._set_adjust_keys(False)                                          # the card is gone, the overlay is not
    assert app.hotkeys.on[HK_SHORTER] == "ctrl+q" and HK_LONGER not in app.hotkeys.on
    app._on_hotkey(HK_SHORTER)                                           # no word to shorten: nothing happens
    app.s.shorter_hotkey = "q"                                           # another key chosen in the icon's menu
    app.close_overlay()
    assert app.hotkeys.on == {}                                          # and ⌘Q quits again


def test_other_keys_go_back_with_the_card(app):
    from uyomi.app_base import HK_LONGER, HK_SHORTER
    app.s.shorter_hotkey, app.s.longer_hotkey = "q", "d"
    app.read_screen()
    app.ocr_pool.run()
    assert app.active and HK_SHORTER not in app.hotkeys.on
    app._set_adjust_keys(True)
    app._set_adjust_keys(False)
    assert HK_SHORTER not in app.hotkeys.on and HK_LONGER not in app.hotkeys.on
    app.close_overlay()
    assert app.hotkeys.on == {}
