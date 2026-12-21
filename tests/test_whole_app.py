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

from uyomi import anki, app_dialogs, app_mouse, app_reading, app_tray, native, overlay, source
from uyomi import app as app_main
from uyomi.app import App
from uyomi.app_base import HK_ANKI, HK_CLOSE, HK_LONGER, HK_READ, HK_REGION, HK_SHORTER
from uyomi.capture import Capture
from uyomi.config import Settings
from uyomi.engines import RawLine, RawWord
from uyomi.model import Box

TEXT = "小学校で勉強した。"
WORDS = {"小学校": "しょうがっこう", "小": "しょう", "勉強": "べんきょう"}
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
    world = SimpleNamespace(mouse=(700, 500), screen=Image.new("RGB", (800, 600), "white"), read=[], told=[])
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
    monkeypatch.setattr(app_reading, "window_rect_at", lambda x, y: None)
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
    for timer in (a.poll, a.watch, a.click_reread, a.known_timer, a.links_timer):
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
