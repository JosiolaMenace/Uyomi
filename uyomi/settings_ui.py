"""Settings window (opened from the notification-area icon, or the menu bar on Mac), in six tabs, the ones a
newcomer needs first: General, Reading, Card, Dictionaries, Keys and mouse, Anki. In each tab, the settings
that go together are in the same frame (QGroupBox); the mouse-on-overlay one is checked in its title.
"Restore defaults" puts every setting of the window back as at first; "Help" opens the guide online."""
from __future__ import annotations

import copy
import webbrowser
from typing import Optional

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QKeySequenceEdit, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QScrollArea, QSlider, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .config import (AROUND_SIZES, AUTO_DELAY_MAX, AUTO_DICT, CAPTURE_MODES, CARD_OPACITIES, CARD_SCALES, CARD_SENSES, CARD_THEMES,
                     CARD_WIDTHS, CURSOR_RETURNS, DICTIONARY_SOURCES, HOVER_DELAYS, LOOKUP_KEYS,
                     NO_DICT, SELECT_KEYS, SHORTER_KEY, TEXT_CHANGES, Settings, decks_query, follow_lookup_key,
                     query_decks, typing_key)
from . import HOME_PAGE
from .dialogs import TITLE_BAR, Hint, ScrollingPage
from .i18n import AUTO_LANGUAGE, LANGUAGE_NAMES, available_languages, tr
from .look import wear
from .native import MouseLayer, ScrollWatcher, qt_to_spec
from .platform_ui import IS_MAC, key_label

