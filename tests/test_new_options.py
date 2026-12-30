"""Automatic re-read, area around the mouse, delay before the card (simple hover)."""
import json

from PIL import Image, ImageDraw

from uyomi.capture import around_rect, choose_capture_rect
from uyomi.change import ChangeDetector, grid, still
from uyomi.config import Settings

MONITOR = (0, 0, 2560, 1440)


def test_around_the_mouse_is_centered_and_stays_on_screen():
    assert around_rect((1280, 720), 1 / 2, MONITOR) == (640, 360, 1280, 720)
    assert around_rect((10, 10), 1 / 2, MONITOR) == (0, 0, 1280, 720)               # corner: pushed inside
    assert around_rect((2550, 1430), 1 / 3, MONITOR) == (1707, 960, 853, 480)
    assert around_rect((3000, 500), 1 / 2, (2560, 0, 1920, 1080)) == (2560, 230, 960, 540)  # 2nd screen
    zone = around_rect((1280, 720), 1 / 3, MONITOR)
    assert choose_capture_rect("around", MONITOR, None, None, zone) == zone
    assert choose_capture_rect("around", MONITOR, None, None, None) == MONITOR


def test_old_settings_are_carried_over(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"close_when_text_changes": False}), encoding="utf-8")
    assert Settings.load(path).text_change == "nothing"
    path.write_text(json.dumps({"close_when_text_changes": True}), encoding="utf-8")
    assert Settings.load(path).text_change == "close"
    path.write_text(json.dumps({"text_change": "?", "around_size": "?", "hover_delay_ms": -5}), encoding="utf-8")
    s = Settings.load(path)
    assert (s.text_change, s.around_size, s.hover_delay_ms) == ("close", "medium", 200)   # default: 200 ms
    Settings(text_change="nothing", around_size="small", hover_delay_ms=0).save(path)
    s = Settings.load(path)
    assert (s.text_change, s.around_size, s.hover_delay_ms) == ("nothing", "small", 0)


def test_settings_window_saves_the_new_options():
    from PySide6.QtWidgets import QApplication

    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    dlg = SettingsDialog(Settings(lookup_key="shift"), autostart=False)
    assert not dlg.hover_delay.isEnabled() and not dlg.around.isEnabled()   # irrelevant: grayed out
    dlg.lookup.setCurrentIndex(dlg.lookup.findData("none"))
    dlg.mode.setCurrentIndex(dlg.mode.findData("around"))
    assert dlg.hover_delay.isEnabled() and dlg.around.isEnabled()
    dlg.hover_delay.setCurrentIndex(dlg.hover_delay.findData(300))
    dlg.around.setCurrentIndex(dlg.around.findData("large"))
    dlg.text_change.setCurrentIndex(dlg.text_change.findData("nothing"))
    dlg._accept()
    s, _ = dlg.result_settings()
    assert (s.capture_mode, s.around_size, s.hover_delay_ms, s.text_change) == ("around", "large", 300, "nothing")


def _box(text_len=6, cursor=False):
    im = Image.new("RGB", (800, 240), "white")
    d = ImageDraw.Draw(im)
    for i in range(text_len):   # the text "types itself": more and more characters
        d.rectangle([40 + i * 60, 80, 90 + i * 60, 130], fill="black")
    if cursor:                 # small blinking "next" arrow
        d.rectangle([760, 200, 772, 212], fill="black")
    return im


def test_still_waits_for_the_text_to_stop_being_written():
    assert not still(_box(3), _box(4))                 # still typing itself
    assert still(_box(6), _box(6))                     # immobile
    assert still(_box(6), _box(6, cursor=True))        # only the "next" arrow blinks
    assert not still(_box(6), _box(6).resize((400, 120)))


def test_empty_zone_watch_sees_text_arrive():
    blank = Image.new("RGB", (800, 240), "white")
    det = ChangeDetector(blank, grid(blank.size), area_fraction=0.05)
    assert len(grid(blank.size)) == 64 and not det.changed(blank)
    assert det.changed(_box(6))                        # a line of dialogue appears
    assert not det.changed(_box(0, cursor=True))       # a small detail is not enough


