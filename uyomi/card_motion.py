"""The word of the card opening after a click on one of its kanji: each character glides from its place in the word to
its place above its meaning, instead of the card changing at once (and back).

While it lasts, the card's window draws everything itself, from the card before and the card after (Snapshot). What is
under the word is the same in both, only lower in the opened card."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap

DURATION_MS = 240
OUTLINE_PX = 100   # characters are drawn from their outline at this size: no jump from one pixel size to the next


@dataclass
class Glyph:
    """A character of the word, or a reading above it: `x` is its left edge."""
    text: str
    x: float
    baseline: float
    px: float


@dataclass
class Snapshot:
    """A card laid out: its place on the screen, its picture without the word and its readings, and these."""
    place: QRect
    layer: QPixmap
    glyphs: list[Glyph]
    readings: list[Glyph]
    font: QFont            # of the word
    reading_font: QFont
    split: float           # what is above changes with the opening; what is below only moves
    buttons: QRectF        # do not move at all
    opened: bool


def same_word(a: Snapshot, b: Snapshot) -> bool:
    return (a.opened != b.opened and a.place.width() == b.place.width()
            and [g.text for g in a.glyphs] == [g.text for g in b.glyphs])


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ramp(t: float, start: float, end: float) -> float:
    return min(max((t - start) / (end - start), 0.0), 1.0)


class Motion:
    """From the snapshot `before` to `after`, one of them opened."""

    def __init__(self, before: Snapshot, after: Snapshot, color: QColor, reading_color: QColor) -> None:
        self.before, self.after = before, after
        self.closed, self.opened = (before, after) if after.opened else (after, before)
        self.window = before.place.united(after.place)   # of the card's window meanwhile: never resized on the way
        self.color, self.reading_color = color, reading_color
        self.same_readings = [g.text for g in before.readings] == [g.text for g in after.readings]
        self._outlines: dict[tuple[str, bool], QPainterPath] = {}

    def opening(self, progress: float) -> float:
        """0: word as usual, 1: opened."""
        t = QEasingCurve(QEasingCurve.Type.InOutCubic).valueForProgress(min(max(progress, 0.0), 1.0))
        return t if self.after.opened else 1.0 - t

    def card(self, t: float) -> QRectF:
        """The card's rectangle in the window."""
        a, b, origin = QRectF(self.closed.place), QRectF(self.opened.place), QPointF(self.window.topLeft())
        return QRectF(_mix(a.x(), b.x(), t), _mix(a.y(), b.y(), t), a.width(),
                      _mix(a.height(), b.height(), t)).translated(-origin)

    def paint(self, p: QPainter, t: float) -> None:
        """The content of the card, from its top left corner (its background is already there)."""
        opened, closed = self.opened, self.closed
        width, height = opened.place.width(), opened.place.height()
        grown = height - closed.place.height()
        lower = opened.split - grown * (1.0 - t)              # the top of what is under the word
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._piece(p, QRectF(0, opened.split, width, height - opened.split), lower)
        self._piece(p, opened.buttons, opened.buttons.top())
        # meanings and readings: once the characters have made room for them
        p.save()
        p.setOpacity(_ramp(t, 0.45, 1.0))
        p.setClipRect(QRectF(0, 0, width, max(lower, 0.0)))
        self._piece(p, QRectF(0, 0, opened.buttons.left(), opened.split), -6.0 * (1.0 - t))
        below = opened.buttons.bottom()
        self._piece(p, QRectF(opened.buttons.left(), below, width - opened.buttons.left(), opened.split - below),
                    below - 6.0 * (1.0 - t))
        p.restore()
        for a, b in zip(closed.glyphs, opened.glyphs):
            self._glyph(p, a, b, t, reading=False)
        if self.same_readings:
            for a, b in zip(closed.readings, opened.readings):
                self._glyph(p, a, b, t, reading=True)
        else:   # readings written together above the word, apart once it is opened
            for found, opacity in ((closed.readings, 1.0 - _ramp(t, 0.0, 0.4)), (opened.readings, _ramp(t, 0.6, 1.0))):
                p.setOpacity(opacity)
                for g in found:
                    self._glyph(p, g, g, 0.0, reading=True)
            p.setOpacity(1.0)

    def _piece(self, p: QPainter, source: QRectF, top: float) -> None:
        """This part of the opened card, with its top there."""
        ratio = self.opened.layer.devicePixelRatio()
        if source.width() > 0 and source.height() > 0:
            p.drawPixmap(QRectF(source.x(), top, source.width(), source.height()), self.opened.layer,
                         QRectF(source.x() * ratio, source.y() * ratio, source.width() * ratio,
                                source.height() * ratio))

    def _glyph(self, p: QPainter, a: Glyph, b: Glyph, t: float, reading: bool) -> None:
        key = (a.text, reading)
        if key not in self._outlines:
            font = QFont(self.opened.reading_font if reading else self.opened.font)
            font.setPixelSize(OUTLINE_PX)
            path = QPainterPath()
            path.addText(0, 0, font, a.text)
            self._outlines[key] = path
        size = _mix(a.px, b.px, t) / OUTLINE_PX
        p.save()
        p.translate(_mix(a.x, b.x, t), _mix(a.baseline, b.baseline, t))
        p.scale(size, size)
        p.fillPath(self._outlines[key], self.reading_color if reading else self.color)
        p.restore()
