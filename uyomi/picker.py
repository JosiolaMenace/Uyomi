"""Mouse selection of the fixed area to read (e.g. a game's dialogue box)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .i18n import tr
from .overlay import BANNER_TOP, draw_pill, pill_size

MIN_SIZE = 20  # pixels: below this, it is taken as a click, not an area


def to_physical(rect: QRect, dpr: float, origin: tuple[int, int]) -> tuple[int, int, int, int]:
    return (int(round(origin[0] + rect.x() * dpr)), int(round(origin[1] + rect.y() * dpr)),
            int(round(rect.width() * dpr)), int(round(rect.height() * dpr)))


class RegionPicker(QWidget):
    """Full-screen dark veil: a rectangle is drawn; Esc cancels."""
    picked = Signal(object)  # physical (left, top, width, height), or None if cancelled

    def __init__(self, geometry: QRect, dpr: float, phys_origin: tuple[int, int],
                 current: Optional[tuple[int, int, int, int]] = None) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)   # Mac: visible even when inactive
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(geometry)
        self._dpr, self._origin = dpr or 1.0, phys_origin
        self._a: Optional[QPoint] = None
        self._b: Optional[QPoint] = None
        self._current = self._from_physical(current) if current else None
        self._done = False

    def _from_physical(self, r) -> QRect:
        return QRect(int((r[0] - self._origin[0]) / self._dpr), int((r[1] - self._origin[1]) / self._dpr),
                     int(r[2] / self._dpr), int(r[3] / self._dpr))

    def selection(self) -> Optional[QRect]:
        if self._a is None or self._b is None:
            return None
        # not QRect.normalized(): an area drawn from its bottom right corner would lose a pixel on each side
        (x0, x1), (y0, y1) = sorted((self._a.x(), self._b.x())), sorted((self._a.y(), self._b.y()))
        return QRect(QPoint(x0, y0), QPoint(x1, y1))

    def _inside(self, p: QPoint) -> QPoint:
        """The mouse goes on to the next screen while the button is held: the area stops at the edge of this one."""
        r = self.rect()
        return QPoint(min(max(p.x(), r.left()), r.right()), min(max(p.y(), r.top()), r.bottom()))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        from .native import bring_to_front
        bring_to_front()   # Esc and right click to cancel: the area to draw takes the keyboard
        self.activateWindow()
        self.raise_()
        self.setFocus()

    def _finish(self, result) -> None:
        if not self._done:
            self._done = True
            self.picked.emit(result)
        self.close()

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.MouseButton.RightButton:
            self._finish(None)
            return
        self._a = self._b = self._inside(e.position().toPoint())
        self.update()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._a is not None:
            self._b = self._inside(e.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        sel = self.selection()
        if sel is not None and sel.width() >= MIN_SIZE and sel.height() >= MIN_SIZE:
            self._finish(to_physical(sel, self._dpr, self._origin))
        else:
            self._a = self._b = None
            self.update()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() == Qt.Key.Key_Escape:
            self._finish(None)

    def closeEvent(self, e) -> None:  # noqa: N802
        if not self._done:
            self._done = True
            self.picked.emit(None)
        super().closeEvent(e)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 120))
        sel = self.selection() or self._current
        if sel is not None:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.fillRect(sel, QColor(255, 255, 255, 6))  # almost transparent but still receives the mouse
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setPen(QPen(QColor(255, 196, 0) if self.selection() else QColor(255, 255, 255, 140), 2,
                          Qt.PenStyle.SolidLine if self.selection() else Qt.PenStyle.DashLine,
                          Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))   # square corners, not cut ones
            p.drawRect(sel)
        f = p.font()
        f.setPointSizeF(11)
        p.setFont(f)
        if self.selection():
            _l, _t, w, h = to_physical(sel, self._dpr, self._origin)
            size = f"{w} × {h}"
            draw_pill(p, self._size_label(sel, pill_size(p.fontMetrics(), size, self.width())), size)
        f.setPointSizeF(13)
        p.setFont(f)
        hint = tr("Draw the area to read (for example the dialogue box) · Esc or right-click to cancel")
        pill = pill_size(p.fontMetrics(), hint, self.width() - 40)
        # below what the system keeps at the top of the screen (Mac menu bar), which would hide it
        top = max(0, self.screen().availableGeometry().top() - self.geometry().top()) + 2 * BANNER_TOP
        draw_pill(p, QRectF(QPointF((self.width() - pill.width()) / 2, top), pill), hint)
        p.end()

    def _size_label(self, sel: QRect, size: QSizeF) -> QRectF:
        """Where the size of the area is written: under its right corner, or inside at the bottom of the screen."""
        right, y = sel.right(), sel.bottom() + 6
        if y + size.height() > self.height() - 4:
            right, y = right - 6, max(sel.bottom() - size.height() - 6, 4)   # beside the border, not on it
        x = min(max(right - size.width(), 4), self.width() - size.width() - 4)
        return QRectF(QPointF(x, y), size)
