"""Visual novels: the click that closes the overlay shows the next line; the same area is read again after a moment."""
import json

import pytest

from uyomi.config import Settings


class Timer:
    def __init__(self):
        self.started = None

    def start(self, ms):
        self.started = ms

    def stop(self):
        self.started = None


def make_app(seconds, **kw):
    from uyomi.app import App
    app = App.__new__(App)
    app.s = Settings(auto_mode=bool(seconds), auto_delay_ms=int(seconds * 1000), **kw)
    app.cap_rect = (10, 20, 800, 200)
    app.closed, app.reads = 0, []
    app.close_overlay = lambda: setattr(app, "closed", app.closed + 1)
    app.read_screen = lambda rect=None, auto=False: app.reads.append((rect, auto))
    app.click_reread, app._click_reread_rect = Timer(), None
    app.active = app.busy = False
    app._picker = None
    return app


def test_click_closes_then_reads_the_same_area_again():
    app = make_app(2)
    app._close_by_click()
    assert app.closed == 1 and app.click_reread.started == 2000
    app._reread_after_click()
    assert app.reads == [((10, 20, 800, 200), True)]           # same area, without a message


def test_no_reread_when_off_or_when_already_reading():
    app = make_app(0)
    app._close_by_click()
    assert app.closed == 1 and app.click_reread.started is None
    app = make_app(3)
    app._close_by_click()
    app.active = True                                             # read again by hand meanwhile
    app._reread_after_click()
    assert app.reads == []


def test_no_reread_once_turned_off(tmp_path):
    app = make_app(1)
    app.s.auto_mode = False
    app._close_by_click()
    assert app.closed == 1 and app.click_reread.started is None
    app = make_app(1)
    app._close_by_click()
    app.s.auto_mode = False                                       # turned off just before the re-read
    app._reread_after_click()
    assert app.reads == []
    app.s.save(tmp_path / "s.json")
    again = Settings.load(tmp_path / "s.json")
    assert not again.auto_mode and again.auto_delay_ms == 1000    # its choices are kept


def test_setting_values_are_checked(tmp_path):
    path = tmp_path / "settings.json"
    for wait, kept in ((2300, 2300), (0, 0), (-5, 1000), (10_001, 1000), ("2", 1000)):
        path.write_text(json.dumps({"auto_mode": True, "auto_delay_ms": wait}), encoding="utf-8")
        assert Settings.load(path).auto_delay_ms == kept


@pytest.mark.parametrize("old, new", [
    ({}, (False, True, True, 1000, "close")),
    ({"text_change": "nothing", "click_reread_s": 0}, (False, True, True, 1000, "nothing")),
    ({"text_change": "nothing", "click_reread_s": 1}, (True, False, True, 1000, "nothing")),
    ({"text_change": "reread", "click_reread_s": 0}, (True, True, False, 0, "close")),
    ({"text_change": "reread", "click_reread_s": 3}, (True, True, True, 3000, "close")),
    ({"click_reread_s": "x"}, (False, True, True, 1000, "close")),
])
def test_the_two_options_of_1_4_become_the_automatic_mode(tmp_path, old, new):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(old), encoding="utf-8")
    s = Settings.load(path)
    assert (s.auto_mode, s.auto_on_change, s.auto_on_click, s.auto_delay_ms, s.text_change) == new
    s.save(path)
    assert Settings.load(path) == s                               # only once


def test_no_reread_over_a_window_of_uyomi(monkeypatch):
    from uyomi import app as app_module
    app = make_app(2)
    app._close_by_click()
    app._picker = object()                                        # choosing the fixed area
    app._reread_after_click()
    assert app.reads == []
    app = make_app(2)
    app._close_by_click()
    monkeypatch.setattr(app_module.QApplication, "activeWindow", staticmethod(lambda: object()))   # settings
    app._reread_after_click()
    assert app.reads == []


def test_only_a_click_starts_the_reread_not_the_wheel():
    from uyomi.pointer import WM_MOUSEWHEEL, PointerState

    class Layer:
        left_by_click = False

        def ack(self):
            pass

        def take_left(self):
            return True

    app = make_app(2)
    app.layer = Layer()
    app._on_pointer()
    assert app.closed == 1 and app.click_reread.started is None
    Layer.left_by_click = True
    app._on_pointer()
    assert app.closed == 2 and app.click_reread.started == 2000

    state = PointerState()
    state.pass_clicks = state.pass_wheel = True
    for msg, click in ((WM_MOUSEWHEEL, False), (0x0201, True)):   # 0x0201: left button pressed
        state.engage((5, 5), (0, 0, 100, 100))
        state.handle(msg, (5, 5), 120 << 16)
        assert state.left and state.left_click is click


@pytest.mark.parametrize("changed", [True, False])
def test_only_the_changes_count_a_click_that_changes_nothing_does_not_read_again(changed, monkeypatch):
    from uyomi import app_reading
    from uyomi.app_base import Bridge
    monkeypatch.setattr(app_reading, "CLICK_CHANGE_S", 0.1)
    monkeypatch.setattr(app_reading, "SETTLE_STEP_S", 0.01)
    app = make_app(1.5, auto_on_click=False)
    app.bridge, app._read, before = Bridge(), 4, object()
    app.bridge.closed_checked.connect(app._on_closed_checked)
    app.ocr_pool = type("Pool", (), {"submit": lambda self, fn, *args: fn(*args)})()
    app._has_changed = lambda det, rect: changed and det is before and rect == (10, 20, 800, 200)
    app.detector = before
    app._close_by_click()
    assert app.click_reread.started == 1500
    app._reread_after_click()
    assert app.reads == ([((10, 20, 800, 200), True)] if changed else [])
    app.reads.clear()
    app._on_closed_checked((10, 20, 800, 200), 3, True)           # read by hand, or closed again, meanwhile
    assert app.reads == []


def test_the_shortcut_turns_the_mode_on_and_off_and_says_so():
    from uyomi.app_base import HK_AUTO
    app = make_app(0, auto_on_change=False, auto_on_click=False)
    told, kept = [], []
    app.notify = told.append
    app._keep_choice = lambda: kept.append(app.s.auto_mode)
    app._cancel_selection = lambda: None
    app._on_hotkey(HK_AUTO)
    assert app.s.auto_mode and app.s.auto_on_change and app.s.auto_on_click   # something must make it read again
    app.click_reread.start(1000)
    app._on_hotkey(HK_AUTO)
    assert kept == [True, False] and app.click_reread.started is None         # the read about to start is given up
    assert told[0].startswith("Mode automatique activé") and told[1] == "Mode automatique désactivé"


def test_the_shortcut_is_registered_only_if_there_is_one():
    from uyomi.app_base import HK_AUTO, HK_READ, HK_REGION
    app, asked = make_app(0), []
    app.hotkeys = type("Keys", (), {"register": lambda self, hid, spec: asked.append((hid, spec)) or True})()
    app._register_hotkeys()
    assert [hid for hid, _ in asked] == [HK_READ, HK_REGION]
    app.s.auto_hotkey = "ctrl+alt+m"
    app._register_hotkeys()
    assert asked[-1] == (HK_AUTO, "ctrl+alt+m")
