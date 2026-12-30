"""The う icon and its menus: state of the connections, and the few settings changed there."""
from __future__ import annotations

import logging
import webbrowser

from PySide6.QtCore import QTimer
from PySide6.QtGui import QActionGroup, QCursor, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .config import CAPTURE_MODES, CURSOR_RETURNS, follow_lookup_key
from .i18n import N_, tr
from .native import VK, MouseLayer
from .platform_ui import IS_MAC, key_label
from .source import builtin

log = logging.getLogger("uyomi")
# Connection states (quick menu): (answers, does not answer, not checked yet)
LINK_LABELS = {
    "yomitan": (N_("✓ Yomitan (browser)"), N_("✗ Yomitan does not answer: browser closed?"), "… Yomitan"),
    "anki": ("✓ Anki", N_("✗ Anki closed: no ＋ or ✓"), "… Anki"),
}
# same menu line in offline mode (built-in dictionary)
BUILTIN_LINK_LABEL = (N_("✓ Built-in dictionary"), N_("✗ No dictionary imported: see Settings"), N_("… Dictionary"))


def tray_icon() -> QIcon:
    from .icon import app_icon
    return app_icon()  # Uyomi's う icon, as on the desktop shortcut (assets/uyomi.ico)


class TrayPart:
    """Part of App: the icon next to the clock (Mac: in the menu bar), its menus, and what is chosen there."""

    def _make_tray(self) -> QSystemTrayIcon:
        if IS_MAC:   # menu bar: silhouette of the う icon, in the bar's colors (light / dark)
            from .icon import menu_bar_icon
            tray = QSystemTrayIcon(menu_bar_icon())
        else:
            tray = QSystemTrayIcon(self.icon)
        menu = QMenu()
        self._act_read = menu.addAction("")
        self._act_read.triggered.connect(lambda: QTimer.singleShot(250, self.read_screen))  # menu closed first
        self._act_region = menu.addAction("")
        self._act_region.triggered.connect(lambda: QTimer.singleShot(250, self.pick_region))
        menu.addAction(tr("Close the overlay")).triggered.connect(self.close_overlay)
        self._mode_actions = {key: [] for key in CAPTURE_MODES}
        self._layer_actions: list = []
        self._return_actions = {key: [] for key in CURSOR_RETURNS}
        menu.addSeparator()
        if IS_MAC:
            # Mac: a click on the menu bar icon opens its only menu, which therefore includes the quick menu
            self._add_link_actions(menu)
            menu.addSeparator()
            self._add_lookup_actions(menu)
        modes = menu.addMenu(tr("Area to read"))
        self._add_mode_actions(modes)
        if MouseLayer is not None:
            self._add_layer_action(menu)
        menu.addSeparator()
        menu.addAction(tr("Settings…")).triggered.connect(self.open_settings)
        menu.addAction(tr("Setup check…")).triggered.connect(self.open_setup)
        self._add_help_menu(menu.addMenu(tr("Help")))
        menu.addSeparator()
        menu.addAction(tr("Quit")).triggered.connect(self.qapp.quit)
        tray.setContextMenu(menu)
        self._menu = menu
        if IS_MAC:
            self._quick = None
            menu.aboutToShow.connect(self._on_menu_opened)
        else:
            self._quick = self._make_quick_menu()
            tray.activated.connect(self._on_tray_activated)
        tray.show()
        self.tray = tray
        self._refresh_menu()
        return tray

    def _add_mode_actions(self, menu: QMenu, indent: str = "") -> None:
        group = QActionGroup(menu)
        for key, label in CAPTURE_MODES.items():
            act = menu.addAction(indent + tr(label))
            act.setCheckable(True)
            act.setActionGroup(group)
            act.triggered.connect(lambda _=False, k=key: self.set_capture_mode(k))
            self._mode_actions[key].append(act)

    def _add_help_menu(self, menu: QMenu) -> None:
        """Help: the guide, reporting a problem (the diagnostic copied, the issue page opened), and the version,
        the first thing asked in a bug report."""
        from . import GUIDE_URL, __version__
        menu.addAction(tr("User guide (opens the browser)")).triggered.connect(lambda: webbrowser.open(GUIDE_URL))
        menu.addAction(tr("Report a problem…")).triggered.connect(self.report_problem)
        menu.addAction(tr("Copy the diagnostic (for a bug report)")).triggered.connect(self.copy_diagnostic)
        menu.addSeparator()
        menu.addAction(tr("Uyomi {version}").format(version=__version__)).setEnabled(False)

    def _add_layer_action(self, menu: QMenu) -> None:
        act = menu.addAction(tr("Mouse on the overlay"))
        act.setCheckable(True)
        act.setToolTip(tr("While reading, the game or program underneath no longer sees the mouse"))
        act.triggered.connect(self.set_mouse_layer)
        self._layer_actions.append(act)

    def _make_quick_menu(self) -> QMenu:
        """Menu of the left click on the icon: the settings changed often, nothing else."""
        menu = QMenu()
        menu.setToolTipsVisible(True)
        self._add_link_actions(menu)
        menu.addSeparator()
        self._add_lookup_actions(menu)
        menu.addSeparator()
        if MouseLayer is not None:   # without a mouse layer (Mac): neither the option nor the cursor return
            self._add_layer_action(menu)
            menu.addSeparator()
            self._menu_title(menu, tr("Mouse return"))
            group = QActionGroup(menu)
            for key, label in CURSOR_RETURNS.items():
                act = menu.addAction("   " + tr(label))
                act.setCheckable(True)
                act.setActionGroup(group)
                act.triggered.connect(lambda _=False, k=key: self.set_cursor_return(k))
                self._return_actions[key].append(act)
            menu.addSeparator()
        self._menu_title(menu, tr("Area to read"))
        self._add_mode_actions(menu, indent="   ")
        return menu

    def _add_link_actions(self, menu: QMenu) -> None:
        """State of Yomitan and Anki (status only, nothing to click)."""
        self._menu_title(menu, tr("Connections"))
        self._link_actions = {name: menu.addAction("") for name in ("yomitan", "anki")}
        for act in self._link_actions.values():
            act.setEnabled(False)

    def _add_lookup_actions(self, menu: QMenu) -> None:
        """One item: look words up on plain hover. Holding a key to look up is chosen in Settings › Reading."""
        act = menu.addAction(tr("Look up on hover"))
        act.setCheckable(True)
        act.setToolTip(tr("Rest the mouse on a word to see its card. To look up only while holding a key: "
                          "Settings › Reading."))
        act.triggered.connect(lambda _=False: self.set_lookup_key("none"))
        self._lookup_actions = {"none": act}
        act = self._auto_action = menu.addAction("")   # automatic mode, and its shortcut
        act.setCheckable(True)
        act.setToolTip(tr("For games and visual novels: Uyomi reads again by itself. When, and after how long, is "
                          "chosen in Settings › Reading."))
        act.triggered.connect(self.set_auto_mode)

    def _on_menu_opened(self) -> None:
        """Mac: the icon's menu opens; states updated, connections checked again."""
        self._refresh_menu()
        self._check_links()

    @staticmethod
    def _menu_title(menu: QMenu, text: str) -> None:
        """Section title (bold, not clickable) in the quick menu."""
        act = menu.addAction(text)
        act.setEnabled(False)
        font = act.font()
        font.setBold(True)
        act.setFont(font)

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:   # left click: quick menu
            self._refresh_menu()
            self._quick.popup(QCursor.pos())
            self._check_links()   # state checked again: the menu updates if it changed

    def _refresh_menu(self) -> None:
        self._act_read.setText(tr("Read the screen ({key})").format(key=key_label(self.s.hotkey)))
        self._act_region.setText(tr("Choose the fixed area… ({key})").format(key=key_label(self.s.region_hotkey)))
        for key, acts in self._mode_actions.items():
            for act in acts:
                act.setChecked(key == self.s.capture_mode)
                act.setEnabled(key != "region" or bool(self.s.region))
        for act in getattr(self, "_lookup_actions", {}).values():   # checked again even when clicked while on
            act.setChecked(self.s.lookup_key == "none")
        auto = getattr(self, "_auto_action", None)
        if auto is not None:
            key = f" ({key_label(self.s.auto_hotkey)})" if self.s.auto_hotkey else ""
            auto.setText(tr("Automatic mode") + key)
            auto.setChecked(self.s.auto_mode)
        for act in self._layer_actions:
            act.setChecked(self.s.mouse_layer)
        for key, acts in self._return_actions.items():
            for act in acts:
                act.setChecked(key == self.s.cursor_return)
                act.setEnabled(self.s.mouse_layer)
        tip = tr("Uyomi — {key}: read ({mode})").format(key=key_label(self.s.hotkey),
                                                         mode=tr(CAPTURE_MODES[self.s.capture_mode]).lower())
        links = getattr(self, "links", {})
        for name, label in LINK_LABELS.items():
            if name == "yomitan" and builtin(getattr(self, "yomitan", None)):
                label = BUILTIN_LINK_LABEL
            up = links.get(name)
            act = getattr(self, "_link_actions", {}).get(name)
            if act is not None:
                act.setText("   " + tr(label[0] if up else label[1] if up is False else label[2]))
            if up is False:
                tip += "\n" + tr(label[1]).lstrip("✗ ")
        self.tray.setToolTip(tip)   # the icon itself never changes

    # ------------------------------------------------------------ choices made in the menus
    def _keep_choice(self) -> None:
        """A setting changed outside the settings window: saved, shown in the menu, and in that window if it is
        open (its OK would undo it otherwise)."""
        self._save_settings()
        self._refresh_menu()
        if self._settings_dlg is not None:
            self._settings_dlg.show_changes(self.s)

    def set_lookup_key(self, key: str) -> None:
        """Key to hold to look up (quick menu). Shorten / lengthen the word follow it, as
        in the settings (Shift+Q becomes Ctrl+Q), unless they would land on another shortcut."""
        old = self.s.lookup_key
        if key == old or (key != "none" and key == self.s.select_key):
            self._refresh_menu()
            return
        shorter = follow_lookup_key(self.s.shorter_hotkey, old, key)
        longer = follow_lookup_key(self.s.longer_hotkey, old, key)
        taken = {self.s.hotkey, self.s.region_hotkey, self.s.anki_hotkey, self.s.close_key, self.s.auto_hotkey}
        if shorter != longer and not {shorter, longer} & taken:
            self._set_adjust_keys(False)   # picked up with the new keys at the next card
            self.s.shorter_hotkey, self.s.longer_hotkey = shorter, longer
        self.s.lookup_key = key
        self.lookup_vk = None if key == "none" else VK[key]
        self._keep_choice()
        log.info("lookup key: %s (shorter / longer word: %s / %s)", key, self.s.shorter_hotkey,
                 self.s.longer_hotkey)

    def set_mouse_layer(self, on: bool) -> None:
        self.s.mouse_layer = bool(on)
        self._keep_choice()
        if on:
            self._ask_layer_permission()

    _layer_denied_told = False

    def _ask_layer_permission(self) -> None:
        """Option turned on: on a Mac, the Accessibility permission is requested (once granted, restart Uyomi)."""
        ask = getattr(self.layer, "ask_permission", None)
        if ask is not None and not ask():
            self._layer_denied_told = True
            self.notify(self.layer.permission_text(), error=True)

    def set_cursor_return(self, mode: str) -> None:
        self.s.cursor_return = mode
        self._keep_choice()

    def set_capture_mode(self, mode: str) -> None:
        self.s.capture_mode = mode
        self._keep_choice()

    def copy_diagnostic(self) -> None:
        """Icon menu: installation report (in English, without the text read) copied, to paste into a
        bug report."""
        from .diagnose import report
        self._set_clipboard(report())
        self.notify(tr("Diagnostic copied: paste it into your bug report (it contains no text you read)."))

    def report_problem(self) -> None:
        """Help › Report a problem…: the diagnostic copied, then GitHub's new issue page opened in the browser."""
        from . import ISSUES_URL
        self.copy_diagnostic()
        webbrowser.open(ISSUES_URL)

    # ------------------------------------------------------------ connections
    def _check_links(self) -> None:
        """Checks in the background that Yomitan (browser) and Anki answer."""
        if self._links_busy:
            return
        self._links_busy = True

        def task() -> None:
            try:
                self.bridge.links.emit(self.yomitan.listening(), self.adder.anki.listening())
            except Exception:  # noqa: BLE001 — never an error for a simple check
                self.bridge.links.emit(False, False)
        self.links_pool.submit(task)

    def _on_links(self, yomitan: bool, anki: bool) -> None:
        self._links_busy = False
        new = {"yomitan": yomitan, "anki": anki}
        if new != self.links:
            if self.links["yomitan"] is not None:
                log.info("connections: Yomitan %s, Anki %s", "ok" if yomitan else "unreachable",
                         "ok" if anki else "closed")
            self.links = new
            self._refresh_menu()
