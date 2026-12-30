"""Transparent overlay laid on the screen (highlight of the hovered word) and short interactive card.

The overlay lets the mouse and keyboard through (it never takes focus). The card, however, is a
small separate window that accepts the mouse: text can be selected and copied there, and clicking
"＋" adds the word to Anki. Both can be excluded from screen captures, which allows
re-reading the screen without hiding them.

With the mouse on the overlay (mouse_layer.py), the real cursor is frozen: a small pointer drawn by
Uyomi replaces it, and clicks on the card are passed to it through simulated Qt events.
"""
from __future__ import annotations

import functools
import html as html_module
import math
from typing import Optional

from PySide6.QtCore import (QElapsedTimer, QEvent, QPoint, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QTimer, QUrl,
                            Signal)
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetrics, QFontMetricsF, QGuiApplication, QImage, QMouseEvent,
                           QPainter, QPainterPath, QPainterPathStroker, QPalette, QPen, QPixmap, QPolygonF, QRegion, QTextBlockFormat,
                           QTextCursor, QTextDocument, QTextFormat, QTextTable)
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QTextBrowser, QWidget

from .card_columns import align as align_columns
from .card_motion import DURATION_MS, Glyph, Motion, Snapshot, same_word
from .model import Box, Char, Page
from .native import exclude_from_capture, keep_passive

POPUP_WIDTH = 420
POPUP_PAD = 16
POPUP_TOP = 4       # above the text: the reading and the buttons are close to the edge
POPUP_CORNER = 6    # right of the buttons
POPUP_RADIUS = 14
COMPACT_PAD = 9     # above and below the line of the compact card
COMPACT_WIDEST = 1.5   # width of the compact card, at most, compared with the usual one
POPUP_GAP = 8    # between the card and the word
POPUP_EDGE_GAP = 4   # between the card and the edge of the screen
SMALLEST_TEXT = 0.6  # a card taller than the screen: its text is reduced, down to this size
# room to keep below the word for the unfolded card (kanji section): measured height × ROOM_FACTOR
# + ROOM_EXTRA pixels (× text size), for kanji with longer readings or meanings than expected
ROOM_FACTOR, ROOM_EXTRA = 1.15, 40
SPAN_FILL = QColor(255, 196, 0, 70)
SPAN_EDGE = QColor(255, 170, 0, 230)
# selection to copy (Alt): the orange of the icon, the word looked up stays yellow
SELECT_FILL = QColor(224, 83, 58, 75)
SELECT_EDGE = QColor(224, 83, 58, 235)
COPIED_FILL = QColor(199, 67, 43, 150)    # selected text copied: the same, deeper for a moment
COPIED_EDGE = QColor(242, 126, 103, 255)
HOVER_EDGE = QColor(224, 83, 58, 220)
# Colors of Uyomi's icon: cream on a warm black, or the reverse, and its orange
ORANGE = QColor(0xE0, 0x53, 0x3A)
POPUP_BG = QColor(31, 27, 25, 246)
POPUP_EDGE = QColor(255, 244, 230, 34)
POPUP_TEXT = QColor(255, 244, 230)
# background, border and text of the card depending on the theme ("Card theme" setting)
POPUP_THEMES = {"dark": (POPUP_BG, POPUP_EDGE, POPUP_TEXT),
                "light": (QColor(255, 250, 243, 250), QColor(90, 60, 40, 50), QColor(42, 33, 29))}
# the large う of the icon behind the text, barely visible
WATERMARK = {"dark": QColor(255, 244, 230, 13), "light": QColor(224, 83, 58, 24)}
FURIGANA_COLOR = {"dark": QColor(0xF2, 0x7E, 0x67), "light": QColor(0xB5, 0x38, 0x22)}
CHIP_BACK = {"dark": QColor(0x43, 0x39, 0x33), "light": QColor(0xF0, 0xE2, 0xD3)}   # frequencies (card.CHIP)
CHIP_JLPT = QColor(0xC7, 0x43, 0x2B)
FURIGANA_PX = 14     # at a text size of 100 %
# text of the images (buttons) and unfilled marks of the bar
IMAGE_TEXT = {"dark": QColor(0xFF, 0xF4, 0xE6), "light": QColor(0x2A, 0x21, 0x1D)}
IMAGE_MUTED = {"dark": QColor(0xB8, 0xAA, 0x9D), "light": QColor(0x6C, 0x5F, 0x57)}
IMAGE_EMPTY = {"dark": QColor(0x4A, 0x40, 0x3A), "light": QColor(0xE3, 0xD5, 0xC6)}
BANNER_BG = QColor(31, 27, 25, 230)        # messages: plain dark pill
BANNER_TEXT = QColor(255, 244, 230)
BANNER_WARN = QColor(255, 170, 0, 210)     # error: only an amber edge
BANNER_TOP = 12                            # below the top of the usable area of the screen (Mac menu bar…)


PILL_TEXT = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap


def pill_size(metrics: QFontMetrics, text: str, widest: int) -> QSizeF:
    """Size of the pill of a message: one line, or several if it is wider than `widest`."""
    lines = metrics.boundingRect(0, 0, widest - 28, 10_000, int(PILL_TEXT), text)
    several = lines.height() > 1.5 * metrics.height()
    return QSizeF(min(lines.width() + 30, widest), lines.height() + 14 if several else 30)   # +2: never cut


def draw_pill(p: QPainter, rect: QRectF, text: str, warn: bool = False) -> None:
    """Message in a rounded pill (overlay banner, Mac messages); `rect`: see pill_size."""
    path = QPainterPath()
    radius = min(15.0, rect.height() / 2)
    path.addRoundedRect(rect, radius, radius)
    p.fillPath(path, BANNER_BG)
    if warn:
        p.setPen(QPen(BANNER_WARN, 1.5))
        p.drawPath(path)
    p.setPen(BANNER_TEXT)
    p.drawText(rect.adjusted(14, 0, -14, 0), PILL_TEXT, text)