QT_NAMES = {"win": "Meta", "esc": "Esc", "ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "del": "Del", "ins": "Ins"}


def spec_to_qt(spec: str) -> str:
    return "+".join(QT_NAMES.get(p, p.upper() if len(p) == 1 else p.capitalize()) for p in spec.split("+"))


def region_text(region) -> str:
    if not region:
        return tr("none (choose it with the shortcut or from the icon)")
    l, t, w, h = region
    return tr("{w} × {h} pixels, corner at ({l}, {t})").format(w=w, h=h, l=l, t=t)


class DeckTree(QTreeWidget):
    """Anki decks to check, as a tree ("Japanese::Vocab" under "Japanese"). Checking a deck counts its
    subdecks: they are checked and grayed out. No deck checked: the whole collection."""

    def __init__(self, decks: list[str], checked: list[str]) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self.setMinimumHeight(190)
        self._items: dict[str, QTreeWidgetItem] = {}
        self._busy = False
        for name in sorted(set(decks) | set(checked), key=str.lower):
            self._item(name)
        self.itemChanged.connect(self._on_changed)
        for name in checked:
            self._items[name].setCheckState(0, Qt.CheckState.Checked)
            parent = self._items[name].parent()
            while parent is not None:      # checked deck visible without unfolding the whole tree
                parent.setExpanded(True)
                parent = parent.parent()

    def _item(self, name: str) -> QTreeWidgetItem:
        if name in self._items:
            return self._items[name]
        parent_name, _, short = name.rpartition("::")
        parent = self._item(parent_name) if parent_name else None
        item = QTreeWidgetItem([short])
        item.setData(0, Qt.ItemDataRole.UserRole, name)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(0, Qt.CheckState.Unchecked)
        (parent.addChild(item) if parent is not None else self.addTopLevelItem(item))
        self._items[name] = item
        return item

    def _on_changed(self, item: QTreeWidgetItem, _column: int) -> None:
        if self._busy:
            return
        self._busy = True
        on = item.checkState(0) == Qt.CheckState.Checked
        stack = [item.child(i) for i in range(item.childCount())]
        while stack:
            child = stack.pop()
            child.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            child.setDisabled(on)
            stack += [child.child(i) for i in range(child.childCount())]
        self._busy = False

    def checked_decks(self) -> list[str]:
        """Checked decks, without those already included in a checked parent deck."""
        out = []
        for name, item in self._items.items():
            parent = item.parent()
            if item.checkState(0) == Qt.CheckState.Checked and not (
                    parent is not None and parent.checkState(0) == Qt.CheckState.Checked):
                out.append(name)
        return out


# preview of the card in the settings: a conjugated word with several meanings, over lines of a game
PREVIEW_ENTRY = {"headwords": [{"term": "食べる", "reading": "たべる", "sources": [{"originalText": "食べなかった"}]}],
                 "definitions": [{"dictionary": "Jitendex.org", "entries": [g]} for g in
                                 ("to eat", "to live on (e.g. a salary)", "to bite (of insects)", "to consume",
                                  "to make a living")],
                 "frequencies": [{"dictionary": "BCCWJ", "frequency": 199, "headwordIndex": 0}],
                 "inflectionRuleChainCandidates": [{"source": "algorithm",
                                                    "inflectionRules": [{"name": "negative"}, {"name": "-た"}]}]}
PREVIEW_BACKDROP = ("「ねえ、まだ何も食べなかったの？」", "「うん……お腹すいたなあ」")


class SettingsDialog(QDialog):
    applied = Signal()   # "Apply": the settings of the window are taken, the window stays open
    # Settings changed by this window: only those are taken when it is confirmed (not the chosen fixed area,
    # nor a mode changed from the icon while it was open)
    FIELDS = ("hotkey", "region_hotkey", "anki_hotkey", "shorter_hotkey", "longer_hotkey", "wheel_adjust",
              "anki_format", "anki_deck", "anki_check_duplicates", "anki_known_query", "kanji_always", "anki_audio",
              "main_dictionary", "backup_dictionary", "lookup_key", "select_key", "capture_mode", "around_size",
              "hover_delay_ms", "mouse_layer", "cursor_return", "close_on_click", "scroll_closes", "text_change",
              "auto_mode", "auto_on_change", "auto_on_click", "auto_delay_ms", "auto_window", "auto_hotkey",
              "layer_click_passes", "layer_wheel_passes",
              "language", "startup_notice", "card_scale", "card_theme", "card_width", "card_opacity", "card_senses",
              "dictionary_source", "card_audio", "frequency_details", "card_compact")

    def __init__(self, settings: Settings, autostart: bool, anki_formats: Optional[list[str]] = None,
                 anki_decks: Optional[list[str]] = None, dictionaries: Optional[list[str]] = None,
                 parent=None, local=None, loading: bool = False) -> None:
        """`local`: the built-in dictionary (LocalDictionary) whose list the Dictionaries tab manages; by
        default, the one in the settings folder. `loading`: the lists of Anki and Yomitan are still being asked
        for, see set_lists()."""
        super().__init__(parent)
        self.setWindowTitle(tr("Uyomi — Settings"))
        self.setMinimumWidth(620)
        wear(self)
        self._s = copy.deepcopy(settings)
        self._local, self._loading = local, loading
        self._lists = (anki_formats or [], anki_decks or [], dictionaries or [])
        self._lists_source = settings.dictionary_source   # where the last of these lists comes from
        self.dictionaries_changed = False   # import, removal…: the application re-reads the list and forgets its results
        self.tabs = QTabWidget()
        self._build_tabs(self._s, autostart)
        Std = QDialogButtonBox.StandardButton
        buttons = QDialogButtonBox(Std.Ok | Std.Apply | Std.Cancel | Std.RestoreDefaults | Std.Help)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self.apply_button = buttons.button(Std.Apply)
        self.apply_button.setText(tr("Apply"))
        self.apply_button.setToolTip(tr("Use these settings now and keep this window open, to try them and "
                                        "come back."))
        self.apply_button.clicked.connect(self._apply)
        self.restore_button = buttons.button(Std.RestoreDefaults)
        self.restore_button.setText(tr("Restore defaults"))
        self.restore_button.setToolTip(tr("Every setting of this window back as it was at first (nothing "
                                          "changes until OK or Apply)."))
        self.restore_button.clicked.connect(self._restore_defaults)
        self.help_button = buttons.button(Std.Help)
        self.help_button.setText(tr("Help"))
        self.help_button.setToolTip(tr("Open Uyomi's guide in the browser."))
        buttons.helpRequested.connect(lambda: webbrowser.open(HOME_PAGE + "#settings"))
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addWidget(buttons)
        screen = QGuiApplication.screenAt(QCursor.pos()) or self.screen()
        room = screen.availableGeometry().height() - TITLE_BAR
        self.resize(self.sizeHint().width(), min(self.sizeHint().height(), room))

    def changeEvent(self, event) -> None:  # noqa: N802
        if event.type() == QEvent.Type.ThemeChange:   # light or dark mode of the system changed meanwhile
            wear(self)
        super().changeEvent(event)

    def _build_tabs(self, settings: Settings, autostart: bool) -> None:
        """The tabs, filled from `settings`: once when the window opens, again on "Restore defaults"."""
        anki_formats, anki_decks, dictionaries = self._lists
        tabs = self.tabs
        for page, title in ((self._general_tab(settings, autostart), tr("General")),
                            (self._reading_tab(settings), tr("Reading")),
                            (self._card_tab(settings), tr("Card")),
                            (self._dictionary_tab(settings, dictionaries), tr("Dictionaries")),
                            (self._controls_tab(settings), tr("Keys and mouse")),
                            (self._anki_tab(settings, anki_formats, anki_decks), "Anki")):
            tabs.addTab(ScrollingPage(page), title)
        self._lookup_prev = settings.lookup_key
        self.lookup.currentIndexChanged.connect(self._on_lookup_changed)
        self.mouse_layer.toggled.connect(self._sync_enabled)   # irrelevant without the mouse layer
        self.close_click.toggled.connect(self._sync_enabled)
        self.mode.currentIndexChanged.connect(self._sync_enabled)
        self.anki_format.currentIndexChanged.connect(self._sync_enabled)
        self.source.currentIndexChanged.connect(self._sync_enabled)
        self.source.currentIndexChanged.connect(lambda _i: self._offer_dictionaries(self._source_dictionaries()))
        self._sync_enabled()

    def _restore_defaults(self) -> None:
        """Every setting of the window back to its first value (after a confirmation); taken with OK or Apply.
        What the window does not hold stays: imported dictionaries, the fixed area, start with the system."""
        if QMessageBox.question(
                self, tr("Restore defaults"),
                tr("Put every setting of this window back as it was at first? Your dictionaries, the fixed "
                   "area and starting with the computer stay as they are. Nothing changes until you click OK "
                   "or Apply.")) != QMessageBox.StandardButton.Yes:
            return
        defaults, fresh = Settings(), copy.deepcopy(self._s)
        for name in self.FIELDS:
            setattr(fresh, name, getattr(defaults, name))
        shown, autostart = self.tabs.currentIndex(), self.autostart.isChecked()
        while self.tabs.count():
            page = self.tabs.widget(0)
            self.tabs.removeTab(0)
            page.deleteLater()
        self._build_tabs(fresh, autostart)
        self.tabs.setCurrentIndex(shown)

    def set_lists(self, anki_formats: list[str], anki_decks: list[str], dictionaries: list[str]) -> None:
        """What Anki and Yomitan answered, once the window is already open: the choices made in it stay."""
        self._lists, self._loading = (anki_formats, anki_decks, dictionaries), False
        for n in anki_formats:
            if n and self.anki_format.findData(n) < 0:
                self.anki_format.addItem(tr("Yomitan card model “{name}”").format(name=n), n)
        deck = self.anki_deck.currentText()
        for d in anki_decks:
            if self.anki_deck.findData(d) < 0:
                self.anki_deck.addItem(d, d)
        self.anki_deck.setEditText(deck)
        self._anki_open = bool(anki_decks)
        old = self.known_decks
        self.known_decks = self._deck_tree(anki_decks, old.checked_decks())
        self._known_form.replaceWidget(old, self.known_decks)
        old.deleteLater()
        self._on_known_changed()
        self._offer_dictionaries(self._source_dictionaries())

    def dictionaries_installed(self, backup: str) -> None:
        """A background install ended while the window is open: the list shows it. `backup`: the second language it
        brought, taken here too, otherwise OK would undo it."""
        untouched = self.backup_dict.currentData() == self._s.backup_dictionary
        self._fill_dictionaries()
        self._refresh_card_dictionaries()
        if untouched and self.backup_dict.findData(backup) >= 0:
            self.backup_dict.setCurrentIndex(self.backup_dict.findData(backup))
            self._s.backup_dictionary = backup

    def show_changes(self, settings: Settings) -> None:
        """Something was chosen in the icon's menu, or a fixed area drawn, while the window is open: shown here too,
        otherwise OK would undo it."""
        s = self._s
        for name, box in (("capture_mode", self.mode), ("lookup_key", self.lookup),
                          ("cursor_return", self.cursor_return)):
            if getattr(settings, name) != getattr(s, name):
                setattr(s, name, getattr(settings, name))
                box.setCurrentIndex(box.findData(getattr(s, name)))
        if settings.mouse_layer != s.mouse_layer:
            s.mouse_layer = settings.mouse_layer
            self.mouse_layer.setChecked(s.mouse_layer)
        if settings.auto_mode != s.auto_mode:   # (turned on without anything to make it read: both are checked)
            s.auto_mode = settings.auto_mode
            self.auto_mode.setChecked(s.auto_mode)
        if settings.region != s.region:
            s.region = copy.copy(settings.region)
            self.region_label.setText(region_text(s.region))

    # ------------------------------------------------------------ tabs
    def _reading_tab(self, settings: Settings) -> QWidget:
        self.mode = QComboBox()
        for k, label in CAPTURE_MODES.items():
            self.mode.addItem(tr(label), k)
        self.mode.setCurrentIndex(list(CAPTURE_MODES).index(settings.capture_mode))
        self.around = QComboBox()
        for k, (label, _fraction) in AROUND_SIZES.items():
            self.around.addItem(tr(label), k)
        self.around.setCurrentIndex(list(AROUND_SIZES).index(settings.around_size))
        self.around.setToolTip(tr("The smaller the area, the faster the reading; text cut at the edge of the "
                                  "area is not read."))
        self.lookup = QComboBox()
        for k, label in LOOKUP_KEYS.items():
            self.lookup.addItem(tr(label), k)
        self.lookup.setCurrentIndex(list(LOOKUP_KEYS).index(settings.lookup_key))
        self.select = QComboBox()
        for k, label in SELECT_KEYS.items():
            self.select.addItem(tr(label), k)
        self.select.setCurrentIndex(list(SELECT_KEYS).index(settings.select_key))
        self.select.setToolTip(tr("Hold the key at the start of the text, move the mouse to the end (without "
                                  "clicking), release: the text is copied."))
        self.hover_delay = QComboBox()
        for ms in sorted({*HOVER_DELAYS, settings.hover_delay_ms}):   # another one, set by hand in the file: kept
            self.hover_delay.addItem(tr("None") if not ms else f"{ms} ms", ms)
        self.hover_delay.setCurrentIndex(max(self.hover_delay.findData(settings.hover_delay_ms), 0))
        self.hover_delay.setToolTip(tr("The card only appears once the mouse stops on the word: it no longer "
                                       "flickers when the mouse crosses the text."))
        self.text_change = QComboBox()
        for k, label in TEXT_CHANGES.items():
            self.text_change.addItem(tr(label), k)
        self.text_change.setCurrentIndex(list(TEXT_CHANGES).index(settings.text_change))
        self.text_change.setToolTip(tr("When the automatic mode does not read it again."))

        area = QFormLayout()
        area.addRow(tr("Area read by {key}:").format(key=key_label(settings.hotkey)), self.mode)
        self.region_label = QLabel(region_text(settings.region))
        area.addRow(tr("Current fixed area:"), self.region_label)
        area.addRow(tr("Size around the mouse:"), self.around)
        look = QFormLayout()
        look.addRow(tr("Key to hold to look up:"), self.lookup)
        look.addRow(tr("Wait before the card appears:"), self.hover_delay)
        look.addRow(tr("Key to hold to copy text:"), self.select)
        area.addRow(tr("When the text changes on screen:"), self.text_change)
        return self._page(self._group(tr("What is read"), area), self._group(tr("Look up and copy"), look),
                          self._auto_group(settings))

    def _auto_group(self, settings: Settings) -> QGroupBox:
        """Automatic mode, checked or unchecked in its frame's title: what makes Uyomi read again, and after how long."""
        self.auto_mode = QGroupBox(tr("Automatic mode (games, visual novels)"))
        self.auto_mode.setCheckable(True)
        self.auto_mode.setChecked(settings.auto_mode)
        self.auto_change = QCheckBox(tr("When what is on the screen changes"))
        self.auto_change.setToolTip(tr("A new line of dialogue, a page turned… If you close the overlay with a click, "
                                       "Uyomi reads again only if the click changed the text."))
        self.auto_change.setChecked(settings.auto_on_change)
        self.auto_click = QCheckBox(tr("When a click closes the overlay"))
        self.auto_click.setToolTip(tr("The click that closes the overlay also shows the next line of the game. Nothing "
                                      "is shown if no text is found."))
        self.auto_click.setChecked(settings.auto_on_click)
        self.auto_window = QCheckBox(tr("Only in the window read (paused while you are in another one)"))
        self.auto_window.setToolTip(tr("Alt+Tab or a click in another window: nothing is read there. Back on the "
                                       "window, Uyomi reads it again. Unchecked: useful to follow a video on one "
                                       "screen while you work on the other."))
        self.auto_window.setChecked(settings.auto_window)
        self.auto_delay = QSlider(Qt.Orientation.Horizontal)   # tenths of a second
        self.auto_delay.setRange(0, AUTO_DELAY_MAX // 100)
        self.auto_delay.setPageStep(5)
        self.auto_seconds = QDoubleSpinBox()                   # the same value, to type it or change it by one tenth
        self.auto_seconds.setRange(0, AUTO_DELAY_MAX / 1000)
        self.auto_seconds.setDecimals(1)
        self.auto_seconds.setSingleStep(0.1)
        self.auto_seconds.setSuffix(" s")
        self.auto_delay.valueChanged.connect(lambda v: self.auto_seconds.setValue(v / 10))
        self.auto_seconds.valueChanged.connect(lambda v: self.auto_delay.setValue(round(v * 10)))
        self.auto_delay.setValue(round(settings.auto_delay_ms / 100))
        wait = QWidget()
        box = QHBoxLayout(wait)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.auto_delay, 1)
        box.addWidget(self.auto_seconds)
        wait.setToolTip(tr("Longer if the game shows its text slowly. A text still being written is always waited for "
                           "after a change."))
        form = QFormLayout(self.auto_mode)
        form.addRow(Hint(tr("Read once with {read}: Uyomi then reads the same area again by itself. {close} stops it "
                            "until your next read.").format(read=key_label(settings.hotkey),
                                                            close=key_label(settings.close_key))))
        form.addRow(self.auto_change)
        form.addRow(self.auto_click)
        form.addRow(tr("Wait before reading again:"), wait)
        form.addRow(self.auto_window)
        form.addRow(Hint(tr("Also in the menu of the う icon. A shortcut can turn it on and off: Keys and mouse tab.")))
        self.auto_mode.toggled.connect(self._on_auto_toggled)
        for box in (self.auto_change, self.auto_click):
            box.toggled.connect(self._on_auto_trigger)
        return self.auto_mode

    def _on_auto_toggled(self, on: bool) -> None:
        if on and not (self.auto_change.isChecked() or self.auto_click.isChecked()):
            self.auto_change.setChecked(True)
            self.auto_click.setChecked(True)
        self._sync_enabled()

    def _on_auto_trigger(self, _on: bool) -> None:
        """Nothing left to make it read again: the mode is off, and looks so."""
        if not (self.auto_change.isChecked() or self.auto_click.isChecked()):
            self.auto_mode.setChecked(False)
        self._sync_enabled()

    def _controls_tab(self, settings: Settings) -> QWidget:
        """Keys and mouse: the shortcuts, then the click and the wheel on the overlay, then the mouse on the overlay
        (for games) and everything that depends on it, checked or unchecked at once in its frame's title."""
        keys = self._keys_groups(settings)
        self.close_click = QCheckBox(tr("A click outside the card closes the overlay"))
        self.close_click.setChecked(settings.close_on_click)
        self.scroll_close = QCheckBox(tr("Scrolling the page (trackpad, wheel) closes the overlay"))
        self.scroll_close.setToolTip(tr("Except on a highlighted word, with the option below. With the mouse on the "
                                        "overlay, its own option about the wheel decides instead."))
        self.scroll_close.setChecked(settings.scroll_closes)
        if ScrollWatcher is None:    # Windows
            self.wheel_adjust = QCheckBox(tr("Wheel on the word: up lengthens it, down shortens it"))
            self.wheel_adjust.setToolTip(tr("Without the mouse on the overlay, the wheel is only taken while a card "
                                            "is shown; the rest of the time, it scrolls the page as usual."))
        else:                        # Mac: below the scrolling that closes the overlay
            self.wheel_adjust = QCheckBox(tr("On a highlighted word, the wheel changes its length"))
            self.wheel_adjust.setToolTip(tr("Rest the mouse a moment on the highlighted word or on its card: the "
                                            "wheel then changes the length of the word instead of closing the "
                                            "overlay. Needs the Accessibility permission for Uyomi, asked when "
                                            "you turn this on."))
        self.wheel_adjust.setChecked(settings.wheel_adjust)
        click_wheel = QFormLayout()
        click_wheel.addRow(self.close_click)
        if ScrollWatcher is not None:   # Mac
            click_wheel.addRow(self.scroll_close)
        click_wheel.addRow(self.wheel_adjust)

        # mouse on the overlay: the checkbox is in the frame's title, which grays out everything it contains
        self.mouse_layer = QGroupBox(tr("Mouse on the overlay (for games)"))
        self.mouse_layer.setCheckable(True)
        self.mouse_layer.setChecked(settings.mouse_layer)
        if hasattr(MouseLayer, "ask_permission"):   # Mac: event tap, permission asked when checking
            self.mouse_layer.setToolTip(tr("For games. Needs the Accessibility permission for Uyomi, asked when "
                                           "you turn this on."))
        self.cursor_return = QComboBox()
        for k, label in CURSOR_RETURNS.items():
            self.cursor_return.addItem(tr(label), k)
        self.cursor_return.setCurrentIndex(list(CURSOR_RETURNS).index(settings.cursor_return))
        # leave the overlay in a single gesture (Windows and Mac)
        self.layer_click = QCheckBox(tr("A click outside the card also goes to the game"))
        self.layer_click.setToolTip(tr("One click closes the overlay and clicks in the game, under Uyomi's "
                                       "pointer. Unchecked: the click only closes the overlay."))
        self.layer_click.setChecked(settings.layer_click_passes)
        self.layer_wheel = QCheckBox(tr("The wheel outside the word goes to the game and closes the overlay"))
        self.layer_wheel.setToolTip(tr("On the highlighted word or on its card, the wheel still changes the length "
                                       "of the word. Unchecked: elsewhere, the wheel does nothing."))
        self.layer_wheel.setChecked(settings.layer_wheel_passes)
        layer = QFormLayout(self.mouse_layer)
        layer.addRow(Hint(tr("While you read, the game or program underneath no longer sees the mouse move.")))
        layer.addRow(tr("After reading, the mouse goes back:"), self.cursor_return)
        if self._layer_passes():
            layer.addRow(self.layer_click)
            layer.addRow(self.layer_wheel)

        groups = [*keys, self._group(tr("Click and wheel"), click_wheel)]
        if MouseLayer is not None:   # system without mouse layer: neither the option nor what depends on it
            groups.append(self.mouse_layer)
        return self._page(*groups)

    def _general_tab(self, settings: Settings, autostart: bool) -> QWidget:
        self.autostart = QCheckBox(tr("Open Uyomi at login") if IS_MAC
                                   else tr("Start Uyomi when signing in to Windows"))
        self.autostart.setChecked(autostart)
        self.startup_notice = QCheckBox(tr("Show the “Ready” notification at startup (errors are always shown)"))
        self.startup_notice.setChecked(settings.startup_notice)
        self.language = QComboBox()
        self.language.addItem(tr("Automatic (macOS language)") if IS_MAC else tr("Automatic (Windows language)"),
                              AUTO_LANGUAGE)
        for code in available_languages():
            self.language.addItem(LANGUAGE_NAMES.get(code, code), code)
        self.language.setCurrentIndex(max(self.language.findData(settings.language), 0))
        start = QFormLayout()
        start.addRow(self.autostart)
        start.addRow(self.startup_notice)
        lang = QFormLayout()
        lang.addRow(tr("Language (at next start):"), self.language)
        tips = QFormLayout()
        tips.addRow(Hint(tr("Rest the mouse on a setting to see what it does. Help opens the guide; Restore "
                             "defaults undoes every change. Something does not work? The う icon › Setup check… "
                             "tests each piece and offers a button to fix it.")))
        return self._page(self._group(tr("Startup"), start), self._group(tr("Interface"), lang),
                          self._group(tr("Not sure?"), tips))

    def _dictionary_tab(self, settings: Settings, dictionaries: list[str]) -> QWidget:
        """Source of words (Yomitan / built-in), for the built-in dictionary the imported dictionaries (import,
        removal, activation, order: these list changes apply immediately, not on "OK"), and which dictionaries
        fill the card."""
        self.source = QComboBox()
        for k, label in DICTIONARY_SOURCES.items():
            self.source.addItem(tr(label), k)
        self.source.setCurrentIndex(max(self.source.findData(settings.dictionary_source), 0))
        self.dict_list = QListWidget()
        self.dict_list.setMinimumHeight(150)
        self.dict_list.itemChanged.connect(self._on_dict_checked)
        self.dict_recommended = QPushButton(tr("Recommended dictionaries…"))
        self.dict_recommended.setToolTip(tr("Choose the language of the definitions and a dictionary (JMdict, "
                                            "KANJIDIC…): Uyomi downloads and imports it."))
        self.dict_recommended.clicked.connect(lambda: self._import_dictionaries(recommended=True))
        self.dict_import = QPushButton(tr("Import…"))
        self.dict_import.clicked.connect(lambda: self._import_dictionaries())
        self.dict_remove = QPushButton(tr("Remove"))
        self.dict_remove.clicked.connect(self._remove_dictionary)
        self.dict_up, self.dict_down = QPushButton(tr("Up")), QPushButton(tr("Down"))
        self.dict_up.clicked.connect(lambda: self._move_dictionary(-1))
        self.dict_down.clicked.connect(lambda: self._move_dictionary(1))
        self.dict_list.currentRowChanged.connect(lambda _row: self._sync_dict_buttons())
        self.dict_status = Hint("")
        buttons = QHBoxLayout()
        for b in (self.dict_recommended, self.dict_import, self.dict_remove, self.dict_up, self.dict_down):
            buttons.addWidget(b)
        buttons.addStretch(1)
        self.builtin_box = QGroupBox(tr("Built-in dictionary (offline)"))
        box = QVBoxLayout(self.builtin_box)
        box.addWidget(QLabel(tr("Imported dictionaries (the first ones come first on the card):")))
        box.addWidget(self.dict_list)
        box.addLayout(buttons)
        box.addWidget(self.dict_status)
        box.addWidget(Hint(tr("Import the .zip files of Yomitan dictionaries: Jitendex or JMdict (meanings), "
                               "JMdict French (second language), KANJIDIC (kanji readings), a frequency list "
                               "(BCCWJ, JPDB…), or a recommended dictionary in one click. They are stored on this "
                               "computer.")))
        form = QFormLayout()
        form.addRow(tr("Look words up with:"), self.source)
        form.addRow(Hint(tr("Yomitan: the browser extension, which must stay open. Built-in: the dictionaries "
                             "imported below, without the browser (offline).")))
        self.source.currentIndexChanged.connect(lambda _i: self._sync_dict_buttons())
        self._fill_dictionaries()
        return self._page(self._group(tr("Source of the words"), form), self.builtin_box,
                          self._card_dictionaries_group(settings, dictionaries))

    def _card_dictionaries_group(self, settings: Settings, dictionaries: list[str]) -> QGroupBox:
        """Which dictionary gives the card's meanings, and the optional line in a second language."""
        self.main_dict = QComboBox()
        self.main_dict.addItem(tr("Automatic (the first in the list)"), AUTO_DICT)
        self.backup_dict = QComboBox()
        self.backup_dict.addItem(tr("Automatic (a dictionary in the interface language)"), AUTO_DICT)
        self.backup_dict.addItem(tr("No second language line"), NO_DICT)
        self._fixed_choices = {self.main_dict: 1, self.backup_dict: 2}   # those above, before the dictionaries
        self.card_dict_note = Hint("")
        self._offer_dictionaries(self._source_dictionaries(), (settings.main_dictionary, settings.backup_dictionary))
        form = QFormLayout()
        form.addRow(tr("Dictionary for the meanings:"), self.main_dict)
        form.addRow(tr("Second language line:"), self.backup_dict)
        form.addRow(self.card_dict_note)
        return self._group(tr("On the card"), form)

    def _source_dictionaries(self) -> list[str]:
        """Dictionaries of meanings in the source chosen in this window."""
        from .source import term_dictionary_names
        source = self.source.currentData()
        if source == self._lists_source:
            return self._lists[2]
        try:   # the other source: Yomitan's dictionaries are only known once it is in use
            return (term_dictionary_names(self.local()) or []) if source == "builtin" else []
        except Exception:  # noqa: BLE001 — unreadable database: said above the list
            return []

    def _offer_dictionaries(self, names: list[str], chosen: Optional[tuple[str, str]] = None,
                            keep: Optional[set[str]] = None) -> None:
        """Offers these dictionaries for the meanings and the second language. `chosen`: the choices (by default,
        those shown); one that is not in the list stays (browser closed, dictionary turned off…), unless `keep` says
        which ones may."""
        for i, (combo, fixed) in enumerate(self._fixed_choices.items()):
            current = chosen[i] if chosen else combo.currentData()
            while combo.count() > fixed:
                combo.removeItem(combo.count() - 1)
            for n in dict.fromkeys(names):
                combo.addItem(n, n)
            if combo.findData(current) < 0 and (keep is None or current in keep):
                combo.addItem(current, current)
            combo.setCurrentIndex(max(combo.findData(current), 0))
        missing = ("" if names or self._loading else tr("No dictionary imported yet: see above.")
                   if self.source.currentData() == "builtin"
                   else tr("Incomplete list: the browser (Yomitan API) is closed."))
        self.card_dict_note.setText((tr(
            "The card and the Anki cards created by Uyomi use these dictionaries; if the chosen dictionary does not "
            "know the word, the automatic choice takes over.") + " " + missing).strip())

    def local(self):
        if self._local is None:
            from .source import local_dictionary
            self._local = local_dictionary()
        return self._local

    def _fill_dictionaries(self, select: Optional[str] = None) -> None:
        nothing = (tr("No dictionary imported yet."), tr("Uyomi is installing dictionaries: they will appear here."))
        if self.dict_status.text() in nothing:
            self.dict_status.clear()
        self.dict_list.blockSignals(True)
        self.dict_list.clear()
        try:
            infos = self.local().dictionaries()
        except Exception as e:  # noqa: BLE001 — unreadable database: say so, importing can rebuild it
            infos = []
            self.dict_status.setText(tr("The built-in dictionary cannot be read: {error}").format(error=e))
        kinds = {"terms": tr("words"), "frequency": tr("frequency"), "kanji": tr("kanji"), "tags": tr("tags")}
        for info in infos:
            count = f"{info.terms or info.meta or info.kanji:,}".replace(",", "\u202f")
            item = QListWidgetItem(f"{info.title}   ({kinds[info.kind]}, {count})")
            item.setData(Qt.ItemDataRole.UserRole, info.title)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if info.enabled else Qt.CheckState.Unchecked)
            self.dict_list.addItem(item)
            if info.title == select:
                self.dict_list.setCurrentItem(item)
        self.dict_list.blockSignals(False)
        if not self.dict_status.text() and (not infos or self.local().installing):
            self.dict_status.setText(nothing[self.local().installing])
        self._sync_dict_buttons()

    def _sync_dict_buttons(self) -> None:
        on = self.source.currentData() == "builtin"
        self.builtin_box.setEnabled(on)
        row, n = self.dict_list.currentRow(), self.dict_list.count()
        self.dict_remove.setEnabled(row >= 0)
        self.dict_up.setEnabled(row > 0)
        self.dict_down.setEnabled(0 <= row < n - 1)

    def _current_title(self) -> Optional[str]:
        item = self.dict_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _import_dictionaries(self, recommended: bool = False) -> None:
        """Import of .zip files, or (`recommended`) download and import of a recommended dictionary."""
        from .dictionary_ui import import_dialog, recommended_dialog
        report = (recommended_dialog if recommended else import_dialog)(self.local(), self)
        if report is None:
            return
        self.dictionaries_changed = True
        self.dict_status.setText(report)
        self._fill_dictionaries()
        self._refresh_card_dictionaries()

    def _remove_dictionary(self) -> None:
        title = self._current_title()
        if not title or QMessageBox.question(
                self, tr("Remove a dictionary"),
                tr("Remove “{title}” from the built-in dictionary? You can import its .zip file again later.").format(
                    title=title)) != QMessageBox.StandardButton.Yes:
            return
        from .dictionary_ui import remove_dialog
        self.dict_status.setText(remove_dialog(self.local(), title, self))
        self.dictionaries_changed = True
        self._fill_dictionaries()
        self._refresh_card_dictionaries()

    def _move_dictionary(self, step: int) -> None:
        titles = [self.dict_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.dict_list.count())]
        row = self.dict_list.currentRow()
        if not 0 <= row + step < len(titles):
            return
        titles[row], titles[row + step] = titles[row + step], titles[row]
        self._change_list(lambda: self.local().store.reorder(titles))
        self._fill_dictionaries(select=titles[row + step])
        self._refresh_card_dictionaries()

    def _on_dict_checked(self, item: QListWidgetItem) -> None:
        title, on = item.data(Qt.ItemDataRole.UserRole), item.checkState() == Qt.CheckState.Checked
        self._change_list(lambda: self.local().store.set_enabled(title, on))
        self._refresh_card_dictionaries()

    def _change_list(self, change) -> None:
        """A change of the list, saved at once. Refused (full disk, database used by another program…): said."""
        try:
            change()
        except Exception as e:  # noqa: BLE001
            self.dict_status.setText(tr("The change could not be saved: {error}").format(error=e))
            QTimer.singleShot(0, self._fill_dictionaries)   # back to what is really saved
        self.dictionaries_changed = True

    def _refresh_card_dictionaries(self) -> None:
        """The dictionaries offered for the card follow the list above: added, removed, turned off."""
        from .card import short_dict
        from .source import term_dictionary_names
        try:
            names = term_dictionary_names(self.local()) or []
            imported = {short_dict(d.title) for d in self.local().dictionaries()}
        except Exception:  # noqa: BLE001
            return
        if self._lists_source == "builtin":
            self._lists = (*self._lists[:2], names)   # also for "Restore defaults"
        self._offer_dictionaries(names, keep=imported)

    def _card_tab(self, settings: Settings) -> QWidget:
        self.card_compact = QCheckBox(tr("Compact card: one line, with the word, its reading and two translations"))
        self.card_compact.setToolTip(tr("One translation for each of the two main meanings. A click on the word or on "
                                        "⌄ shows the whole card."))
        self.card_compact.setChecked(settings.card_compact)
        self.kanji_always = QCheckBox(tr("Always show the readings of the word's kanji\n"
                                         "(otherwise: click a kanji on the card)"))
        self.kanji_always.setChecked(settings.kanji_always)
        self.card_audio = QCheckBox(tr("▶ button to hear the word (JapanesePod101, needs Internet)"))
        self.card_audio.setToolTip(tr("The word is sent to JapanesePod101 only when you click ▶."))
        self.card_audio.setChecked(settings.card_audio)
        self.frequency_details = QCheckBox(tr("Frequency details: JLPT level, newspaper tag and the frequency "
                                              "dictionary's rank"))
        self.frequency_details.setToolTip(tr("The exact values, under the word. The bar that says how common the word is stays."))
        self.frequency_details.setChecked(settings.frequency_details)
        self.card_theme = QComboBox()
        for k, label in CARD_THEMES.items():
            self.card_theme.addItem(tr(label), k)
        self.card_theme.setCurrentIndex(max(self.card_theme.findData(settings.card_theme), 0))
        self.card_scale, scale_row = self._slider(CARD_SCALES, settings.card_scale)
        self.card_width, width_row = self._slider(CARD_WIDTHS, settings.card_width)
        self.card_opacity, opacity_row = self._slider(CARD_OPACITIES, settings.card_opacity)
        self.card_opacity.setToolTip(tr("Below 100 %, what is behind the card shows through its background."))
        self.card_senses = QComboBox()
        for n in CARD_SENSES:
            self.card_senses.addItem(str(n), n)
        self.card_senses.setCurrentIndex(max(self.card_senses.findData(settings.card_senses), 0))

        looks = QFormLayout()
        looks.addRow(self.card_compact)
        looks.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)   # Mac: sliders, not stubs
        looks.addRow(tr("Text size:"), scale_row)
        looks.addRow(tr("Width:"), width_row)
        looks.addRow(tr("Background opacity:"), opacity_row)
        looks.addRow(tr("Meanings shown:"), self.card_senses)
        looks.addRow(tr("Theme:"), self.card_theme)
        self.card_reset = QPushButton(tr("Default appearance"))
        self.card_reset.setToolTip(tr("Text size, width, opacity, meanings, theme and usual card as they were at first."))
        self.card_reset.clicked.connect(self._reset_card_looks)
        reset_row = QHBoxLayout()
        reset_row.addStretch(1)
        reset_row.addWidget(self.card_reset)
        looks.addRow(reset_row)
        looks.addRow(self._card_preview())
        form = QFormLayout()
        form.addRow(self.kanji_always)
        form.addRow(self.card_audio)
        form.addRow(self.frequency_details)
        return self._page(self._group(tr("Appearance"), looks), self._group(tr("Content"), form))

    def _keys_groups(self, settings: Settings) -> list[QGroupBox]:
        """The shortcuts: those that work anywhere, then those taken only while a card is shown."""
        K = SHORTER_KEY.upper()
        self.read_key = self._key_edit(settings.hotkey)
        self.region_key = self._key_edit(settings.region_hotkey)
        self.auto_key = self._key_edit(settings.auto_hotkey)
        self.auto_key.setToolTip(tr("Optional: leave it empty if you do not need it."))
        self.anki_key = self._key_edit(settings.anki_hotkey)
        self.shorter_key = self._key_edit(settings.shorter_hotkey)
        self.longer_key = self._key_edit(settings.longer_hotkey)
        screen = QFormLayout()
        screen.addRow(tr("Read the screen:"), self.read_key)
        screen.addRow(tr("Choose the fixed area:"), self.region_key)
        screen.addRow(tr("Automatic mode on / off:"), self.auto_key)
        screen.addRow(Hint(tr("To change a shortcut: click in its field, then press the keys you want. The "
                               "cross empties a field.")))
        form = QFormLayout()
        form.addRow(tr("Add the word to Anki:"), self.anki_key)
        form.addRow(tr("Shorten the word:"), self.shorter_key)
        form.addRow(tr("Lengthen the word:"), self.longer_key)
        keys = dict(shift_k=key_label(f"shift+{K}"), ctrl_k=key_label(f"ctrl+{K}"), ctrl=key_label("ctrl"), k=K)
        form.addRow(Hint(tr("These keys work only while a card is shown, so they never get in the way. Shorten / "
                             "lengthen follow the key to hold to look up (Reading tab): {k} alone with no key, "
                             "{ctrl_k} if you look up with {ctrl}. Leave them empty if a game needs these "
                             "keys.").format(**keys)))
        return [self._group(tr("Shortcuts"), screen), self._group(tr("Shortcuts while a card is shown"), form)]

    def _anki_tab(self, settings: Settings, anki_formats: list[str], anki_decks: list[str]) -> QWidget:
        self._anki_open = bool(anki_decks)
        self.anki_format = QComboBox()
        self.anki_format.addItem(tr("Uyomi — minimal card with kanji (recommended)"), "uyomi")
        names = [n for n in anki_formats if n]
        if settings.anki_format not in names + ["uyomi"]:
            names.append(settings.anki_format)
        for n in names:
            self.anki_format.addItem(tr("Yomitan card model “{name}”").format(name=n), n)
        self.anki_format.setCurrentIndex(max(self.anki_format.findData(settings.anki_format), 0))
        self.anki_deck = QComboBox()
        self.anki_deck.setEditable(True)
        self.anki_deck.setMinimumContentsLength(28)   # "Japanese::Vocab::Genki 1" in full
        self.anki_deck.addItem(tr("(deck of the Yomitan card model)"), "")
        for d in anki_decks:
            self.anki_deck.addItem(d, d)
        i = self.anki_deck.findData(settings.anki_deck)
        if i < 0:
            self.anki_deck.addItem(settings.anki_deck, settings.anki_deck)
            i = self.anki_deck.count() - 1
        self.anki_deck.setCurrentIndex(i)
        known = query_decks(settings.anki_known_query)
        self._custom_query = settings.anki_known_query if known is None else None   # lookup typed by hand
        self.known_decks = self._deck_tree(anki_decks, known or [])
        self.known_label = Hint("")
        self._on_known_changed()
        self.anki_dupes = QCheckBox(tr("Show on the card whether the word is already in Anki (all note types)"))
        self.anki_dupes.setChecked(settings.anki_check_duplicates)
        self.anki_audio = QCheckBox(tr("Pronunciation of the word on Uyomi cards (JapanesePod101, needs Internet)"))
        self.anki_audio.setToolTip(tr("The recording of the word is downloaded from JapanesePod101 (Yomitan's default "
                                      "audio source) into the Audio field of the card. The first time, Uyomi adds "
                                      "this field to the Uyomi note type: Anki may ask you to confirm, then to do "
                                      "a full sync. Yomitan card models use Yomitan's own audio."))
        self.anki_audio.setChecked(settings.anki_audio)
        adding = QFormLayout()
        adding.addRow(tr("Card model:"), self.anki_format)
        adding.addRow(tr("Deck to add to:"), self.anki_deck)
        adding.addRow(self.anki_audio)
        known = self._known_form = QFormLayout()
        known.addRow(self.anki_dupes)
        known.addRow(QLabel(tr("Words already known: search these decks (subdecks included)")))
        known.addRow(self.known_decks)
        known.addRow(self.known_label)
        return self._page(self._group(tr("Adding words"), adding), self._group(tr("Already in Anki"), known))

    def _deck_tree(self, decks: list[str], checked: list[str]) -> DeckTree:
        tree = DeckTree(decks, checked)
        tree.itemChanged.connect(self._on_known_changed)
        return tree

    def _known_query(self) -> str:
        decks = self.known_decks.checked_decks()
        if self._custom_query is not None and not decks:
            return self._custom_query          # previous custom lookup: kept as long as nothing is checked
        return decks_query(decks)

    def _on_known_changed(self, *_args) -> None:
        q = self._known_query()
        text = (tr("No deck checked: the whole collection.") if q == "deck:*"
                else tr("Anki search: {query}").format(query=q))
        if self._loading:
            text += " " + tr("Asking Anki for your decks…")
        elif self.known_decks.topLevelItemCount() == 0 or not self._anki_open:
            text += " " + tr("Anki is closed: open it to see all your decks.")
        self.known_label.setText(text)

    @staticmethod
    def _slider(values: range, value: int) -> tuple[QSlider, QWidget]:
        """Horizontal slider over `values` (percentages), with its value shown on its right."""
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(values.start, values.stop - 1)
        slider.setSingleStep(5)
        slider.setPageStep(10)
        slider.setValue(value)
        label = QLabel()
        label.setMinimumWidth(48)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def show(v: int) -> None:
            label.setText(f"{v} %")
        slider.valueChanged.connect(show)
        show(value)
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(slider, 1)
        box.addWidget(label)
        return slider, row

    def _card_preview(self) -> QWidget:
        """Preview of the card, redrawn at each change of its appearance, over a game-like background
        (the opacity shows)."""
        from .overlay import CardPopup

        class Backdrop(QWidget):
            def paintEvent(self, event) -> None:  # noqa: N802
                from PySide6.QtGui import QColor, QLinearGradient, QPainter
                p = QPainter(self)
                g = QLinearGradient(0, 0, self.width(), self.height())
                g.setColorAt(0, QColor(74, 82, 92))
                g.setColorAt(1, QColor(196, 106, 80))
                p.fillRect(self.rect(), g)
                p.setPen(QColor(255, 255, 255, 150))
                font = p.font()
                font.setPixelSize(18)
                p.setFont(font)
                for i in range(self.height() // 30 + 1):
                    p.drawText(14, 30 + i * 30, PREVIEW_BACKDROP[i % len(PREVIEW_BACKDROP)])
                p.end()

        self.preview_area = QScrollArea()
        self.preview_area.setFixedHeight(240)
        self.preview_area.setWidgetResizable(True)   # the background fills the frame; scrollbars if the card is bigger
        self.preview_backdrop = Backdrop()
        self.preview = CardPopup(parent=self.preview_backdrop)
        self.preview_area.setWidget(self.preview_backdrop)
        for slider in (self.card_scale, self.card_width, self.card_opacity):
            slider.valueChanged.connect(lambda _v: self._update_preview())
        for combo in (self.card_senses, self.card_theme):
            combo.currentIndexChanged.connect(lambda _i: self._update_preview())
        for box in (self.frequency_details, self.card_compact):
            box.toggled.connect(lambda _on: self._update_preview())
        self._update_preview()
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 6, 0, 0)
        col.addWidget(QLabel(tr("Preview:")))
        col.addWidget(self.preview_area)
        return box

    def _reset_card_looks(self) -> None:
        """Appearance of the card back to the defaults (as before these settings existed); taken with OK or Apply."""
        d = Settings()
        self.card_compact.setChecked(d.card_compact)
        self.card_scale.setValue(d.card_scale)
        self.card_width.setValue(d.card_width)
        self.card_opacity.setValue(d.card_opacity)
        self.card_senses.setCurrentIndex(max(self.card_senses.findData(d.card_senses), 0))
        self.card_theme.setCurrentIndex(max(self.card_theme.findData(d.card_theme), 0))

    def _update_preview(self) -> None:
        from .card import card_html
        self.preview.set_style(self.card_scale.value() / 100, self.card_theme.currentData(),
                               self.card_width.value() / 100, self.card_opacity.value() / 100)
        self.preview.set_card(card_html([PREVIEW_ENTRY], max_senses=int(self.card_senses.currentData()),
                                        kanji_links=True, anki_button_shown=True,
                                        frequency_details=self.frequency_details.isChecked(),
                                        compact=self.card_compact.isChecked()))
        margin = 16
        self.preview.move(margin, margin)
        self.preview_backdrop.setMinimumSize(self.preview.width() + 2 * margin, self.preview.height() + 2 * margin)
        self.preview.show()
        self.preview.update()
        self.preview_backdrop.update()

    @staticmethod
    def _group(title: str, form: QFormLayout) -> QGroupBox:
        """Titled frame around settings that go together."""
        group = QGroupBox(title)
        group.setLayout(form)
        return group

    @staticmethod
    def _page(*groups: QWidget) -> QWidget:
        """A tab: frames one below the other, the remaining space at the bottom."""
        page = QWidget()
        box = QVBoxLayout(page)
        for group in groups:
            box.addWidget(group)
        box.addStretch(1)
        return page

    @staticmethod
    def _key_edit(spec: str) -> QKeySequenceEdit:
        edit = QKeySequenceEdit(QKeySequence(spec_to_qt(spec)))
        if hasattr(edit, "setMaximumSequenceLength"):
            edit.setMaximumSequenceLength(1)
        if hasattr(edit, "setClearButtonEnabled"):
            edit.setClearButtonEnabled(True)
        return edit

    @staticmethod
    def _spec(edit: QKeySequenceEdit) -> Optional[str]:
        return qt_to_spec(edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText))

    @staticmethod
    def _layer_passes() -> bool:
        """This system's mouse layer can let a click or the wheel through (Windows and Mac)."""
        return MouseLayer is not None and hasattr(MouseLayer, "take_left")

    def _sync_enabled(self, *_args) -> None:
        """Irrelevant settings grayed out: size outside the "around the mouse" mode, delay with a key, what
        the mouse and wheel do on the overlay without the mouse layer, and "Scrolling the page closes the overlay"
        with it (Mac: its wheel option then decides)."""
        self.around.setEnabled(self.mode.currentData() == "around")
        self.hover_delay.setEnabled(self.lookup.currentData() == "none")
        self.text_change.setEnabled(not (self.auto_mode.isChecked() and self.auto_change.isChecked()))
        layer = self.mouse_layer.isChecked()
        self.cursor_return.setEnabled(layer)
        self.layer_click.setEnabled(layer and self.close_click.isChecked())
        self.layer_wheel.setEnabled(layer)
        self.scroll_close.setEnabled(not (layer and self._layer_passes()))
        # audio: Uyomi note only (chosen, or always with the built-in dictionary)
        self.anki_audio.setEnabled(self.anki_format.currentData() == "uyomi"
                                   or self.source.currentData() == "builtin")

    def _on_lookup_changed(self, _index: int) -> None:
        """Lookup key changed: shorten / lengthen follow it (editable afterwards)."""
        self._sync_enabled()
        new = self.lookup.currentData()
        for edit in (self.shorter_key, self.longer_key):
            spec = self._spec(edit)
            moved = follow_lookup_key(spec, self._lookup_prev, new)
            if moved != spec:
                edit.setKeySequence(QKeySequence(spec_to_qt(moved)))
        self._lookup_prev = new

    def _accept(self) -> None:
        if self._collect():
            self.accept()

    def _apply(self) -> None:
        if self._collect():
            self.applied.emit()

    def _collect(self) -> bool:
        """Settings of the window into result_settings(); False (with a message) if a shortcut is invalid."""
        spec = self._spec
        read, region, anki = spec(self.read_key), spec(self.region_key), spec(self.anki_key)
        # shorten / lengthen and the automatic mode may stay empty (disabled); the others are required
        auto = "" if self.auto_key.keySequence().isEmpty() else spec(self.auto_key)
        shorter = "" if self.shorter_key.keySequence().isEmpty() else spec(self.shorter_key)
        longer = "" if self.longer_key.keySequence().isEmpty() else spec(self.longer_key)
        if (not all((read, region, anki)) or shorter is None or longer is None
                or auto is None or typing_key(read) or typing_key(region) or (auto and typing_key(auto))):
            QMessageBox.warning(self, tr("Invalid shortcut"),
                                tr("Choose a simple combination, for example {a} or {b}.").format(
                                    a=key_label("alt+s"), b=key_label("ctrl+alt+f1")))
            return False
        used = [read, region, anki, self._s.close_key] + [k for k in (shorter, longer, auto) if k]
        if len(set(used)) < len(used):
            QMessageBox.warning(self, tr("Identical shortcuts"), tr("Each shortcut must be different."))
            return False
        lookup, select = self.lookup.currentData(), self.select.currentData()
        if select != "none" and select == lookup:
            QMessageBox.warning(self, tr("Identical keys"),
                                tr("The key to copy must be different from the key to look up."))
            return False
        s = self._s
        s.hotkey, s.region_hotkey, s.anki_hotkey = read, region, anki
        s.shorter_hotkey, s.longer_hotkey = shorter, longer
        s.wheel_adjust = self.wheel_adjust.isChecked()
        s.anki_format = self.anki_format.currentData() or "uyomi"
        deck = self.anki_deck.currentText().strip()
        s.anki_deck = "" if deck == self.anki_deck.itemText(0) else deck   # the first choice: Yomitan's deck
        s.anki_check_duplicates = self.anki_dupes.isChecked()
        s.anki_audio = self.anki_audio.isChecked()
        s.anki_known_query = self._known_query()
        s.kanji_always = self.kanji_always.isChecked()
        s.main_dictionary = self.main_dict.currentData() or AUTO_DICT
        s.backup_dictionary = self.backup_dict.currentData() or AUTO_DICT
        s.lookup_key, s.select_key = lookup, select
        s.capture_mode = self.mode.currentData()
        s.around_size = self.around.currentData()
        s.hover_delay_ms = int(self.hover_delay.currentData())
        s.mouse_layer = self.mouse_layer.isChecked()
        s.cursor_return = self.cursor_return.currentData()
        s.close_on_click = self.close_click.isChecked()
        s.layer_click_passes = self.layer_click.isChecked()
        s.layer_wheel_passes = self.layer_wheel.isChecked()
        s.scroll_closes = self.scroll_close.isChecked()
        s.text_change = self.text_change.currentData()
        s.auto_mode = self.auto_mode.isChecked()
        s.auto_on_change = self.auto_change.isChecked()
        s.auto_on_click = self.auto_click.isChecked()
        s.auto_delay_ms = self.auto_delay.value() * 100
        s.auto_window = self.auto_window.isChecked()
        s.auto_hotkey = auto
        s.language = self.language.currentData() or AUTO_LANGUAGE
        s.startup_notice = self.startup_notice.isChecked()
        s.card_scale = self.card_scale.value()
        s.card_theme = self.card_theme.currentData()
        s.card_width = self.card_width.value()
        s.card_opacity = self.card_opacity.value()
        s.card_senses = int(self.card_senses.currentData())
        s.card_audio = self.card_audio.isChecked()
        s.frequency_details = self.frequency_details.isChecked()
        s.card_compact = self.card_compact.isChecked()
        s.dictionary_source = self.source.currentData()
        return True

    def result_settings(self) -> tuple[Settings, bool]:
        return self._s, self.autostart.isChecked()