class FakeOverlay:
    excluded = True

    def __init__(self):
        self.banners, self.page, self.shown_now = [], None, False

    def set_page(self, page):
        self.page = page

    def show_banner(self, text, ms=0):
        self.banners.append(text)

    def show(self):
        self.shown_now = True


def _app(text_change="reread"):
    from uyomi.app import App
    app = App.__new__(App)
    auto = text_change == "reread"
    app.s = Settings(text_change="close" if auto else text_change, auto_mode=auto, auto_delay_ms=0)
    app.overlay = FakeOverlay()
    app.layer, app.active, app.busy = None, True, True
    app.lookup_vk, app.sel_vk = None, None
    app._esc_registered = app._anki_registered = True
    app.req, app.cur_key, app.shown, app.sel = 0, None, None, None
    app._adjust_registered = False
    from PySide6.QtCore import QTimer
    app.poll, app.watch = QTimer(), QTimer()
    app.closed = []
    app.close_overlay = lambda: app.closed.append(True)
    return app


def _page(chars):
    from uyomi.engines import RawLine, RawWord
    from uyomi.layout import build_page
    from uyomi.model import Box
    if not chars:
        return build_page([], 800, 240)
    words = [RawWord(c, Box(65 + 60 * i, 105, 50, 50)) for i, c in enumerate(chars)]
    return build_page([RawLine(chars, Box(35 + 30 * len(chars), 105, 60 * len(chars), 50), words)], 800, 240)


def test_auto_reread_is_quiet_and_stops_after_empty_reads():
    from PySide6.QtWidgets import QApplication

    from uyomi.app_reading import MAX_EMPTY_REREADS
    from uyomi.capture import Capture
    QApplication.instance() or QApplication([])
    app = _app()
    cap = Capture(_box(3), 0, 0)
    app._auto_read = True
    app._on_ocr_done(_page("今日は"), cap)
    assert app.overlay.banners == [None] and app.detector is not None    # no message for each line of dialogue
    assert app.watch.interval() == 400
    for i in range(MAX_EMPTY_REREADS):               # no more text: keep watching a little, then close
        app.busy = app._auto_read = True
        app._on_ocr_done(_page(""), Capture(Image.new("RGB", (800, 240), "white"), 0, 0))
    assert app.closed == [True] and app._empty_reads == MAX_EMPTY_REREADS


def test_text_change_closes_or_rereads():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    app = _app("close")
    app.busy = False
    app.detector, app._selftest, app.cap_rect = object(), False, (0, 0, 800, 240)
    app._on_screen_checked(app.detector, True)
    assert app.closed == [True]
    app = _app("reread")
    app.busy = False
    app.detector, app._selftest, app.cap_rect = object(), False, (0, 0, 800, 240)
    submitted = []
    app.ocr_pool = type("Pool", (), {"submit": lambda self, *a: submitted.append(a)})()
    app.page = _page("今日は")
    app._on_screen_checked(app.detector, True)
    assert not app.closed and app.page is None and app._watch_busy                    # old text removed
    assert submitted and submitted[0][0] == app._settle_task
    reads = []
    app.read_screen = lambda rect=None, auto=False: reads.append((rect, auto))
    app._on_text_settled(app.detector)
    assert reads == [((0, 0, 800, 240), True)] and not app._watch_busy               # same area, re-read


def test_hover_delay_only_in_simple_hover(monkeypatch):
    from uyomi import app_mouse
    now = [100.0]
    monkeypatch.setattr(app_mouse.time, "monotonic", lambda: now[0])
    app = _app()
    app.s.hover_delay_ms = 200
    assert app._hover_wait("a")                        # the mouse has just arrived
    now[0] += 0.1
    assert app._hover_wait("a")
    now[0] += 0.15
    assert not app._hover_wait("a")                    # stopped long enough: the card comes
    assert app._hover_wait("b")                        # another character: wait again
    app.lookup_vk = 0x10                               # with a key: never a delay
    assert not app._hover_wait("c")