@functools.lru_cache(maxsize=64)
def bar_icon(filled: int, width: int, height: int, ratio: float = 1.0, theme: str = "dark") -> QImage:
    """How common a word is (card.bar_image): ten rounded marks, the first `filled` ones in orange."""
    from .card import RARITY_MAX
    img = QImage(max(1, round(width * ratio)), max(1, round(height * ratio)),
                 QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    step, thick = img.width() / RARITY_MAX, img.height() / 2
    for i in range(RARITY_MAX):
        p.setBrush(ORANGE if i < filled else IMAGE_EMPTY[theme])
        p.drawRoundedRect(QRectF(i * step + step * 0.14, thick / 2, step * 0.72, thick), thick / 2, thick / 2)
    p.end()
    return img


@functools.lru_cache(maxsize=32)
def card_icon(name: str, size: int, ratio: float = 1.0, theme: str = "dark") -> QImage:
    """Card button (card.icon_button), `size` pixels wide: a symbol in round strokes like the う of the icon, in the
    center, drawn at the screen's sharpness (`ratio`: physical pixels per pixel) and in the theme's colors.
    ▶ listen, ＋ add, ↗ open in Anki, ⌄ show the whole card; ✓ already in Anki,
    two ＋ add once more; 漢 or あ with a small ＋ add the word in kanji or in kana (✓: already there in kana); and a
    mark: … being added."""
    px = max(1, round(size * ratio))
    img = QImage(px, px, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)   # no devicePixelRatio: the card draws it on `size` pixels (tag)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(px / 22.0, px / 22.0)            # drawn on a 22 × 22 grid, center at (11, 11)
    color = {"done": FURIGANA_COLOR, "busy": IMAGE_MUTED}.get(name, IMAGE_TEXT)[theme]
    p.setPen(QPen(color, 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if name == "done":    # ✓
        p.drawPolyline(QPolygonF([QPointF(6.0, 11.5), QPointF(9.5, 15.0), QPointF(16.0, 7.5)]))
    elif name == "busy":  # …: three dots
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for x in (6.5, 11.0, 15.5):
            p.drawEllipse(QPointF(x, 11.0), 1.4, 1.4)
    elif name == "play":    # ▶: slightly right of the middle (halfway to its center of gravity), where it looks centered
        h = 10.0
        w = h * 0.9
        left = 11 - w / 2 + w / 12
        p.drawPolygon(QPolygonF([QPointF(left, 11 - h / 2), QPointF(left, 11 + h / 2), QPointF(left + w, 11)]))
    elif name == "add":   # ＋
        p.drawLine(QPointF(5.2, 11), QPointF(16.8, 11))
        p.drawLine(QPointF(11, 5.2), QPointF(11, 16.8))
    elif name == "again":   # ＋ in the center, and a gray one behind it, up on the right
        def plus(x: float, y: float, arm: float) -> None:
            p.drawLine(QPointF(x - arm, y), QPointF(x + arm, y))
            p.drawLine(QPointF(x, y - arm), QPointF(x, y + arm))
        front = p.pen()
        p.setPen(QPen(IMAGE_MUTED[theme], 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        plus(16.0, 6.0, 4.9)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)   # a gap around the one in front
        p.setPen(QPen(Qt.GlobalColor.black, 3.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        plus(11, 11, 5.4)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setPen(front)
        plus(11, 11, 5.4)
    elif name in ("addkanji", "addkana", "kanadone"):   # the character, and its sign up on the right
        font = QFont(p.font())
        font.setFamilies(["Yu Gothic UI", "Hiragino Sans", "Noto Sans CJK JP", "Meiryo"])
        font.setPixelSize(15)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(0, 3.2, 16.5, 17.5), Qt.AlignmentFlag.AlignCenter, "漢" if name == "addkanji" else "あ")
        sign = FURIGANA_COLOR[theme]
        p.setPen(QPen(sign, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if name == "kanadone":
            p.drawPolyline(QPolygonF([QPointF(14.6, 4.9), QPointF(16.6, 6.9), QPointF(20.6, 2.5)]))
        else:
            p.drawLine(QPointF(14.6, 4.6), QPointF(20.8, 4.6))
            p.drawLine(QPointF(17.7, 1.5), QPointF(17.7, 7.7))
    elif name == "more":  # ⌄
        p.drawPolyline(QPolygonF([QPointF(6.0, 8.5), QPointF(11.0, 13.5), QPointF(16.0, 8.5)]))
    else:                 # ↗: line and tip, centered
        lo, hi, head = 6.5, 15.5, 6.0        # from (lo, hi) bottom left to (hi, lo) top right
        p.drawLine(QPointF(lo, hi), QPointF(hi, lo))
        p.drawPolyline(QPolygonF([QPointF(hi - head, lo), QPointF(hi, lo), QPointF(hi, lo + head)]))
    p.end()
    return img


def popup_side(anchor: QRectF, size: QSizeF, area: QRectF, vertical: bool, room: float = 0.0,
               current: Optional[str] = None) -> str:
    """Side of the word where the card goes: below or above it (horizontal text), left or right of it (vertical
    text), the other sides when it fits in neither: covering the word is the last resort (the mouse would be on the
    card, and the word could no longer be left for the next one).
    `room`: height the card will take once its kanji section is unfolded. If it does not fit below, the card goes above
    the word right away, and grows upwards. `current`: side of the card already shown for this word, kept as long as
    it fits: a click on a kanji, or the word added to Anki, must not make the card jump away from the mouse."""
    left, right = area.left() + POPUP_EDGE_GAP, area.right() - POPUP_EDGE_GAP
    top, bottom = area.top() + POPUP_EDGE_GAP, area.bottom() - POPUP_EDGE_GAP
    free = {"below": bottom - anchor.bottom() - POPUP_GAP, "above": anchor.top() - POPUP_GAP - top,
            "left": anchor.left() - POPUP_GAP - left, "right": right - anchor.right() - POPUP_GAP}
    need = {"below": size.height(), "above": size.height(), "left": size.width(), "right": size.width()}
    if current and need[current] <= free[current]:
        return current
    sides, others = (("left", "right"), ("below", "above")) if vertical else (("below", "above"), ("right", "left"))
    for side in sides:
        if (need[side] if vertical else max(need[side], room)) <= free[side]:
            return side
    roomier = max(sides, key=lambda s: free[s])
    if need[roomier] <= free[roomier]:
        return roomier
    return next((s for s in others if need[s] <= free[s]), roomier)


def place_popup(anchor: QRectF, size: QSizeF, area: QRectF, vertical: bool, room: float = 0.0,
                side: Optional[str] = None) -> QPointF:
    """Position of the card on its side of the word (see popup_side), without leaving the screen."""
    w, h = size.width(), size.height()
    x, y = {"below": (anchor.left(), anchor.bottom() + POPUP_GAP),
            "above": (anchor.left(), anchor.top() - POPUP_GAP - h),
            "left": (anchor.left() - POPUP_GAP - w, anchor.top()),
            "right": (anchor.right() + POPUP_GAP, anchor.top()),
            }[side or popup_side(anchor, size, area, vertical, room)]
    x = max(min(x, area.right() - w - POPUP_EDGE_GAP), area.left() + POPUP_EDGE_GAP)
    y = max(min(y, area.bottom() - h - POPUP_EDGE_GAP), area.top() + POPUP_EDGE_GAP)
    return QPointF(x, y)


def runs(chars: list[Char]) -> list[list[Char]]:
    """Splits a run of characters into contiguous pieces (one piece per line or column)."""
    out: list[list[Char]] = []
    for c in chars:
        if out:
            p = out[-1][-1]
            a, b = p.area, c.area
            size = max(a.w, a.h, b.w, b.h)
            if math.hypot(b.cx - a.cx, b.cy - a.cy) <= 1.2 * size:
                out[-1].append(c)
                continue
        out.append([c])
    return out


class CardPopup(QWidget):
    """Short card: borderless window, selectable text (Ctrl+C, right click → Copy), clickable links."""
    link_clicked = Signal(str)

    def __init__(self, exclude_capture: bool = True, parent: Optional[QWidget] = None) -> None:
        """`parent`: the card drawn inside another window (preview in the settings) instead of its own window."""
        if parent is None:
            super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                             | Qt.WindowType.Tool)
        else:
            super().__init__(parent)
            exclude_capture = False
        self.embedded = parent is not None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)   # Mac: visible, Uyomi never active
        self.exclude_capture = exclude_capture
        self.excluded = False
        self.html: Optional[str] = None
        self.room = 0   # height to keep below the word (unfolded card), see set_card
        v = self.view = QTextBrowser(self)
        v.setFrameShape(QFrame.Shape.NoFrame)
        v.setOpenLinks(False)
        v.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                  | Qt.TextInteractionFlag.TextSelectableByKeyboard
                                  | Qt.TextInteractionFlag.LinksAccessibleByMouse)
        # nothing is typed in the card: no text cursor after a click or a selection (the keyboard flag, needed for
        # Ctrl+C, would draw it), and an arrow over the text (a hand on the links)
        v.setCursorWidth(0)
        v.viewport().setCursor(Qt.CursorShape.ArrowCursor)
        v.viewport().setAutoFillBackground(False)
        v.setStyleSheet("QTextBrowser { background: transparent; border: none; }")
        pal = v.palette()
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):  # inactive card: same color
            pal.setColor(group, QPalette.ColorRole.Text, POPUP_TEXT)
            pal.setColor(group, QPalette.ColorRole.Highlight, ORANGE)
            pal.setColor(group, QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
        v.setPalette(pal)
        v.document().setDocumentMargin(0)
        v.anchorClicked.connect(lambda url: self._on_link(url.toString()))
        self.scale, self.theme = 1.0, "dark"
        self.width_ratio, self.opacity = 1.0, 1.0
        self.max_width: Optional[int] = None      # largest card that fits on the screen (Overlay.cover)
        self.max_height: Optional[int] = None
        self.compact = False                      # one line (card.compact_html)
        self.text_scale = 1.0                     # of the text shown: `scale`, or less on a small screen
        # inside the card, not a tooltip: that window would be read by the OCR and taken for changed text
        self.tip = QLabel(self)
        self.tip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.tip.hide()
        self.again = False         # ✓ shows two ＋: a click on it adds the word anyway
        self._tip_name = ""
        self._mouse_came = False   # the mouse was seen away from ✓ since this card is there
        self.card_size = QSize()   # of the card itself (the window is larger while the word opens)
        self.motion: Optional[Motion] = None       # the word is opening or closing (card_motion)
        self._holding = False                      # the next card is laid out, but not shown yet
        self._elapsed = QElapsedTimer()
        self._frames = QTimer(self, interval=8, timeout=self._next_frame)
        self._frames.setTimerType(Qt.TimerType.PreciseTimer)
        self.icon_ratio: Optional[float] = None   # screen of the card (Overlay.cover): sharpness of its buttons

    def _add_icons(self, doc: QTextDocument, scale: float) -> None:
        """Images of the ▶ ＋ ↗ buttons, of the ✓ … marks and of the bars, at the text size, at the
        screen's sharpness and in the theme."""
        from .card import BAR, BAR_PX, ICON_NAMES, ICON_SCHEME, RARITY_MAX, icon_size, scaled
        size, ratio = icon_size(scale), self.icon_ratio or self.devicePixelRatioF() or 1.0
        for name in ICON_NAMES:
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(ICON_SCHEME + name),
                            card_icon(name, size, float(ratio), self.theme))
        for level in range(1, RARITY_MAX + 1):
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(f"{ICON_SCHEME}{BAR}{level}"),
                            bar_icon(level, scaled(BAR_PX[0], scale), scaled(BAR_PX[1], scale), float(ratio),
                                     self.theme))

    def set_style(self, scale: float = 1.0, theme: str = "dark", width: float = 1.0, opacity: float = 1.0) -> None:
        """Text size (1.15 = 115 %), theme ("dark", "light"), width (1.2 = 120 %) and background opacity
        (0.8 = 80 %: the game shows through) of the card, chosen in the settings."""
        self.scale, self.theme = scale, theme if theme in POPUP_THEMES else "dark"
        self.width_ratio, self.opacity = width, opacity
        pal = self.view.palette()
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            pal.setColor(group, QPalette.ColorRole.Text, POPUP_THEMES[self.theme][2])
        self.view.setPalette(pal)
        self.update()

    def set_card(self, html: Optional[str], width: Optional[int] = None, unfolded: Optional[str] = None) -> None:
        """`unfolded`: the same card with the kanji section unfolded; its height (`room`) is used to place the
        card where it will still fit once unfolded."""
        self.finish_motion()
        self.html = html
        self.room = 0
        self.tip.hide()   # the next point_at shows it again, if the mouse is still there
        self.again = self._mouse_came = False
        if not html:
            self.hide()
            return
        from .card import COMPACT
        self.compact = html.startswith(COMPACT)
        usual = width or round(POPUP_WIDTH * self.scale * self.width_ratio)
        width = round(usual * COMPACT_WIDEST) if self.compact else usual
        if self.max_width:
            usual, width = min(usual, self.max_width), min(width, self.max_width)
        scale = self.scale
        height = self._lay_out(self.view.document(), html, width, scale)
        # taller than the screen (large text, many kanji): wider, then a smaller text, rather than a cut card
        while self.max_height and height > self.max_height:
            if width < (self.max_width or width):
                width = min(round(width * 1.25), self.max_width)
            elif scale > SMALLEST_TEXT:
                scale = max(scale * 0.9, SMALLEST_TEXT)
            else:
                break
            height = self._lay_out(self.view.document(), html, width, scale)
        if unfolded:
            doc = QTextDocument()
            doc.setDocumentMargin(0)
            # safety margin: real kanji often have more readings or longer meanings than the
            # dummy readings measured here (one more line per kanji, or "reading of the whole word")
            self.room = int(self._lay_out(doc, unfolded, usual if self.compact else width, scale)
                            * ROOM_FACTOR + ROOM_EXTRA * scale)
        self.text_scale, top, bottom, right = scale, POPUP_TOP, POPUP_PAD, POPUP_CORNER
        if self.compact:   # as wide as its line, or as the room there is
            doc, top, bottom, right = self.view.document(), COMPACT_PAD, COMPACT_PAD, POPUP_PAD
            width = min(width, math.ceil(doc.idealWidth()) + 2 * POPUP_PAD + 1)
            doc.setTextWidth(width - 2 * POPUP_PAD)
            height = math.ceil(doc.size().height()) + top + bottom
        self.card_size = QSize(width, height)
        if not self._holding:
            self.resize(width, height)
        self.view.setGeometry(POPUP_PAD, top, width - POPUP_PAD - right, height - top - bottom)
        self.update()

    # ------------------------------------------------------------ the word opens, or closes (card_motion)
    def hold(self, html: Optional[str]) -> Optional[Snapshot]:
        """Before set_card(html), for the same word at the same place: the card shown, if only its kanji open or
        close. The window then stays as it is until `move_from`."""
        from .card import COMPACT, OPENED
        if not (html and self.html and self.isVisible()) or COMPACT in html + self.html:
            return None
        if (OPENED in html) == (OPENED in self.html):
            return None
        self.finish_motion()
        before = self._snapshot(QRect(self.pos(), self.card_size))
        self._holding = before is not None
        return before

    def shown_size(self) -> QSizeF:
        """Of the card, even while its window is larger."""
        return QSizeF(self.card_size if self._holding or self.motion is not None else self.size())

    def move_from(self, before: Snapshot, place: QPoint) -> None:
        """From the card kept by `hold` to the new one, whose place on the screen is `place`."""
        self._holding = False
        after = self._snapshot(QRect(place, self.card_size))
        if after is None or not same_word(before, after):
            self.setGeometry(QRect(place, self.card_size))
            return
        self.motion = Motion(before, after, POPUP_THEMES[self.theme][2], FURIGANA_COLOR[self.theme])
        self.view.hide()
        if self.geometry() != self.motion.window:
            self.setGeometry(self.motion.window)
        self._elapsed.start()
        self._frames.start()
        self.repaint()

    def _next_frame(self) -> None:
        if self.motion is None or self._elapsed.elapsed() >= DURATION_MS:
            self.finish_motion()
        else:
            self.update()

    def finish_motion(self) -> None:
        self._frames.stop()
        if self.motion is None:
            return
        place, self.motion = self.motion.after.place, None
        if self.geometry() != place:
            self.setGeometry(place)
        self.view.show()
        self.update()

    def _snapshot(self, place: QRect) -> Optional[Snapshot]:
        """The card laid out in the view, for card_motion."""
        from .card import OPENED
        doc, opened, origin = self.view.document(), OPENED in (self.html or ""), QPointF(self.view.pos())
        tables = [f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)]
        characters = self._characters()
        if not tables or not characters:
            return None
        apart = opened and not self._named_glyphs()   # long word: its kanji are in a table of their own, under it
        table = tables[1] if apart and len(tables) > 1 else tables[0]
        ratio = float(self.icon_ratio or self.devicePixelRatioF() or 1.0)
        layer = QPixmap(self.card_size * ratio)
        layer.setDevicePixelRatio(ratio)
        layer.fill(Qt.GlobalColor.transparent)
        p = QPainter(layer)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_chips(p)
        self._draw_ties(p)
        self.view.render(p, self.view.pos(), QRegion(), QWidget.RenderFlag.DrawChildren)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        for rect, _glyph, _font in characters:      # the word is drawn apart
            p.fillRect(rect.translated(origin), Qt.GlobalColor.transparent)
        p.end()
        # what follows the kanji, with the backgrounds of the frequencies, a little higher than their text
        # (Qt sometimes leaves an empty line between them, out of sight)
        after = doc.findBlock(table.lastPosition())
        while after.isValid() and (after.position() <= table.lastPosition() or not after.text()):
            after = after.next()
        split = (doc.documentLayout().blockBoundingRect(after).top() - 3 * self.text_scale if after.isValid()
                 else doc.documentLayout().frameBoundingRect(table).bottom())
        buttons = [f for f in tables[0].childFrames() if isinstance(f, QTextTable)]
        beside = doc.documentLayout().frameBoundingRect(buttons[0]).translated(origin) if buttons else QRectF()
        beside.setRight(self.card_size.width())
        readings = []
        for rect, kana, px in self.furigana():
            font = self._furigana_font(px)
            metrics = QFontMetricsF(font)
            readings.append(Glyph(kana, rect.center().x() - metrics.horizontalAdvance(kana) / 2,
                                  rect.center().y() + (metrics.ascent() - metrics.descent()) / 2, px))
        return Snapshot(place, layer, [Glyph(g.text, g.x + origin.x(), g.baseline + origin.y(), g.px)
                                       for _r, g, _f in characters], readings, characters[0][2],
                        self._furigana_font(FURIGANA_PX),
                        split + origin.y(), beside, opened)

    def _characters(self) -> list[tuple[QRectF, Glyph, QFont]]:
        """The characters of the word in the document, in order: place, drawing and font of each."""
        named = self._named_glyphs()
        if named:
            return [found for found, _count, _kana in named]
        header = next((f for f in self.view.document().rootFrame().childFrames() if isinstance(f, QTextTable)), None)
        if header is None:
            return []
        block, out, at = header.cellAt(0, 0).firstCursorPosition().block(), [], 0
        for char in block.text():
            size = len(char.encode("utf-16-le")) // 2
            out.append(self._character(block, at, char, size))
            at += size
        return out

    def _character(self, block, at: int, text: str, size: int) -> tuple[QRectF, Glyph, QFont]:
        top = self.view.document().documentLayout().blockBoundingRect(block).topLeft()
        line = block.layout().lineForTextPosition(at)
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + at + size)     # the format of the character before the cursor
        font = cursor.charFormat().font()
        left, right = (float(v[0] if isinstance(v, tuple) else v)
                       for v in (line.cursorToX(at), line.cursorToX(at + size)))
        rect = QRectF(top.x() + left, top.y() + line.y(), right - left, line.ascent() + line.descent())
        return rect, Glyph(text, rect.x(), rect.y() + line.ascent(), font.pixelSize()), font

    def _named_glyphs(self) -> list[tuple[tuple[QRectF, Glyph, QFont], int, str]]:
        """The characters of an opened word (card.opened_characters): each with the number of characters that
        the reading above it covers, and this reading."""
        from .card import GLYPH
        out, block = [], self.view.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                it += 1
                name = next((n for n in fragment.charFormat().anchorNames() if n.startswith(GLYPH)), None)
                if name is not None:
                    _i, count, kana = name[len(GLYPH):].split(":", 2)
                    text = fragment.text()
                    out.append((self._character(block, fragment.position() - block.position(), text,
                                                fragment.length()), int(count), kana))
            block = block.next()
        return out

    def _lay_out(self, doc: QTextDocument, html: str, width: int, scale: float) -> int:
        """Puts the card into the document at this width and text size; returns the height of the whole card."""
        from .card import COMPACT, OPENED, styled_card
        self._add_icons(doc, scale)
        doc.setHtml(styled_card(html, scale, self.theme))
        compact = html.startswith(COMPACT)
        doc.setTextWidth(width - POPUP_PAD - (POPUP_PAD if compact else POPUP_CORNER))
        if not compact:
            self._keep_right_margin(doc)
        self._tighten_word(doc, 0.0 if compact else 4 * scale)
        if OPENED in html:
            align_columns(doc, width - 2 * POPUP_PAD, scale)
        return int(math.ceil(doc.size().height())) + 2 + POPUP_TOP + POPUP_PAD

    @staticmethod
    def _tighten_word(doc: QTextDocument, below: float) -> None:
        """The Mac's Japanese fonts leave half a line empty under the word: what follows comes up into it (but for
        `below` pixels), and what is beside the word is centered on its characters, not on that space."""
        header = next((f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)), None)
        if header is None or header.columns() < 2:
            return
        if header.rows() > 1:   # opened word: its meanings come up under it, each kanji having its own column
            for column in range(header.columns() - 1):
                block = header.cellAt(0, column).firstCursorPosition().block()
                if block.layout().lineCount():
                    line = block.layout().lineAt(0)
                    if doc.documentLayout().blockBoundingRect(block).height() - line.ascent() - line.descent() >= 1:
                        fmt = block.blockFormat()
                        fmt.setLineHeight(line.ascent() + line.descent(),
                                          QTextBlockFormat.LineHeightTypes.FixedHeight.value)
                        QTextCursor(block).setBlockFormat(fmt)
            return
        word = header.cellAt(0, 0).firstCursorPosition().block()
        if not word.layout().lineCount():
            return
        if word.layout().lineCount() == 1:   # taller lines (card_html) are for the readings between two of them
            fmt = word.blockFormat()
            fmt.setLineHeight(0, QTextBlockFormat.LineHeightTypes.SingleHeight.value)
            QTextCursor(word).setBlockFormat(fmt)
        last = word.layout().lineAt(word.layout().lineCount() - 1)
        empty = doc.documentLayout().blockBoundingRect(word).height() - last.y() - last.ascent() - last.descent()
        if empty < 1:
            return
        for column in range(1, header.columns()):
            cell = header.cellAt(0, column)
            fmt = cell.format().toTableCellFormat()
            fmt.setBottomPadding(empty)
            cell.setFormat(fmt)
        fmt = header.format()
        fmt.setBottomMargin(below - empty)
        header.setFormat(fmt)

    @staticmethod
    def _keep_right_margin(doc: QTextDocument) -> None:
        """The text area goes further right than the text, for the buttons of the header only."""
        cursor, block = QTextCursor(doc), doc.begin()
        frames = [f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)]
        while block.isValid():
            cursor.setPosition(block.position())
            table = next((f for f in frames if f.firstPosition() <= block.position() <= f.lastPosition()), None)
            last = table is None or table.cellAt(block.position()).column() == table.columns() - 1
            if last and (table is None or table is not frames[0]):
                fmt = cursor.blockFormat()
                fmt.setRightMargin(POPUP_PAD - POPUP_CORNER)
                cursor.setBlockFormat(fmt)
            block = block.next()

    def _named(self, prefix: str) -> list[tuple[str, QRectF]]:
        """The pieces of text whose name (anchor, or `alt` of an image) starts with this, in order: the
        rest of the name, and their place in the document. The rest starts with the number of characters ("3:…"): Qt
        keeps a name on the first one only."""
        doc, found = self.view.document(), []
        layout, block = doc.documentLayout(), doc.begin()
        while block.isValid():
            top = layout.blockBoundingRect(block).topLeft()
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                it += 1
                fmt = fragment.charFormat()
                names = [*fmt.anchorNames(), str(fmt.property(QTextFormat.Property.ImageAltText) or "")]
                name = next((n for n in names if n.startswith(prefix)), None)
                at = fragment.position() - block.position()
                line = block.layout().lineForTextPosition(at)
                if name is None or not line.isValid():
                    continue
                name = name[len(prefix):]
                end = min(at + int(name.partition(":")[0]), line.textStart() + line.textLength())
                left, right = (float(v[0] if isinstance(v, tuple) else v)
                               for v in (line.cursorToX(at), line.cursorToX(end)))
                found.append((name, QRectF(top.x() + left, top.y() + line.y(), right - left,
                                           line.ascent() + line.descent())))
            block = block.next()
        return found

    def chips(self) -> list[tuple[QRectF, bool]]:
        """Backgrounds of the frequencies (card.frequency_chips), in this window; True for the JLPT level."""
        from .card import CHIP
        origin = QPointF(self.view.geometry().topLeft())
        x, y = 7 * self.text_scale, 2.5 * self.text_scale
        return [(rect.translated(origin).adjusted(-x, -y, x, y), name.endswith(":jlpt"))
                for name, rect in self._named(CHIP)]

    def point_at(self, pos: Optional[QPointF]) -> None:
        """The mouse is there on the card (None: elsewhere). On an image that has something to say (card.TIP: ✓), its
        text shows beside it, and ✓ becomes two ＋. Not when ✓ appeared under the mouse: a word just added must look
        so, and a double click on ＋ must not add it twice."""
        from .card import HINT, TIP
        origin = QPointF(self.view.geometry().topLeft())
        near = [(kind, name, rect.translated(origin)) for kind in (TIP, HINT) for name, rect in self._named(kind)
                if rect.translated(origin).adjusted(-3, -3, 3, 3).contains(pos)] if self.html and pos is not None else []
        if near:   # buttons side by side: the closest one
            kind, name, mark = min(near, key=lambda n: abs(n[2].center().x() - pos.x()))
            if self.tip.isHidden() or self._tip_name != name:
                self._tip_name = name
                self._show_tip(html_module.unescape(name.partition(":")[2]), mark)
            if kind == HINT:   # あ, 漢: nothing changes on them
                self._mouse_came = True
            self._set_again(kind == TIP and self._mouse_came)
            return
        self.tip.hide()
        self._mouse_came = True
        self._set_again(False)

    def _set_again(self, again: bool) -> None:
        if again == self.again:
            return
        from .card import ICON_SCHEME, icon_size
        self.again = again
        ratio = float(self.icon_ratio or self.devicePixelRatioF() or 1.0)
        self.view.document().addResource(
            QTextDocument.ResourceType.ImageResource, QUrl(ICON_SCHEME + "done"),
            card_icon("again" if again else "done", icon_size(self.text_scale), ratio, self.theme))
        self.view.viewport().update()

    def _on_link(self, link: str) -> None:
        from .card import AGAIN_LINK
        if link != AGAIN_LINK or self.again:
            self.link_clicked.emit(link)

    def _show_tip(self, text: str, mark: QRectF) -> None:
        tip, scale = self.tip, self.text_scale
        back, color = CHIP_BACK[self.theme], POPUP_THEMES[self.theme][2]
        tip.setTextFormat(Qt.TextFormat.PlainText)
        tip.setStyleSheet(f"background: {back.name()}; color: {color.name()}; font-size: {round(12 * scale)}px; "
                          f"padding: {round(3 * scale)}px {round(8 * scale)}px; border-radius: {round(7 * scale)}px;")
        tip.setText(text)
        tip.adjustSize()
        gap, edge = 3 * scale, 6
        width, height = min(tip.width(), self.width() - 2 * edge), tip.height()
        if tip.width() > width:   # small compact card, long name of a deck: "…" instead of a cut letter
            letters = tip.fontMetrics()
            around = tip.width() - letters.horizontalAdvance(text)
            tip.setText(letters.elidedText(text, Qt.TextElideMode.ElideRight, int(width - around)))
        x, y = self.width() - POPUP_CORNER - 2 - width, mark.top() - gap - height   # above ✓: usually empty
        if y < edge:
            y = mark.bottom() + gap
        if y + height > self.height() - edge:   # compact card: no room above nor below
            x, y = mark.left() - 2 * gap - width, mark.center().y() - height / 2
        tip.setGeometry(round(max(x, edge)), round(y), width, height)
        tip.show()
        tip.raise_()

    def furigana(self) -> list[tuple[QRectF, str, int]]:
        """The readings to draw above the word (names left by card.headword_html): place in this window, text, size
        of the characters. One wider than its kanji overflows on both sides; if it would touch its neighbour, both
        are written as one, above both."""
        from .card import FURIGANA
        size = max(1, round(FURIGANA_PX * self.text_scale))
        metrics, origin = QFontMetrics(self._furigana_font(size)), self.view.geometry().topLeft()
        found: list[tuple[float, float, float, str]] = []
        opened = self._named_glyphs()   # there, a reading can be above characters far from each other (今年)
        places = [(kana, characters[0].united(opened[min(i + count, len(opened)) - 1][0][0]))
                  for i, (characters, count, kana) in enumerate(opened) if kana]
        for kana, rect in places or [(name.partition(":")[2], r) for name, r in self._named(FURIGANA)]:
            left, right, base = rect.left(), rect.right(), rect.top()
            if found and found[-1][2] == base:
                before = found[-1]
                half = metrics.horizontalAdvance(before[3]) / 2, metrics.horizontalAdvance(kana) / 2
                if (before[0] + before[1]) / 2 + half[0] > (left + right) / 2 - half[1]:
                    found[-1] = (before[0], right, base, before[3] + kana)
                    continue
            found.append((left, right, base, kana))
        out, whole = [], self._word_room()
        for left, right, base, kana in found:
            width, room = metrics.horizontalAdvance(kana) + 2, whole
            px = size if width <= room else max(1, int(size * room / width))
            width = min(width, room)
            x = min(max((left + right - width) / 2, 0.0), room - width)
            # the line of the word leaves some space above its characters: the reading comes down into it
            out.append((QRectF(origin.x() + x, origin.y() + base - size * 1.17, width, size * 1.35), kana, px))
        return out

    def ties(self) -> list[list[QPointF]]:
        """In an opened word, kanji read together (今年 ことし) are far from each other: a thin bracket, on each side of
        their reading, shows that it belongs to all of them."""
        opened, out = self._named_glyphs(), []
        places, origin = self.furigana() if opened else [], QPointF(self.view.pos())
        for i, ((first, _glyph, _font), count, kana) in enumerate(opened):
            place = next(((rect, px) for rect, text, px in places if text == kana), None)
            if count < 2 or not kana or place is None:
                continue
            last = opened[min(i + count, len(opened)) - 1][0][0]
            rect, scale = place[0], self.text_scale
            half = QFontMetricsF(self._furigana_font(place[1])).horizontalAdvance(kana) / 2 + 6 * scale
            y, inside = rect.center().y() + scale, 3 * scale
            for end, near in ((first.left() + origin.x() + inside, rect.center().x() - half),
                              (last.right() + origin.x() - inside, rect.center().x() + half)):
                if abs(near - end) > 6 * scale:
                    out.append([QPointF(near, y), QPointF(end, y), QPointF(end, y + 5 * scale)])
        return out

    def _draw_ties(self, p: QPainter) -> None:
        color = QColor(FURIGANA_COLOR[self.theme])
        color.setAlpha(150)
        p.setPen(QPen(color, max(1.0, 1.2 * self.text_scale), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for points in self.ties() if self.html else ():
            p.drawPolyline(points)

    def _word_room(self) -> float:
        """Width of the word's column: a long reading must not go under the buttons, beside it at the same height."""
        doc = self.view.document()
        header = next((f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)), None)
        buttons = header.childFrames() if header is not None else []
        return doc.documentLayout().frameBoundingRect(buttons[0]).left() - 4 if buttons else self.view.width()

    def _furigana_font(self, px: int) -> QFont:
        font = QFont(self.view.document().defaultFont())
        font.setPixelSize(px)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.embedded:
            return
        keep_passive(int(self.winId()))   # when clicked, it does not take focus from the software being read
        if self.exclude_capture:
            self.excluded = exclude_from_capture(int(self.winId()), True)

    _MOUSE_EVENTS = {"press": QEvent.Type.MouseButtonPress, "double": QEvent.Type.MouseButtonDblClick,
                     "move": QEvent.Type.MouseMove, "release": QEvent.Type.MouseButtonRelease}

    def send_mouse(self, kind: str, global_pos: QPointF) -> None:
        """Simulated left click on the card's text (mouse on the overlay: the real cursor is frozen):
        "press", "double", "move" (button held) or "release". Links and selection work as with
        the real mouse."""
        vp = self.view.viewport()
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        button = none if kind == "move" else left
        buttons = none if kind == "release" else left
        if kind in ("press", "double"):
            self.finish_motion()   # what is clicked is the card as it will be
        event = QMouseEvent(self._MOUSE_EVENTS[kind], QPointF(vp.mapFromGlobal(global_pos)), global_pos,
                            button, buttons, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(vp, event)

    def selected_text(self) -> str:
        text = self.view.textCursor().selectedText().replace("\u2029", "\n").replace("\u2028", "\n")
        return text.replace("\ufffc", "")   # buttons (images): nothing to copy

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.motion is not None:
            t = self.motion.opening(self._elapsed.elapsed() / DURATION_MS)
            card = self.motion.card(t)
            p.translate(card.topLeft())
            self._draw_background(p, card.size())
            self.motion.paint(p, t)
            p.end()
            return
        self._draw_background(p, QSizeF(self.size()))
        self._draw_chips(p)
        self._draw_ties(p)
        p.setPen(FURIGANA_COLOR[self.theme])
        for rect, kana, px in self.furigana() if self.html else ():
            p.setFont(self._furigana_font(px))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, kana)
        p.end()

    def _draw_background(self, p: QPainter, size: QSizeF) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(QPointF(), size).adjusted(0.5, 0.5, -0.5, -0.5), POPUP_RADIUS, POPUP_RADIUS)
        bg, edge, _text = POPUP_THEMES[self.theme]
        if self.opacity < 1.0:
            bg = QColor(bg)
            bg.setAlpha(round(bg.alpha() * self.opacity))
        p.fillPath(path, bg)
        if not self.compact:
            self._draw_watermark(p, path, size)
        p.setPen(QPen(edge, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def _draw_chips(self, p: QPainter) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for rect, jlpt in self.chips() if self.html else ():
            p.setBrush(CHIP_JLPT if jlpt else CHIP_BACK[self.theme])
            p.drawRoundedRect(rect, rect.height() * 0.35, rect.height() * 0.35)

    def _draw_watermark(self, p: QPainter, card: QPainterPath, size: QSizeF) -> None:
        """The う of the icon, large and barely visible, going out of the card at the bottom right."""
        from .icon import u_path
        side = min(250.0 * self.scale, 1.25 * size.height())
        x, y = size.width() - 0.88 * side, size.height() - 0.67 * side
        shape = QPainterPath()
        for width, path in u_path(side / 100, x, y):
            stroke = QPainterPathStroker()
            stroke.setWidth(width)
            stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
            stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            shape.addPath(stroke.createStroke(path))
        shape.setFillRule(Qt.FillRule.WindingFill)
        p.fillPath(shape.intersected(card), WATERMARK[self.theme])


# Classic Windows arrow, tip at (0, 0), in logical pixels
ARROW = ((0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12))


class PointerWindow(QWidget):
    """Uyomi's pointer when the mouse is on the overlay: an arrow, where the mouse would be."""

    MARGIN = 2

    def __init__(self, exclude_capture: bool = True) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)   # Mac: visible, Uyomi never active
        self.exclude_capture = exclude_capture
        self.resize(14 + 2 * self.MARGIN, 22 + 2 * self.MARGIN)

    def place(self, tip: QPoint) -> None:
        """Puts the arrow's tip on `tip` (Qt global coordinates)."""
        self.move(tip - QPoint(self.MARGIN, self.MARGIN))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        keep_passive(int(self.winId()))   # when clicked, it does not take focus from the software being read
        if self.exclude_capture:
            exclude_from_capture(int(self.winId()), True)   # neither in the reading nor in the text watch

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.MARGIN + 0.5, self.MARGIN + 0.5)
        p.setPen(QPen(QColor(0, 0, 0), 1.2))
        p.setBrush(QColor(255, 255, 255))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ARROW]))
        p.end()


