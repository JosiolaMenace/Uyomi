"""Several screens: which one is read, where, and what happens to the fixed area when its screen goes away."""
import sys
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtWidgets import QApplication

from uyomi import app_reading
from uyomi import capture
from uyomi.app import App
from uyomi.config import Settings

mac_only = pytest.mark.skipif(sys.platform != "darwin", reason="Mac screens")
RETINA, MONITOR = (0, 0, 1440, 900), (1920, 1080)      # points
LAYOUTS = {   # screens in points (the main one first) and their scale
    "monitor on the right": [(RETINA, 2.0), ((1440, 0, *MONITOR), 1.0)],
    "monitor below": [(RETINA, 2.0), ((0, 900, *MONITOR), 1.0)],
    "monitor on the left, higher": [(RETINA, 2.0), ((-1920, -300, *MONITOR), 1.0)],
    "MacBook beside the main monitor": [((0, 0, *MONITOR), 1.0), ((1920, 100, 1440, 900), 2.0)],
    "three screens": [(RETINA, 2.0), ((1440, 0, *MONITOR), 1.0), ((-2560, 0, 2560, 1440), 2.0)],
    "same sharpness": [((0, 0, *MONITOR), 1.0), ((1920, 0, *MONITOR), 1.0)],
}


@mac_only
@pytest.mark.parametrize("name", LAYOUTS)
def test_the_screen_read_is_the_one_under_the_mouse(name, monkeypatch):
    """Retina MacBook and ordinary monitor side by side: the pixels of a screen must not be those of its neighbour."""
    from uyomi.native.macos import system
    screens = LAYOUTS[name]
    monkeypatch.setattr(system, "displays", lambda: screens)
    monkeypatch.setattr(capture, "open_mss", system.ScreenCapture)
    qt = [SimpleNamespace(geometry=lambda r=r: QRect(*r), devicePixelRatio=lambda s=s: s) for r, s in screens]
    monkeypatch.setattr(app_reading, "QGuiApplication", SimpleNamespace(screens=lambda: qt, primaryScreen=lambda: qt[0]))
    for k, ((l, t, w, h), s) in enumerate(screens):
        right, bottom = l + w - 0.004, t + h - 0.004
        for x, y in [(l, t), (l + w / 2, t + h / 2), (right, t), (l, bottom), (right, bottom)]:
            px = system.to_physical(x, y)
            number, mon = app_reading.mss_monitor_at(*px)
            assert number == k + 1 and (mon["width"], mon["height"]) == (w * s, h * s), (x, y)
            assert app_reading.qt_screen_at_physical(*px) is qt[k]
            back = system.to_points(*px)
            assert back[2] == s and back[:2] == pytest.approx((x, y), abs=1 / s)


@mac_only
def test_the_window_read_on_a_second_screen_is_where_it_is(monkeypatch):
    from uyomi.native.macos import input as keys
    from uyomi.native.macos import system
    Quartz = keys.Quartz
    monkeypatch.setattr(system, "displays", lambda: LAYOUTS["monitor on the right"])
    window = {Quartz.kCGWindowBounds: {"X": 1540, "Y": 100, "Width": 800, "Height": 600},
              Quartz.kCGWindowOwnerPID: -1, Quartz.kCGWindowLayer: 0, Quartz.kCGWindowAlpha: 1}
    monkeypatch.setattr(Quartz, "CGWindowListCopyWindowInfo", lambda *a: [window])
    x, y = system.to_physical(1600, 200)
    left, top, width, height = keys.window_rect_at(x, y)
    assert (width, height) == (800, 600) and (x - left, y - top) == (60, 100)


def test_a_capture_at_another_sharpness_keeps_its_place(monkeypatch):
    """One pixel of the image is one pixel of the area: otherwise the highlight would be beside the words."""
    class Sharper:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def grab(self, mon):
            size = mon["width"] * self.factor + self.more, mon["height"] * self.factor
            return SimpleNamespace(size=size, bgra=bytes(size[0] * size[1] * 4))
    monkeypatch.setattr(capture, "open_mss", Sharper)
    Sharper.factor, Sharper.more = 2, 0
    assert capture.capture_screen(region=(10, 20, 300, 100)).image.size == (300, 100)
    Sharper.factor, Sharper.more = 1, 1                        # rounded to a whole point: left as it is
    assert capture.capture_screen(region=(10, 20, 300, 100)).image.size == (301, 100)