def test_settings_window_mouse_layer_click_and_wheel_options():
    from PySide6.QtWidgets import QApplication

    from uyomi.native import MouseLayer
    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    assert Settings().layer_click_passes and Settings().layer_wheel_passes      # by default: exit in one gesture
    dlg = SettingsDialog(Settings(mouse_layer=True), autostart=False)
    assert dlg.layer_click.isEnabled() and dlg.layer_wheel.isEnabled()
    dlg.close_click.setChecked(False)                    # the click no longer closes: nothing to pass through
    assert not dlg.layer_click.isEnabled() and dlg.layer_wheel.isEnabled()
    dlg.close_click.setChecked(True)
    dlg.mouse_layer.setChecked(False)                    # without the mouse layer: irrelevant
    assert not dlg.layer_click.isEnabled() and not dlg.layer_wheel.isEnabled()
    assert not dlg.cursor_return.isEnabled()
    dlg.mouse_layer.setChecked(True)
    dlg.layer_click.setChecked(False)
    dlg.layer_wheel.setChecked(False)
    dlg._accept()
    s, _ = dlg.result_settings()
    assert (s.layer_click_passes, s.layer_wheel_passes) == (False, False)
    assert dlg._layer_passes() == hasattr(MouseLayer, "take_left")   # shown where the overlay can do it


def test_settings_window_groups_what_goes_together():
    from PySide6.QtWidgets import QApplication, QGroupBox

    from uyomi.native import MouseLayer
    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    dlg = SettingsDialog(Settings(mouse_layer=True), autostart=False)
    tabs = [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())]
    assert tabs == ["Général", "Lecture", "Fiche", "Dictionnaires", "Touches et souris", "Anki"]   # most used first

    def group_of(widget):
        while widget is not None and not isinstance(widget, QGroupBox):
            widget = widget.parentWidget()
        return widget

    if MouseLayer is not None:   # everything that depends on the mouse on the overlay is in its frame, checked in the title
        assert isinstance(dlg.mouse_layer, QGroupBox) and dlg.mouse_layer.isCheckable()
        assert group_of(dlg.cursor_return) is dlg.mouse_layer
        if dlg._layer_passes():
            assert group_of(dlg.layer_click) is dlg.mouse_layer and group_of(dlg.layer_wheel) is dlg.mouse_layer
        dlg.mouse_layer.setChecked(False)
        assert not dlg.cursor_return.isEnabled() and not dlg.layer_click.isEnabled()
        dlg.mouse_layer.setChecked(True)
        assert dlg.cursor_return.isEnabled() and dlg.layer_click.isEnabled()
    assert group_of(dlg.close_click) is group_of(dlg.wheel_adjust)          # click and wheel together
    assert group_of(dlg.lookup) is group_of(dlg.select)                     # lookup and copy
    assert group_of(dlg.autostart) is group_of(dlg.startup_notice)          # startup
    assert group_of(dlg.main_dict) is group_of(dlg.backup_dict)             # the card's dictionaries, together…
    assert dlg.tabs.indexOf(page_of(dlg.main_dict, dlg)) == dlg.tabs.indexOf(page_of(dlg.dict_list, dlg))  # …with the list
    assert dlg.tabs.indexOf(page_of(dlg.read_key, dlg)) == dlg.tabs.indexOf(page_of(dlg.close_click, dlg))  # keys & mouse


def page_of(widget, dlg):
    """The tab (page of dlg.tabs) that holds `widget`."""
    pages = [dlg.tabs.widget(i) for i in range(dlg.tabs.count())]
    while widget is not None and widget not in pages:
        widget = widget.parentWidget()
    return widget


