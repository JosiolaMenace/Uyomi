"""Look of the settings window: the colors of the icon and of the card, light or dark like the system.

Every widget of the window is styled here, the same way on Windows and on a Mac. The marks (check, arrow) are images
of assets/ui, drawn by tools/render_icon.py.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QWidget

from .runtime import resources

MARKS = resources() / "assets" / "ui"
# page: behind the frames; card: frames; field: lists and text fields; line: borders; off: what is disabled
LIGHT = {"page": "#F6EDE2", "card": "#FFFAF3", "field": "#FFFFFF", "line": "#E3D5C6", "text": "#2A211D",
         "muted": "#6C5F57", "off": "#A89A8E", "hover": "#F3E6D8", "accent": "#C7432B", "on": "#FFFFFF",
         "mark": "dark"}
DARK = {"page": "#1A1614", "card": "#241F1C", "field": "#1F1B19", "line": "#453B35", "text": "#FFF4E6",
        "muted": "#B8AA9D", "off": "#7A6D64", "hover": "#332B27", "accent": "#C7432B", "on": "#FFFFFF",
        "mark": "light"}

SHEET = """
QDialog { background: {page}; }
QTabWidget::pane { border: none; }
QTabWidget::tab-bar { alignment: center; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; color: {muted}; padding: 7px 13px; margin: 2px 2px 8px 2px;
  border: 1px solid transparent; border-radius: 9px; }
QTabBar::tab:hover { background: {hover}; color: {text}; }
QTabBar::tab:selected { background: {accent}; color: {on}; }
QTabBar::tab:focus { border-color: {muted}; }
QGroupBox { background: {card}; border: 1px solid {line}; border-radius: 14px; margin-top: 24px;
  padding: 8px 6px 6px 6px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 6px; top: 2px; padding: 0 2px;
  color: {text}; }
QGroupBox::title:disabled { color: {off}; }
QLabel, QCheckBox { background: transparent; color: {text}; }
Hint { color: {muted}; }
QLabel:disabled, Hint:disabled, QCheckBox:disabled { color: {off}; }
QCheckBox { spacing: 8px; padding: 2px 0; }
QCheckBox::indicator, QGroupBox::indicator, QTreeView::indicator, QListView::indicator {
  width: 16px; height: 16px; border: 1px solid {muted}; border-radius: 5px; background: {field}; }
QCheckBox::indicator:hover, QGroupBox::indicator:hover, QCheckBox::indicator:focus { border-color: {accent}; }
QCheckBox::indicator:checked, QGroupBox::indicator:checked, QTreeView::indicator:checked, QListView::indicator:checked {
  background: {accent}; border-color: {accent}; image: url("{marks}/check.png"); }
QCheckBox::indicator:disabled, QTreeView::indicator:disabled { border-color: {line}; }
QCheckBox::indicator:checked:disabled, QTreeView::indicator:checked:disabled { background: {off}; border-color: {off}; }
QPushButton { background: {card}; color: {text}; border: 1px solid {line}; border-radius: 9px; padding: 6px 14px; }
QPushButton:hover { background: {hover}; }
QPushButton:pressed, QPushButton:focus { border-color: {accent}; }
QPushButton:default { background: {accent}; border-color: {accent}; color: {on}; }
QPushButton:default:hover, QPushButton:default:focus { border-color: {text}; }
QPushButton:disabled { color: {off}; }
QComboBox, QLineEdit { background: {field}; color: {text}; border: 1px solid {line}; border-radius: 8px;
  padding: 4px 9px; min-height: 18px; selection-background-color: {accent}; selection-color: {on}; }
QComboBox:hover, QLineEdit:hover { border-color: {muted}; }
QComboBox:focus, QComboBox:on, QLineEdit:focus { border-color: {accent}; }
QComboBox:disabled, QLineEdit:disabled { color: {off}; background: {card}; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url("{marks}/arrow-{mark}.png"); width: 12px; height: 12px; }
QComboBox QLineEdit { border: none; background: transparent; padding: 0; }
QComboBox QAbstractItemView { background: {field}; color: {text}; border: 1px solid {line}; outline: none;
  selection-background-color: {accent}; selection-color: {on}; }
QListView, QTreeView { background: {field}; color: {text}; border: 1px solid {line}; border-radius: 9px; padding: 4px;
  outline: none; }
QListView::item, QTreeView::item { padding: 3px 2px; }
QListView::item:selected, QTreeView::item:selected { background: {accent}; color: {on}; }
QSlider { min-height: 22px; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: {line}; }
QSlider::sub-page:horizontal { height: 4px; border-radius: 2px; background: {accent}; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: {accent}; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus { background: {text}; }
QScrollBar:vertical { width: 10px; background: transparent; margin: 0; }
QScrollBar:horizontal { height: 10px; background: transparent; margin: 0; }
QScrollBar::handle { background: {line}; border-radius: 4px; margin: 1px; }
QScrollBar::handle:vertical { min-height: 28px; }
QScrollBar::handle:horizontal { min-width: 28px; }
QScrollBar::handle:hover { background: {muted}; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""


def dark_mode() -> bool:
    """The system shows its windows in dark colors."""
    scheme = QGuiApplication.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Unknown:
        return QGuiApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
    return scheme == Qt.ColorScheme.Dark


def sheet(colors: dict[str, str]) -> str:
    text = SHEET.replace("{marks}", MARKS.as_posix())
    for name, value in colors.items():
        text = text.replace("{" + name + "}", value)
    return text


def wear(window: QWidget) -> None:
    """Dresses the window; again when the system goes from light to dark."""
    colors = DARK if dark_mode() else LIGHT
    palette, role = window.palette(), QPalette.ColorRole
    for name, roles in (("page", (role.Window,)), ("field", (role.Base,)), ("card", (role.Button,)),
                        ("text", (role.WindowText, role.Text, role.ButtonText)), ("accent", (role.Highlight,)),
                        ("on", (role.HighlightedText,))):
        for r in roles:
            palette.setColor(r, QColor(colors[name]))
    for r in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, r, QColor(colors["off"]))
    window.setPalette(palette)
    text = sheet(colors)
    if window.styleSheet() != text:
        window.setStyleSheet(text)
