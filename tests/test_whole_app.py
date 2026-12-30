"""The real App, from its start to its stop, with every part connected to the others as in use (the other tests build
one part at a time). Only the system is replaced: screen, mouse, keys, text recognition, and Anki, which is a small
collection in memory."""
from __future__ import annotations

import json
import time
import zipfile
from types import SimpleNamespace

import pytest
from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from uyomi import anki, app_dialogs, app_mouse, app_reading, app_tray, app_window, native, overlay, source
from uyomi import app as app_main
from uyomi.app import App
from uyomi.app_base import HK_ANKI, HK_AUTO, HK_CLOSE, HK_LONGER, HK_READ, HK_REGION, HK_SHORTER
from uyomi.capture import Capture
from uyomi.config import Settings
from uyomi.engines import RawLine, RawWord
from uyomi.model import Box

TEXT = "小学校で勉強した。"
WORDS = {"小学校": "しょうがっこう", "小": "しょう", "勉強": "べんきょう"}
GAME, BROWSER = 11, 22                         # numbers of windows
MONITOR = {"left": 0, "top": 0, "width": 800, "height": 600}


class Engine:
    """Reads the same sentence everywhere, 60 pixels per character."""
    name = "fake"

    def recognize(self, image):
        return [RawLine(TEXT, Box(40 + 30 * len(TEXT), 120, 60 * len(TEXT), 50),
                        [RawWord(c, Box(70 + 60 * i, 120, 50, 50)) for i, c in enumerate(TEXT)])]


class Hotkeys:
    def __init__(self, callback):
        self.on, self.callback = {}, callback

    def start(self):
        pass

    def stop(self):
        self.on.clear()

    def register(self, hid, spec):
        self.on[hid] = spec
        return True

    def unregister(self, hid):
        self.on.pop(hid, None)

    def press(self, hid):
        assert hid in self.on
        self.callback(hid)


class Collection:
    """Anki, as far as adding a card needs it."""
    def __init__(self):
        self.models, self.notes = {}, []

    def answer(self, action, p):
        if action == "modelNames":
            return list(self.models)
        if action == "createModel":
            self.models[p["modelName"]] = list(p["inOrderFields"])
        if action == "modelFieldNames":
            return self.models[p["modelName"]]
        if action == "canAddNotesWithErrorDetail":
            return [{"canAdd": True}]
        if action == "addNote":
            self.notes.append(p["note"])
            return len(self.notes)
        if action == "findNotes":
            return list(range(1, len(self.notes) + 1))
        if action == "notesInfo":
            return [{"noteId": i, "modelName": self.notes[i - 1]["modelName"],
                     "fields": {k: {"value": v} for k, v in self.notes[i - 1]["fields"].items()}} for i in p["notes"]]
        if action == "deckNames":
            return ["Default", "Uyomi"]
        return None


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    world = SimpleNamespace(mouse=(700, 500), screen=Image.new("RGB", (800, 600), "white"), read=[], told=[],
                            front=None, frames={})       # window in front; {number: frame} of those open
    collection = Collection()

    def capture(region):
        world.read.append(region)
        l, t, w, h = region
        return Capture(world.screen.crop((l, t, l + w, t + h)), l, t)

    def toaster(*_args, **_kw):
        return SimpleNamespace(show=lambda text, error, expire_s=None: world.told.append(text) or True)
    for name, value in (("HotkeyThread", Hotkeys), ("MouseLayer", None), ("ScrollWatcher", None), ("Toaster", toaster)):
        monkeypatch.setattr(app_main, name, value)
    monkeypatch.setattr(app_tray, "MouseLayer", None)
    for part in (app_reading, app_mouse):
        monkeypatch.setattr(part, "cursor_pos", lambda: world.mouse)
    monkeypatch.setattr(app_mouse, "key_down", lambda vk: False)
    monkeypatch.setattr(app_reading, "mss_monitor_at", lambda x, y: (1, MONITOR))
    monkeypatch.setattr(app_reading, "window_rect_at", lambda x, y: world.frames.get(GAME))
    monkeypatch.setattr(app_window, "window_at", lambda x, y: GAME if GAME in world.frames else None)
    monkeypatch.setattr(app_window, "front_window", lambda: world.front)
    monkeypatch.setattr(app_window, "same_window", lambda a, b: a == b)
    monkeypatch.setattr(app_window, "window_frame", world.frames.get)
    monkeypatch.setattr(app_reading, "capture_screen", capture)
    monkeypatch.setattr(app_reading, "open_engine", lambda wanted: (Engine(), None))
    monkeypatch.setattr(app_dialogs, "autostart_enabled", lambda: False)
    monkeypatch.setattr(overlay, "exclude_from_capture", lambda *a, **k: True)
    monkeypatch.setattr(overlay, "keep_passive", lambda *a, **k: None)
    monkeypatch.setattr(native, "bring_to_front", lambda: None, raising=False)
    monkeypatch.setattr(anki.AnkiClient, "listening", lambda self: True)
    monkeypatch.setattr(anki.AnkiClient, "invoke_slow", lambda self, action, timeout, **p: collection.answer(action, p))
    monkeypatch.setattr(Settings, "save", lambda self, path=None: None)
    monkeypatch.setattr(App, "_tidy_dictionaries", lambda self: None)       # 20 s later: the test is over
    with zipfile.ZipFile(tmp_path / "words.zip", "w") as z:
        z.writestr("index.json", json.dumps({"title": "Jitendex", "format": 3}))
        z.writestr("term_bank_1.json", json.dumps([[term, reading, "n", "", 5, [f"meaning of {term}"], i, ""]
                                                   for i, (term, reading) in enumerate(WORDS.items())]))
    source.local_dictionary().store.import_zip(tmp_path / "words.zip")
    a = App(Settings(language="fr", setup_shown=True, hover_delay_ms=0))
    a.dev, a.world, a.collection = True, world, collection
    a._register_hotkeys()
    yield a
    a.close_overlay()
    a.shutdown()
    a.qapp.focusChanged.disconnect(a._on_focus_changed)
    for timer in (a.poll, a.watch, a.click_reread, a.window_watch, a.known_timer, a.links_timer):
        timer.stop()
    for pool in (a.ocr_pool, a.lookup_pool, a.anki_pool, a.audio_pool, a.links_pool):
        pool.shutdown(wait=True)                         # none goes on with the real Anki once the test is over