def test_restore_defaults_puts_the_window_back_without_touching_the_rest(monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox

    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    mine = Settings(card_theme="light", lookup_key="ctrl", capture_mode="screen", region=[1, 2, 30, 40],
                    mouse_layer=True, language="fr")
    dlg = SettingsDialog(mine, autostart=True)
    dlg.tabs.setCurrentIndex(2)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    dlg.restore_button.click()                                             # "No": nothing moves
    assert dlg.card_theme.currentData() == "light"
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    dlg.restore_button.click()
    assert (dlg.card_theme.currentData(), dlg.lookup.currentData(), dlg.mode.currentData()) == ("dark", "none", "window")
    assert not dlg.mouse_layer.isChecked() and dlg.language.currentData() == ""   # language: the system's
    assert dlg.tabs.count() == 6 and dlg.tabs.currentIndex() == 2 and dlg.autostart.isChecked()
    assert mine.card_theme == "light"                                       # taken only with OK or Apply
    dlg._accept()
    s, autostart = dlg.result_settings()
    assert (s.card_theme, s.lookup_key, s.region, autostart) == ("dark", "none", [1, 2, 30, 40], True)


def test_the_wait_of_the_automatic_mode_is_kept_and_ends_when_it_is_turned_off(monkeypatch):
    import time

    from uyomi import app_reading
    picture = Image.new("RGB", (80, 24), "white")
    monkeypatch.setattr(app_reading, "capture_screen", lambda region=None: type("C", (), {"image": picture})())
    monkeypatch.setattr(app_reading, "SETTLE_STEP_S", 0.01)
    app, settled = _app(), []
    app.busy, app.detector = False, object()
    app.bridge = type("B", (), {"text_settled": type("S", (), {"emit": lambda self, det: settled.append(det)})()})()
    app.s.auto_delay_ms = 300
    start = time.monotonic()
    app._settle_task(app.detector, (0, 0, 80, 24))
    assert settled == [app.detector] and time.monotonic() - start >= 0.3
    app.s.auto_mode, app.s.auto_delay_ms = False, 10_000
    start = time.monotonic()
    app._settle_task(app.detector, (0, 0, 80, 24))
    assert time.monotonic() - start < 5
    app._on_text_settled(app.detector)
    assert app.closed == [True]                                   # the old text was already gone


def test_automatic_mode_in_the_settings_window():
    from PySide6.QtWidgets import QApplication

    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    dlg = SettingsDialog(Settings(), autostart=False)
    assert not dlg.auto_mode.isChecked() and not dlg.auto_delay.isEnabled() and dlg.text_change.isEnabled()
    dlg.auto_mode.setChecked(True)
    assert dlg.auto_delay.isEnabled() and not dlg.text_change.isEnabled()
    for value in (0, 7, 23, 100):                                 # slider and field always together
        dlg.auto_delay.setValue(value)
        assert dlg.auto_seconds.value() == value / 10
    dlg.auto_seconds.setValue(2.3)
    assert dlg.auto_delay.value() == 23
    dlg.auto_change.setChecked(False)
    assert dlg.text_change.isEnabled()
    assert dlg.auto_window.isChecked()
    dlg.auto_window.setChecked(False)
    dlg.auto_key.setKeySequence("Ctrl+Alt+M")
    assert dlg._collect()
    s, _ = dlg.result_settings()
    assert (s.auto_mode, s.auto_on_change, s.auto_on_click, s.auto_delay_ms) == (True, False, True, 2300)
    assert s.auto_hotkey == "ctrl+alt+m" and not s.auto_window
    dlg.auto_click.setChecked(False)                              # nothing left to make it read again
    assert not dlg.auto_mode.isChecked()
    dlg.auto_mode.setChecked(True)
    assert dlg.auto_change.isChecked() and dlg.auto_click.isChecked()
    dlg.show_changes(Settings(auto_mode=False))                   # turned off from the icon's menu meanwhile
    assert not dlg.auto_mode.isChecked()


def test_the_shortcut_of_the_automatic_mode_must_be_free(monkeypatch):
    from PySide6.QtWidgets import QApplication

    from uyomi import settings_ui
    QApplication.instance() or QApplication([])
    told = []
    monkeypatch.setattr(settings_ui.QMessageBox, "warning", lambda *a: told.append(a[1]))
    dlg = settings_ui.SettingsDialog(Settings(), autostart=False)
    for keys, ok in (("Alt+S", False), ("M", False), ("F9", True), ("", True)):
        dlg.auto_key.setKeySequence(keys)
        assert dlg._collect() is ok, keys
    assert len(told) == 2
