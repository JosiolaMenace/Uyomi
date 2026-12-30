"""Uyomi's windows (settings, setup check, welcome) and the dictionaries installed in the background."""
from __future__ import annotations

import logging
import threading
from typing import Optional

from PySide6.QtCore import QTimer

from .config import Settings
from .i18n import tr
from .native import VK, autostart_enabled, set_autostart
from .platform_ui import IS_MAC, key_label
from .source import builtin, local_dictionary

log = logging.getLogger("uyomi")


class DialogsPart:
    """Part of App: its windows, and the installs of dictionaries they start.

    Settings and setup check windows are non-modal: the rest of Uyomi (Alt+S, the card) works while they are open.
    Global shortcuts are paused only while a new shortcut is being typed."""
    _settings_dlg = None
    _setup_dlg = None
    _welcome_dlg = None
    _hotkeys_paused = False

    @staticmethod
    def _bring_front(dlg) -> None:
        from .native import bring_to_front
        dlg.show()
        bring_to_front()   # Mac: the window takes the keyboard (raising a window no longer activates Uyomi)
        dlg.raise_()
        dlg.activateWindow()

    def _first_run_check(self) -> None:
        """First start. With the built-in dictionary and nothing imported yet (a new user): the basic
        dictionaries install by themselves and the welcome opens, with its one question. Otherwise (Yomitan in
        the browser, dictionaries already there): the setup check, if an essential piece is missing."""
        from .setup_check import needs_setup
        self.s.setup_shown = True
        self._save_settings()
        if builtin(self.yomitan) and not self.yomitan.listening():
            log.info("first start: basic dictionaries installed, welcome opened")
            self._install_basics()
        elif needs_setup(self.yomitan):
            log.info("incomplete installation: setup check opened")
            self.open_setup()

    # ------------------------------------------------------------ dictionaries installed in the background
    _installer = None
    _install_state = ("", 0, 0)        # what the installer does now: label, done, total
    _second_language = ""              # chosen in the welcome: its dictionary becomes the card's second line
    _install_errors: list = []         # what the last installs could not do

    def _install_basics(self) -> None:
        """The basic dictionaries (English meanings, frequency, kanji) installed in the background, and the
        welcome window opened: it shows the progress and asks for a second language."""
        from .dictionary_ui import BASE_DICTIONARIES
        self.install_dictionaries([*BASE_DICTIONARIES,
                                   *(n for n in self.s.pending_dictionaries if n not in BASE_DICTIONARIES)])
        self.open_welcome()

    def _tidy_dictionaries(self) -> None:
        """A moment after the start: disk space left by a killed import, or by an earlier Uyomi, given back. In a
        thread of its own: a few seconds for a large database, words are looked up meanwhile."""
        store = local_dictionary().store

        def task() -> None:
            store.tidy()
            store.close()
        threading.Thread(target=task, name="tidy", daemon=True).start()

    def _has_word_dictionary(self) -> bool:
        """The built-in dictionary holds a dictionary of words, even turned off (then the user chose so)."""
        try:
            return any(d.terms for d in self.yomitan.store.dictionaries())
        except Exception:  # noqa: BLE001 — unreadable database: as if empty (importing rebuilds it)
            return False

    def retry_install(self) -> None:
        """Welcome › Try again: what failed in the last install, downloaded again."""
        names = list(getattr(self._installer, "last_failed", None) or [])
        if names:
            self._install_errors = []
            self._installer.last_failed = []
            self.install_dictionaries(names)

    def install_dictionaries(self, names) -> None:
        from .dictionary_ui import second_language_of
        from .welcome import Installer
        if self._installer is None:
            self._installer = Installer(
                self.yomitan, lambda label, i, n: setattr(self, "_install_state", (label, i, n)),
                lambda imported, errors: self.bridge.installed.emit(imported, errors),
                self.bridge.install_step.emit)
        self._second_language = next(filter(None, map(second_language_of, names)), self._second_language)
        self._installer.add(names)
        self._save_pending()

    def _save_pending(self) -> None:
        """What is still to install, kept in the settings: Uyomi closed meanwhile goes on at the next start."""
        waiting = list(self._installer.waiting) if self._installer is not None else []
        if waiting != self.s.pending_dictionaries:
            self.s.pending_dictionaries = waiting
            self._save_settings()

    def _installer_state(self) -> tuple[str, int, int, bool, bool]:
        """(label, done, total, busy, failed) for the welcome window."""
        busy = self._installer is not None and self._installer.busy
        label, done, total = self._install_state
        if busy:
            return label or tr("Starting the download…"), done, total, True, False
        if self._install_errors:
            return (tr("Some dictionaries could not be installed. Check the Internet connection, then click "
                       "Try again."), 0, 0, False, True)
        return tr("Done: the dictionaries are installed."), 0, 0, False, False

    def _on_installed(self, imported: list[str], errors: list[str]) -> None:
        """Every dictionary asked is done: the app reads from them at once."""
        from .card import short_dict
        self._install_state = ("", 0, 0)
        self._install_errors = list(errors)
        self._save_pending()
        if self._second_language:   # the card's second line: the JMdict of the chosen language
            match = next((t for t in imported if t.startswith("JMdict") and self._second_language in t.lower()),
                         None)
            if match:
                self.s.backup_dictionary = short_dict(match)
                self._save_settings()
        self._apply_source()
        if self._settings_dlg is not None:   # opened meanwhile: its lists show them too
            self._settings_dlg.dictionaries_installed(self.s.backup_dictionary)
        if errors:
            self.notify(tr("Some dictionaries could not be installed: {errors}. Check the Internet connection, "
                           "then try again: Setup check › Recommended dictionaries.").format(
                errors="; ".join(errors)), error=True)
        elif imported:
            self.notify(tr("Dictionaries ready. {key}: read the screen, then point at a word.").format(
                key=key_label(self.s.hotkey)))

    # ------------------------------------------------------------ welcome
    def open_welcome(self) -> None:
        from .i18n import current_language
        from .welcome import WelcomeDialog
        dlg = WelcomeDialog(self._installer_state, current_language(), key_label(self.s.hotkey),
                            open_setup=lambda: QTimer.singleShot(0, self.open_setup), retry=self.retry_install)
        dlg.finished.connect(lambda _result: self._on_welcome_closed(dlg))
        self._welcome_dlg = dlg
        self._bring_front(dlg)
        self.ocr_pool.submit(self._check_recognition)

    def _check_recognition(self) -> None:
        """OCR thread (a sample text is read, which takes a few seconds the first time): the welcome window shows
        what is missing to read the screen, if anything is."""
        from .setup_check import OK, ocr_row
        row = ocr_row()
        if row.state != OK:
            self.bridge.recognition_row.emit(row)

    def _on_recognition_row(self, row) -> None:
        if self._welcome_dlg is not None:
            self._welcome_dlg.show_screen_row(row)

    def _on_welcome_closed(self, dlg) -> None:
        from .dictionary_ui import second_language_dictionary
        self._welcome_dlg = None
        language = dlg.second_language
        dlg.deleteLater()
        if language:
            log.info("second language of the meanings: %s", language)
            self.install_dictionaries([second_language_dictionary(language)])

    # ------------------------------------------------------------ setup check
    def open_setup(self) -> None:
        if self._setup_dlg is not None:   # already open: brought to the front
            self._bring_front(self._setup_dlg)
            return
        from .setup_check import SetupDialog, rows
        self.close_overlay()
        self._stop_picking()
        dlg = SetupDialog(lambda: rows(self.yomitan, self.adder, self.s, self.open_settings,
                                       import_dictionaries=self._import_from_setup,
                                       recommended=lambda: self._import_from_setup(recommended=True)),
                          anki_connected=self.adder.anki.connected)
        dlg.finished.connect(lambda _result: self._on_setup_closed(dlg))
        self._setup_dlg = dlg
        self._bring_front(dlg)

    def _import_from_setup(self, recommended=False) -> Optional[str]:
        """"Import dictionaries…" button of the setup check (offline mode)."""
        from .dictionary_ui import import_dialog, recommended_dialog
        dialog = recommended_dialog if recommended else import_dialog
        report = dialog(self.yomitan, self._setup_dlg)
        if report is not None:
            self._apply_source()
        return report

    def _on_setup_closed(self, dlg) -> None:
        self._setup_dlg = None
        # the setup check has just read a sample text: if the best engine works again (OneOCR crashed at
        # startup, then started fine in the check), reading goes back to it
        if self._engine_fallback and any(r.key == "ocr" and r.state == "ok" for r in getattr(dlg, "rows", [])):
            log.info("text recognition works in the setup check: OCR engine reopened")
            self.engine = None
            self.ocr_pool.submit(self._start_engine)
        dlg.deleteLater()
        self._check_links()

    # ------------------------------------------------------------ settings
    _settings_opened = 0     # number of the settings window

    def open_settings(self) -> None:
        if self._settings_dlg is not None:   # already open (Settings… clicked twice): brought to the front
            self._bring_front(self._settings_dlg)
            return
        from .settings_ui import SettingsDialog
        self.close_overlay()
        self._stop_picking()
        dlg = SettingsDialog(self.s, autostart_enabled(), dictionaries=self._known_dictionaries(ask_yomitan=False),
                             loading=True)
        dlg.finished.connect(lambda result: self._on_settings_closed(dlg, result))
        dlg.applied.connect(lambda: self._apply_settings(dlg))
        self._settings_dlg = dlg
        self._bring_front(dlg)
        # Anki and Yomitan may take seconds to answer: the window is already there, their lists come into it
        self._settings_opened += 1
        opened = self._settings_opened
        self.links_pool.submit(lambda: self.bridge.settings_lists.emit(opened, self._settings_lists()))

    def _settings_lists(self) -> tuple[list[str], list[str], list[str]]:
        """Yomitan card formats, Anki decks and dictionaries offered in the settings. Browser or
        Anki closed: seen at once, instead of waiting ~2 s for Windows to give up."""
        yomitan_up, formats, decks = self.yomitan.listening(), [], []
        if yomitan_up:
            try:
                formats = [f.get("name", "") for f in self.adder.formats(refresh=True)]
            except Exception:  # noqa: BLE001 — Yomitan unreachable: empty list
                pass
        if self.adder.anki.listening():
            try:
                decks = [d for d in (self.adder.anki.invoke("deckNames") or []) if d != "Default"]
            except Exception:  # noqa: BLE001 — Anki closed: empty list
                pass
        return formats, decks, self._known_dictionaries(yomitan_up)

    def _on_settings_lists(self, opened: int, lists) -> None:
        if self._settings_dlg is not None and opened == self._settings_opened:
            self._settings_dlg.set_lists(*lists)

    def _save_settings(self) -> None:
        try:
            self.s.save()
        except OSError as e:   # full disk, folder that cannot be written…: they still apply until Uyomi closes
            self.notify(tr("The settings could not be saved: {error}").format(error=e), error=True)

    def _on_focus_changed(self, _old, now) -> None:
        """Settings open: the global shortcuts (Alt+S…) are paused only while a shortcut field
        has the focus, so the combination can be typed there (Windows would intercept it otherwise)."""
        from PySide6.QtWidgets import QKeySequenceEdit
        if self._settings_dlg is None:
            return
        editing = False
        while now is not None:
            if isinstance(now, QKeySequenceEdit):
                editing = True
                break
            now = now.parentWidget()
        if editing and not self._hotkeys_paused:
            self._unregister_hotkeys()
            self._hotkeys_paused = True
        elif not editing and self._hotkeys_paused:
            self._register_hotkeys()
            self._hotkeys_paused = False

    def _on_settings_closed(self, dlg, result: int) -> None:
        from .settings_ui import SettingsDialog
        self._settings_dlg = None
        if self._hotkeys_paused:
            self._register_hotkeys()
            self._hotkeys_paused = False
        dlg.deleteLater()
        if getattr(dlg, "dictionaries_changed", False):   # import, removal…: done right away, even without "OK"
            self._apply_source()
        if result != SettingsDialog.DialogCode.Accepted:
            return
        self._apply_settings(dlg)

    def _apply_settings(self, dlg) -> None:
        """"OK" or "Apply" in the settings: their values become Uyomi's, and are saved."""
        from .settings_ui import SettingsDialog
        if getattr(dlg, "dictionaries_changed", False) and self._settings_dlg is dlg:   # "Apply", window open
            dlg.dictionaries_changed = False
            self._apply_source()
        edited, autostart = dlg.result_settings()
        self.close_overlay()
        old = Settings(**vars(self.s))
        new = Settings(**vars(self.s))   # current settings (fixed area chosen meanwhile…) + those of the window
        for name in SettingsDialog.FIELDS:
            setattr(new, name, getattr(edited, name))
        self.s = new
        self.lookup_vk = None if new.lookup_key == "none" else VK[new.lookup_key]
        self.sel_vk = None if new.select_key == "none" else VK[new.select_key]
        if new.dictionary_source != old.dictionary_source:
            self._apply_source()
        if (new.anki_format, new.anki_deck, new.anki_known_query) != \
                (old.anki_format, old.anki_deck, old.anki_known_query):
            self.anki_known.clear()
        self.adder.format_name, self.adder.deck = new.anki_format, new.anki_deck
        self.adder.audio = new.anki_audio
        self.adder.dictionaries = self._dictionaries()
        self.overlay.popup.set_style(new.card_scale / 100, new.card_theme, new.card_width / 100,
                                     new.card_opacity / 100)
        if new.anki_known_query != old.anki_known_query:
            self.adder.known.query = new.anki_known_query
            self.anki_pool.submit(self._refresh_known, True)
        try:
            if not getattr(self, "dev", False):   # test run from source: the installed Uyomi keeps its entry
                set_autostart(autostart)
        except OSError as e:
            text = (tr("Opening at login not changed: {error}") if IS_MAC
                    else tr("Start with Windows not changed: {error}"))
            self.notify(text.format(error=e), error=True)
        if (new.mouse_layer and not old.mouse_layer) or (new.wheel_adjust and not old.wheel_adjust):
            self._ask_layer_permission()   # Mac: these two options need the Accessibility permission
        if (new.hotkey, new.region_hotkey, new.auto_hotkey) != (old.hotkey, old.region_hotkey, old.auto_hotkey):
            self._unregister_hotkeys()
            failed = self._register_hotkeys()
            if failed:
                self.notify(tr("Shortcut(s) already taken: {keys}. Previous shortcuts restored.").format(
                    keys=", ".join(failed)), error=True)
                self._unregister_hotkeys()
                self.s.hotkey, self.s.region_hotkey, self.s.auto_hotkey = (
                    old.hotkey, old.region_hotkey, old.auto_hotkey)
                self._register_hotkeys()
            if self._hotkeys_paused:   # "Apply" with a shortcut field still in use: paused until it is left
                self._unregister_hotkeys()
        self._save_settings()
        self._refresh_menu()
        log.info("settings saved: %s", vars(self.s))
