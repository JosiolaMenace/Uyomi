"""What Uyomi's windows (settings, setup check, welcome) share: hints, pages that scroll on small screens, a height
that follows what they show."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QGuiApplication, QPalette
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QScrollArea, QSlider, QWidget

TITLE_BAR = 48   # height kept for the title bar of a window that is not shown yet


def rich(title: str, *texts: str) -> str:
    """A title in bold and, below, what explains it. The texts are shown as they are: an error such as
    "<urlopen error …>" would otherwise be taken for HTML, and vanish."""
    return "<br>".join([f"<b>{escape(title)}</b>", *(escape(t).replace("\n", "<br>") for t in texts if t)])


class Hint(QLabel):
    """An explanation: quieter than the settings around it, still readable in the light and dark themes."""

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._tone()

    def _tone(self) -> None:
        palette, role = QGuiApplication.palette(), QPalette.ColorRole.WindowText
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):
            color = palette.color(group, role)
            color.setAlphaF(color.alphaF() * 0.7)
            palette.setColor(group, role, color)
        self.setPalette(palette)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ApplicationPaletteChange:   # light or dark theme chosen meanwhile
            self._tone()
        return super().event(event)


class ScrollingPage(QScrollArea):
    """A page taller than small screens: shown whole when there is room, with a scrollbar otherwise."""

    def __init__(self, page: QWidget) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidget(page)
        page.setAutoFillBackground(False)
        self.viewport().setAutoFillBackground(False)
        self.measure()

    def measure(self) -> None:
        """At first, and when what the page holds has changed (see fit)."""
        page = self.widget()
        self.setMinimumWidth(page.minimumSizeHint().width() + self.verticalScrollBar().sizeHint().width())
        for w in page.findChildren(QComboBox) + page.findChildren(QSlider):
            w.installEventFilter(self)
        self.updateGeometry()

    def sizeHint(self):  # noqa: N802
        return self.widget().sizeHint()

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        """Asked by the window for its size: without it, the page counted for nothing and got a scrollbar even on a
        large screen."""
        page = self.widget()
        return page.heightForWidth(width) if page.hasHeightForWidth() else page.sizeHint().height()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Wheel and isinstance(obj, (QComboBox, QSlider)):
            event.ignore()   # the wheel scrolls the page, it does not change a setting on the way
            return True
        return super().eventFilter(obj, event)


def fit(window: QWidget, least: int = 0) -> None:
    """Makes the window tall enough for what it now shows (`least`: at least this height), within its screen (beyond,
    its page scrolls), and moves it up if it would pass the bottom. On screen, a window never gets smaller here: the
    user may have made it larger."""
    for page in window.findChildren(ScrollingPage):
        page.measure()
    layout = window.layout()
    layout.activate()
    shown = window.isVisible()
    width = max(window.width() if shown else layout.totalSizeHint().width(), window.minimumWidth(),
                layout.totalMinimumSize().width())
    height = layout.totalHeightForWidth(width) if layout.hasHeightForWidth() else layout.totalSizeHint().height()
    room = window.screen().availableGeometry()
    bar = window.frameGeometry().height() - window.height() if shown else TITLE_BAR
    window.resize(width, min(max(height, window.height() if shown else least), room.height() - bar))
    if shown and (below := window.frameGeometry().bottom() - room.bottom()) > 0:
        window.move(window.x(), max(window.y() - below, room.top()))