class Overlay(QWidget):
    def __init__(self, exclude_capture: bool = True) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)   # Mac: visible, Uyomi never active
        self.exclude_capture = exclude_capture
        self.excluded = False          # true if Windows did exclude the overlay from captures
        self.show_boxes = False        # debugging: draws all the OCR boxes
        self.page: Optional[Page] = None
        self._origin = (0, 0)          # physical origin of the covered screen
        self._dpr = 1.0
        self._top_inset = 0             # top of the screen taken by the system (see cover)
        self.hover: Optional[Char] = None
        self.span: list[Char] = []
        self.vertical = False
        self.copied = False            # deeper orange: the selection has just been copied
        self.selecting = False         # orange highlight: selection in progress
        self.popup = CardPopup(exclude_capture)
        self._side: Optional[str] = None        # side of the word where the card is (see popup_side)…
        self._side_of: Optional[Char] = None    # … and first character of that word
        self.pointer = PointerWindow(exclude_capture)
        self._banner: Optional[str] = None
        self._banner_timer = QTimer(self, singleShot=True, timeout=self._end_banner)

    # ------------------------------------------------------------ placement
    def cover(self, geometry, dpr: float, phys_origin: tuple[int, int]) -> None:
        """Covers the given screen (logical Qt geometry) whose physical origin is phys_origin."""
        screen = QGuiApplication.screenAt(geometry.center())
        if screen is not None:
            for window in (self, self.popup, self.pointer):
                window.setScreen(screen)
        self.setGeometry(geometry)
        self._dpr, self._origin = dpr or 1.0, phys_origin
        self.popup.icon_ratio = self._dpr   # the card shows on this screen: its buttons at its sharpness
        # top of the screen taken by the system (Mac menu bar, taskbar at the top): the banner
        # goes below it, otherwise it would be hidden
        self._top_inset = max(0, screen.availableGeometry().top() - geometry.top()) if screen else 0
        # part of the screen the card may take: without the taskbar (or the Mac menu bar),
        # which would hide it. In the overlay's frame.
        avail = screen.availableGeometry().intersected(geometry) if screen else geometry
        self._usable = QRectF(avail.translated(-geometry.topLeft())) if not avail.isEmpty() else None
        room = avail if self._usable is not None else geometry
        self.popup.max_width, self.popup.max_height = room.width() - 16, room.height() - 2 * POPUP_EDGE_GAP

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        keep_passive(int(self.winId()))   # when clicked, it does not take focus from the software being read
        if self.exclude_capture:
            self.excluded = exclude_from_capture(int(self.winId()), True)
        self._sync_popup()

    def hideEvent(self, event) -> None:  # noqa: N802
        self.popup.hide()
        self.pointer.hide()
        super().hideEvent(event)

    def to_widget(self, x: float, y: float) -> QPointF:
        return QPointF((x - self._origin[0]) / self._dpr, (y - self._origin[1]) / self._dpr)

    def global_point(self, x: float, y: float) -> QPointF:
        """Physical screen point -> Qt global coordinates."""
        return QPointF(self.geometry().topLeft()) + self.to_widget(x, y)

    # ------------------------------------------------------------ pointer (mouse on the overlay)
    def show_pointer(self, x: float, y: float) -> None:
        if not self.isVisible():
            return
        self.pointer.place(self.global_point(x, y).toPoint())
        if not self.pointer.isVisible():
            self.pointer.show()
            self.pointer.raise_()

    def hide_pointer(self) -> None:
        self.pointer.hide()

    def on_popup(self, x: float, y: float) -> bool:
        """True if the physical point is on the displayed card."""
        r = self.popup_rect()
        return bool(r is not None and self.popup.isVisible() and r.contains(self.to_widget(x, y)))

    def point_at(self, x: float, y: float) -> None:
        """The mouse is at this physical point: tells the card, or tells it that the mouse is elsewhere."""
        on_card = self.on_popup(x, y)
        self.popup.point_at(self.to_widget(x, y) - self.popup_rect().topLeft() if on_card else None)

    def _poly(self, box: Box, grow: float = 0.0) -> QPolygonF:
        g = Box(box.cx, box.cy, box.w + 2 * grow, box.h + 2 * grow, box.rot)
        return QPolygonF([self.to_widget(x, y) for x, y in g.corners()])

    def _rect(self, chars: list[Char], grow: float = 2.0) -> QRectF:
        xs0, ys0, xs1, ys1 = zip(*(c.area.bounds() for c in chars))
        a = self.to_widget(min(xs0) - grow, min(ys0) - grow)
        b = self.to_widget(max(xs1) + grow, max(ys1) + grow)
        return QRectF(a, b)

    # ------------------------------------------------------------ state
    def set_page(self, page: Optional[Page]) -> None:
        self.page = page
        self.clear_hover()

    def clear_hover(self) -> None:
        self.hover, self.span, self.copied, self.selecting = None, [], False, False
        self._side_of = None
        self.popup.set_card(None)
        self.update()

    def set_hover(self, hover: Optional[Char], span: list[Char], card: Optional[str], vertical: bool,
                  unfolded: Optional[str] = None) -> None:
        """`unfolded`: the card with the kanji section unfolded (see CardPopup.set_card)."""
        # same word, and only its kanji open or close: the card moves from one to the other
        before = self.popup.hold(card) if hover is not None and hover is self.hover and self.isVisible() else None
        self.hover, self.span, self.vertical = hover, span, vertical
        self.copied = self.selecting = False
        self.popup.set_card(card, unfolded=unfolded)
        self._sync_popup(before)
        self.update()

    def _sync_popup(self, before: Optional[Snapshot] = None) -> None:
        """Places the card window beside the word (only if the overlay is shown)."""
        r = self.popup_rect()
        if r is None or not self.isVisible():
            self.popup.hide()
            return
        place = self.mapToGlobal(r.topLeft().toPoint())
        if before is not None:
            self.popup.move_from(before, place)
        else:
            self.popup.move(place)
        if not self.popup.isVisible():
            self.popup.show()
        self.popup.raise_()
        if self.pointer.isVisible():
            self.pointer.raise_()   # the pointer stays above the card

    def show_selection(self, span: list[Char], vertical: bool) -> None:
        """Highlights in light orange the text being selected (without card)."""
        self.set_hover(None, span, None, vertical)
        self.selecting = True
        self.update()

    def flash_copied(self, span: list[Char], vertical: bool) -> None:
        """Highlights in deeper orange the text that was just copied (without card)."""
        self.set_hover(None, span, None, vertical)
        self.copied = True
        self.update()

    @property
    def has_popup(self) -> bool:
        return self.popup.html is not None

    def near_hover(self, x: float, y: float, margin_chars: float = 1.0) -> bool:
        """True if the physical point is on the highlighted word (or very close) or on the card."""
        chars = self.span or ([self.hover] if self.hover else [])
        p = self.to_widget(x, y)
        if chars:
            size = max(max(c.box.w, c.box.h) for c in chars) / self._dpr
            m = size * margin_chars
            # piece by piece: around a word cut by the end of a line, one rectangle would hold both lines whole
            if any(self._rect(piece).adjusted(-m, -m, m, m).contains(p) for piece in runs(chars)):
                return True
        r = self.popup_rect()
        return bool(r and r.adjusted(-6, -6, 6, 6).contains(p))

    def show_banner(self, text: Optional[str], ms: int = 0) -> None:
        self._banner = text
        self._banner_timer.stop()
        if text and ms:
            self._banner_timer.start(ms)
        self.update()

    def _end_banner(self) -> None:
        self._banner = None
        self.update()

    # ------------------------------------------------------------ drawing
    def popup_zone(self, margin: float = 6.0) -> Optional[tuple[int, int, int, int]]:
        """The displayed card in physical screen pixels (left, top, width, height), slightly enlarged."""
        r = self.popup_rect()
        if r is None or not self.popup.isVisible():
            return None
        r = r.adjusted(-margin, -margin, margin, margin)
        x, y = self._origin[0] + r.left() * self._dpr, self._origin[1] + r.top() * self._dpr
        return int(x), int(y), int(round(r.width() * self._dpr)), int(round(r.height() * self._dpr))

    def popup_rect(self) -> Optional[QRectF]:
        """Position of the card in the overlay's frame."""
        if self.popup.html is None:
            return None
        anchor_chars = self.span or ([self.hover] if self.hover else [])
        if not anchor_chars:
            return None
        size = self.popup.shown_size()
        area = QRectF(self.rect())
        usable = getattr(self, "_usable", None)
        if usable is not None and usable.width() >= size.width() + 8 and usable.height() >= size.height() + 8:
            area = usable
        # word cut by the end of a line: the card goes beside the piece under the mouse. Beside a rectangle around both,
        # it went to the other end of the page, out of reach
        pieces = runs(anchor_chars)
        near = next((piece for piece in pieces if any(c is self.hover for c in piece)), pieces[0])
        anchor, others = self._rect(near), [self._rect(piece) for piece in pieces if piece is not near]
        # the same word (same first character, even lengthened or shortened): the card stays on its side
        current = self._side if self._side_of is anchor_chars[0] else None
        self._side = popup_side(anchor, size, area, self.vertical, self.popup.room, current)

        def covers(side: str) -> bool:
            card = QRectF(place_popup(anchor, size, area, self.vertical, side=side), size)
            return any(card.intersects(other) for other in others)
        if current is None and covers(self._side):   # the rest of the word stays visible too, if it can
            opposite = {"below": "above", "above": "below", "left": "right", "right": "left"}[self._side]
            if popup_side(anchor, size, area, self.vertical, current=opposite) == opposite and not covers(opposite):
                self._side = opposite
        self._side_of = anchor_chars[0]
        return QRectF(place_popup(anchor, size, area, self.vertical, side=self._side), size)

    def render_all(self, painter: QPainter) -> None:
        """Rendering of the overlay and the card on a QPainter (demo mode, tests)."""
        flags = QWidget.RenderFlag.DrawChildren
        self.render(painter, QPoint(), QRegion(), flags)
        r = self.popup_rect()
        if r is not None:
            self.popup.render(painter, r.topLeft().toPoint(), QRegion(), flags)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.show_boxes and self.page:
            p.setPen(QPen(QColor(0, 200, 255, 90), 1))
            for b in self.page.blocks:
                for line in b.lines:
                    p.drawPolygon(self._poly(line.box))
        if self.span:
            for run in runs(self.span):
                r = self._rect(run)
                path = QPainterPath()
                path.addRoundedRect(r, 4, 4)
                fill, edge = ((COPIED_FILL, COPIED_EDGE) if self.copied else
                              (SELECT_FILL, SELECT_EDGE) if self.selecting else (SPAN_FILL, SPAN_EDGE))
                p.fillPath(path, fill)
                p.setPen(QPen(edge, 2))
                p.drawPath(path)
        elif self.hover:
            p.setPen(QPen(HOVER_EDGE, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(self._poly(self.hover.area, grow=2))
        if self._banner:
            f = p.font()
            f.setPointSizeF(11)
            p.setFont(f)
            size = pill_size(p.fontMetrics(), self._banner, self.width() - 40)
            draw_pill(p, QRectF(QPointF((self.width() - size.width()) / 2, BANNER_TOP + self._top_inset), size),
                      self._banner)
        p.end()


class NoticeWindow(QWidget):
    """Brief, discreet message at the top of the screen where the mouse is, below the menu bar: the same pill as
    the overlay banner, which fades by itself. Used for Uyomi's messages where the system's notifications do not
    carry its name (Mac). Takes neither the mouse nor the focus, absent from screen captures."""

    MAX_WIDTH = 560

    def __init__(self) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.text, self.warn = "", False
        self._timer = QTimer(self, singleShot=True, timeout=self.hide)
        f = self.font()
        f.setPointSizeF(11)
        self.setFont(f)

    def show_text(self, text: str, warn: bool = False, ms: int = 3500) -> None:
        self.text, self.warn = text, warn
        size = pill_size(QFontMetrics(self.font()), text, self.MAX_WIDTH).toSize()
        w, h = size.width(), size.height()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.setGeometry(area.left() + (area.width() - w) // 2, area.top() + BANNER_TOP, w, h)
        self.show()
        self.raise_()
        self.update()
        self._timer.start(ms)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        keep_passive(int(self.winId()))   # when clicked, it does not take focus from the software being read
        exclude_from_capture(int(self.winId()), True)   # never read by the OCR, nor taken for changed text

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_pill(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.text, self.warn)
        p.end()


_NOTICE: Optional[NoticeWindow] = None


def show_notice(text: str, warn: bool = False, ms: int = 3500) -> None:
    """Shows a brief message (a single window: the new message replaces the old one)."""
    global _NOTICE
    if _NOTICE is None:
        _NOTICE = NoticeWindow()
    _NOTICE.show_text(text, warn, ms)