# ------------------------------------------------------------------ fixed area
@pytest.fixture
def app(monkeypatch):
    a = App.__new__(App)
    a.s, a.told = Settings(capture_mode="region"), []
    a.notify = lambda text, error=False: a.told.append(text)
    a.screens = [(0, 0, 1000, 800), (1000, 0, 1000, 800)]

    def monitor_at(x, y):
        rect = next((r for r in a.screens if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]), a.screens[0])
        return a.screens.index(rect) + 1, dict(zip(("left", "top", "width", "height"), rect))
    monkeypatch.setattr(app_reading, "mss_monitor_at", monitor_at)
    return a


def test_the_fixed_area_of_an_unplugged_screen_is_told_once_and_not_read(app):
    app.s.region = [1200, 100, 500, 200]
    assert app._fixed_area() == (1200, 100, 500, 200) and not app.told
    app.screens.pop()                                          # the second screen is unplugged
    assert app._fixed_area() is None and app._fixed_area() is None
    assert len(app.told) == 1 and "n'est plus branché" in app.told[0]
    app.screens.append((1000, 0, 1000, 800))                   # and plugged in again
    assert app._fixed_area() == (1200, 100, 500, 200) and len(app.told) == 1


def test_the_fixed_area_stays_within_a_screen_that_became_smaller(app):
    from uyomi.capture import common_part
    app.screens = [(0, 0, 800, 600)]
    app.s.region = [500, 500, 480, 280]
    assert app._fixed_area() == (500, 500, 300, 100) and not app.told      # the part still there is read
    app.s.region = [500, 590, 480, 280]
    assert app._fixed_area() is None and app.told              # 10 pixels: no text can be there
    assert common_part((0, 0, 10, 10), (10, 0, 10, 10)) is None
    assert common_part((0, 0, 9, 9), (5, 5, 9, 9)) == (5, 5, 4, 4)


def test_an_area_chosen_in_the_picker_is_read_as_drawn():
    from uyomi.picker import to_physical
    assert to_physical(QRect(100, 50, 200, 100), 2.0, (2880, 0)) == (3080, 100, 400, 200)


def test_the_frame_of_the_area_has_whole_corners():
    from uyomi.picker import RegionPicker
    QApplication.instance() or QApplication([])
    picker = RegionPicker(QRect(0, 0, 800, 600), 1.0, (0, 0))
    picker._a, picker._b = QPoint(400, 350), QPoint(500, 430)      # far from the hint at the top
    area = picker.selection()
    seen = picker.grab().toImage()
    right, bottom = area.left() + area.width(), area.top() + area.height()
    for x, y in ((area.left() - 1, area.top() - 1), (right, area.top() - 1), (area.left() - 1, bottom), (right, bottom)):
        assert seen.pixelColor(x, y).getRgb() == (255, 196, 0, 255)


def test_an_area_drawn_past_the_edge_stays_on_its_screen():
    """The mouse goes on to the next screen while the button is held: the picker does not show it there, and the
    area could be read on that other screen."""
    from uyomi.picker import RegionPicker
    app = QApplication.instance() or QApplication([])

    class Mouse:
        def __init__(self, x, y):
            self.at = QPointF(x, y)

        def position(self):
            return self.at

        def button(self):
            return Qt.MouseButton.LeftButton
    for end, expected in (((1100, 900), (3280, 200, 1200, 1000)), ((-300, -40), (2880, 0, 402, 202))):
        chosen = []
        picker = RegionPicker(QRect(1440, 0, 800, 600), 2.0, (2880, 0))
        picker.picked.connect(chosen.append)
        picker.mousePressEvent(Mouse(200, 100))
        picker.mouseMoveEvent(Mouse(*end))
        picker.mouseReleaseEvent(Mouse(*end))
        assert chosen == [expected]
    app.processEvents()