def wait(condition, seconds=10.0):
    """Lets Qt and the threads work until `condition` is true."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return False


def hover(app, word):
    app.world.mouse = (70 + 60 * TEXT.index(word), 120)
    assert wait(lambda: app.shown is not None and app.shown.word[0] == word and app.overlay.has_popup)


def test_a_word_is_read_looked_up_and_added_to_anki(app):
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active), app.world.told
    hover(app, "勉強")
    hover(app, "小学校")
    app.hotkeys.press(HK_SHORTER)
    assert app.shown.word == ("小", "しょう")
    app.hotkeys.press(HK_LONGER)
    assert app.shown.word == ("小学校", "しょうがっこう")
    app.hotkeys.press(HK_ANKI)
    assert wait(lambda: app.shown.anki is not None and app.shown.anki.status == "added"), app.shown.anki
    note = app.collection.notes[0]
    assert note["fields"]["Word"] == "小学校" and "勉強した" in note["fields"]["Sentence"]
    hover(app, "勉強")
    hover(app, "小学校")                                   # hovered again: the card says it is already there
    assert wait(lambda: app.shown.anki is not None and app.shown.anki.note_ids == [1])
    app.hotkeys.press(HK_CLOSE)
    assert not app.active and not app.overlay.isVisible() and set(app.hotkeys.on) == {HK_READ, HK_REGION}


def test_the_overlay_goes_away_with_the_text(app):
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active)
    hover(app, "勉強")
    app.world.screen = Image.new("RGB", (800, 600), "black")
    assert wait(lambda: not app.active) and not app.overlay.isVisible()
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active)


def reads(app):
    """Counts the texts recognized from now on."""
    count = []
    app.bridge.ocr_done.connect(lambda *_: count.append(1))
    return count


def test_automatic_mode_reads_again_when_the_screen_changes(app):
    app.s.auto_mode, app.s.auto_delay_ms = True, 300
    done = reads(app)
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active and app.detector is not None)
    start = time.monotonic()
    app.world.screen = Image.new("RGB", (800, 600), "black")
    assert wait(lambda: len(done) == 2 and app.active)
    assert time.monotonic() - start >= 0.3
    assert not wait(lambda: len(done) > 2, 1.5)              # nothing moves any more: no loop
    app.s.auto_hotkey = "ctrl+alt+m"
    app._register_hotkeys()
    app.hotkeys.press(HK_AUTO)                               # off: the next change closes, as without the mode
    app.world.screen = Image.new("RGB", (800, 600), "white")
    assert wait(lambda: not app.active) and not wait(lambda: len(done) > 2, 1.0)


def test_automatic_mode_reads_again_after_a_click_and_escape_stops_it(app):
    app.s.auto_mode, app.s.auto_on_change, app.s.auto_delay_ms = True, False, 200
    done = reads(app)
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active)
    app._close_by_click()
    assert not app.active and wait(lambda: len(done) == 2 and app.active)
    app.hotkeys.press(HK_CLOSE)
    assert not app.active and not wait(lambda: len(done) > 2, 1.0)


def test_automatic_mode_on_changes_only_waits_for_a_slow_game_after_the_click(app):
    app.s.auto_mode, app.s.auto_on_click, app.s.auto_delay_ms = True, False, 0
    done = reads(app)
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active and app.detector is not None)
    app._close_by_click()
    assert not wait(lambda: len(done) > 1, 0.6)              # the click has not changed anything yet
    app.world.screen = Image.new("RGB", (800, 600), "black")
    assert wait(lambda: len(done) == 2 and app.active)


def play(app, **settings):
    """A game read in automatic mode, in its window."""
    for name, value in dict(auto_mode=True, auto_delay_ms=0, **settings).items():
        setattr(app.s, name, value)
    app.world.frames.update({GAME: (0, 0, 700, 500), BROWSER: (0, 0, 800, 600)})
    app.world.front = GAME if app.world.front is None else app.world.front
    done = reads(app)
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active and not app.busy)
    return done


@pytest.mark.parametrize("settings", [{}, {"auto_on_change": False}, {"auto_on_click": False},
                                      {"auto_on_change": False, "text_change": "nothing"}])
def test_automatic_mode_pauses_in_another_window_and_goes_on_when_back(app, settings):
    done = play(app, **settings)
    app.world.front, app.world.screen = BROWSER, Image.new("RGB", (800, 600), "black")    # Alt+Tab
    assert wait(lambda: not app.active and app.linked.away)
    app.world.screen = Image.new("RGB", (800, 600), "white")                              # another page there
    assert not wait(lambda: len(done) > 1, 1.0)
    app.world.front = None                                   # over the taskbar: not back yet
    assert not wait(lambda: len(done) > 1, 0.5)
    app.world.front = GAME
    assert wait(lambda: len(done) == 2 and app.active)
    assert not wait(lambda: len(done) > 2, 1.0)              # read once, not in a loop
    app.world.front = BROWSER
    assert wait(lambda: not app.active)                      # and again


def test_escape_ends_it_even_if_the_window_comes_back(app):
    done = play(app)
    app.hotkeys.press(HK_CLOSE)
    app.world.front = BROWSER
    wait(lambda: False, 0.5)
    app.world.front = GAME
    assert not wait(lambda: len(done) > 1, 1.0) and app.linked is None


def test_turned_off_while_away_it_does_not_start_again(app):
    done = play(app)
    app.world.front = BROWSER
    assert wait(lambda: not app.active)
    app.set_auto_mode(False)
    app.world.front = GAME
    assert not wait(lambda: len(done) > 1, 1.0)


def test_the_area_follows_the_window_and_a_closed_window_is_forgotten(app):
    done = play(app)
    app.world.frames[GAME] = (60, 40, 600, 400)
    assert wait(lambda: len(done) == 2 and app.active)
    assert app.cap_rect == (60, 40, 600, 400)
    app.world.front = BROWSER
    assert wait(lambda: not app.active)
    del app.world.frames[GAME]
    assert wait(lambda: app.linked is None) and not app.window_watch.isActive()


def test_a_fixed_area_moves_with_its_window(app):
    app.s.capture_mode, app.s.region = "region", [100, 300, 400, 100]
    done = play(app)
    app.world.frames[GAME] = (50, 20, 700, 500)
    assert wait(lambda: len(done) == 2 and app.active)
    assert app.cap_rect == (150, 320, 400, 100) and app.s.region == [100, 300, 400, 100]


def test_a_window_read_without_being_in_front_is_followed_all_the_same(app):
    """A video on the second screen, read while the notes keep the keyboard."""
    app.world.front = BROWSER
    done = play(app)
    assert not wait(lambda: not app.active, 1.0)             # not paused by the window already in front
    app.world.front = GAME
    wait(lambda: False, 0.5)
    app.world.front = BROWSER                                # left for good this time
    assert wait(lambda: not app.active) and len(done) == 1


def test_the_option_unchecked_reads_whatever_is_in_front(app):
    done = play(app, auto_window=False)
    app.world.front, app.world.screen = BROWSER, Image.new("RGB", (800, 600), "black")
    assert wait(lambda: len(done) == 2 and app.active)


def test_the_area_drawn_is_read_at_once(app):
    app.hotkeys.press(HK_REGION)

    def mouse(x, y):
        return SimpleNamespace(position=lambda: QPointF(x, y), button=lambda: Qt.MouseButton.LeftButton)
    app._picker.mousePressEvent(mouse(700, 300))
    app._picker.mouseMoveEvent(mouse(20, 40))
    app._picker.mouseReleaseEvent(mouse(20, 40))
    assert wait(lambda: app.active)
    area = (20, 40, 681, 261)
    assert app.s.capture_mode == "region" and tuple(app.s.region) == area and area in app.world.read


def test_the_settings_window_applies_what_is_chosen(app):
    app.open_settings()
    dlg = app._settings_dlg
    dlg.card_senses.setCurrentIndex(dlg.card_senses.findData(5))
    dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
    assert app._settings_dlg is None and app.s.card_senses == 5
    app.hotkeys.press(HK_READ)
    assert wait(lambda: app.active)
    hover(app, "小学校")


def test_it_starts_and_stops(app, monkeypatch):
    monkeypatch.setattr(native, "screen_readable", lambda: True, raising=False)
    app.qapp = SimpleNamespace(exec=lambda: 0, focusChanged=app.qapp.focusChanged)
    assert app.start() == 0
    assert any("Prêt" in text for text in app.world.told) and not app.hotkeys.on
    with pytest.raises(RuntimeError):
        app.ocr_pool.submit(print)                       # its threads take no more work
