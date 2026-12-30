"""Application: icon in the notification area, reading shortcut, overlay and hover lookups.

Flow:
  Alt+S          -> capture of the screen under the mouse, OCR, overlay shown (invisible until a lookup)
  hover (+ key)  -> the character under the mouse is looked up; the matched word is highlighted, its card shown
  Esc, click, or the text changing on screen -> the overlay goes away
While reading, the mouse can stay on the overlay (mouse layer): the program underneath no longer sees it move.

App is made of parts, each in its own file (they share the attributes set in App.__init__):
  app_tray.py      the icon, its menus and what is chosen there
  app_dialogs.py   settings, setup check, welcome, dictionaries installed in the background
  app_reading.py   the area to read, text recognition, reading again, closing the overlay
  app_mouse.py     hover, selection to copy, wheel, mouse on the overlay
  app_card.py      the card: lookup, another match, kanji, pronunciation, Anki
  app_demo.py      the automatic test and the demo images
  app_base.py      shortcut numbers, worker threads and signals, used by all
"""
from __future__ import annotations

import logging
import sys
from collections import OrderedDict
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .anki import AnkiAdder, AnkiResult
from .app_base import HK_ANKI, HK_AUTO, HK_CLOSE, HK_LONGER, HK_READ, HK_REGION, HK_SHORTER, Bridge, Pool
from .app_card import CardPart, Shown
from .app_demo import DemoPart
from .app_dialogs import DialogsPart
from .app_mouse import MousePart
from .app_reading import ReadingPart
from .app_tray import TrayPart, tray_icon
from .app_window import WINDOW_CHECK_MS, WindowPart
from .capture import Capture
from .card import dictionary_names
from .change import ChangeDetector
from .config import CAPTURE_MODES, CONFIG_DIR, LOG_DIR, Settings, migrate_config, migrate_renamed
from .i18n import install_qt_translation, set_language, tr
from .jlpt import default_index
from .model import Page
from .native import (VK, HotkeyThread, MouseLayer, ScrollWatcher, Toaster, refresh_autostart, refresh_bridge,
                     single_instance)
from .overlay import Overlay
from .platform_ui import IS_MAC, key_label
from .selection import Selection
from .source import builtin, make_source, term_dictionary_names

log = logging.getLogger("uyomi")
# two file names in French (curseurs_masques, raccourci_menu.json): kept from the first versions, which made them
CURSOR_MARKER = CONFIG_DIR / "curseurs_masques"   # present while the mouse layer hides the cursors


def setup_logging() -> None:
    from logging.handlers import RotatingFileHandler
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    # 1 MB, then app.log.1: the log no longer grows forever (it keeps weeks of use)
    handlers: list[logging.Handler] = [RotatingFileHandler(LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=1,
                                                           encoding="utf-8")]
    if sys.stderr:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


class App(TrayPart, DialogsPart, ReadingPart, WindowPart, MousePart, CardPart, DemoPart):
    layer: Optional[MouseLayer] = None    # mouse on the overlay (None: turned off)
    scroll_watch = None                   # scrolling closes the overlay (Mac only, see __init__)

    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self.qapp = QApplication.instance() or QApplication(sys.argv)
        self.qapp.setQuitOnLastWindowClosed(False)
        install_qt_translation(self.qapp)    # Qt's standard buttons (OK, Cancel, Close…) in the same language
        self.qapp.focusChanged.connect(self._on_focus_changed)   # shortcut field of the settings (see there)
        self.icon = tray_icon()
        self.qapp.setWindowIcon(self.icon)   # the う icon on windows too (settings, warnings…)
        self.toaster = Toaster()             # notifications under Uyomi's name (otherwise: "Python" balloons)
        # Mac: scrolling the page (trackpad, wheel) closes the overlay; Windows: None (the mouse layer holds
        # the wheel)
        self.scroll_watch = ScrollWatcher(self._on_scrolled) if ScrollWatcher is not None else None
        self.bridge = Bridge()
        self.bridge.hotkey.connect(self._on_hotkey)
        self.bridge.ocr_done.connect(self._on_ocr_done)
        self.bridge.ocr_failed.connect(self._on_ocr_failed)
        self.bridge.warning.connect(lambda text: self.notify(text, error=True))
        self.bridge.notice.connect(self.notify)
        self.bridge.installed.connect(self._on_installed)
        self.bridge.install_step.connect(self._save_pending)
        self.bridge.settings_lists.connect(self._on_settings_lists)
        self.bridge.recognition_row.connect(self._on_recognition_row)
        self.bridge.audio_ready.connect(self._on_audio_ready)
        self.bridge.lookup_done.connect(self._on_lookup_done)
        self.bridge.screen_checked.connect(self._on_screen_checked)
        self.bridge.anki_done.connect(self._on_anki_done)
        self.bridge.anki_opened.connect(self._on_anki_opened)
        self.bridge.kanji_done.connect(self._on_kanji_done)
        self.bridge.text_settled.connect(self._on_text_settled)
        self.bridge.links.connect(self._on_links)
        self.bridge.pointer.connect(self._on_pointer)

        self.ocr_pool = Pool(1, "ocr")
        self.lookup_pool = Pool(1, "yomitan")
        # Anki (AnkiConnect) in its own thread: with Anki closed, each call waits ~2 s (connection refused
        # on Windows); the lookup of the hovered word must never wait behind it
        self.anki_pool = Pool(1, "anki")
        self.audio_pool = Pool(1, "audio")   # ▶ button: downloading the pronunciation
        self.engine = None
        self._engine_fallback = False   # True while a weaker engine reads because the best one did not start
        # source of words: Yomitan (browser) or built-in dictionary, from the settings (see _apply_source)
        self.yomitan = make_source(settings, timeout=2.0)
        self.adder = AnkiAdder(make_source(settings, timeout=15.0), format_name=settings.anki_format,
                                deck=settings.anki_deck, known_query=settings.anki_known_query)
        self.adder.dictionaries = self._dictionaries()
        self.adder.audio = settings.anki_audio
        self.adder.notice = self.bridge.notice.emit   # Anki asks a question during an addition…
        self.seen_dictionaries: list[str] = []   # dictionaries seen in the results (list in the settings)
        self.overlay = Overlay(settings.exclude_from_capture)
        self.overlay.popup.set_style(settings.card_scale / 100, settings.card_theme, settings.card_width / 100,
                                     settings.card_opacity / 100)
        self.overlay.popup.link_clicked.connect(self._on_card_link)
        QTimer.singleShot(0, self._warm_up_card)   # Japanese fonts loaded at startup
        self.shown: Optional[Shown] = None
        self.anki_known: dict[tuple[str, str], AnkiResult] = {}  # words already checked in Anki
        self.kanji_cache: dict[str, Optional[dict]] = {}          # kanji -> KANJIDIC entry (None: unknown)
        self._anki_registered = False
        self._adjust_registered = False   # Shift+Q / Shift+D: active only while a card is shown

        self.page: Optional[Page] = None
        self.cap: Optional[Capture] = None
        self.cap_rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        self.active = False
        self.busy = False
        self.cur_key = None
        self.cache: OrderedDict[str, list] = OrderedDict()
        self.detector: Optional[ChangeDetector] = None
        self._watch_busy = False
        self._mouse_was_down = True
        self._esc_registered = False
        self._yomitan_down_until = 0.0
        self._yomitan_error: Optional[Exception] = None
        self.lookup_vk = None if settings.lookup_key == "none" else VK[settings.lookup_key]
        self.sel_vk = None if settings.select_key == "none" else VK[settings.select_key]
        self.sel: Optional[Selection] = None   # hover selection in progress (selection key held)
        self._sel_press: Optional[str] = "stale"  # press in progress: "fresh" (usable) or "stale" (ignored)
        self._sel_drawn = None
        self._card_press: Optional[str] = None     # mouse on the overlay: card text selected before the press
        self._card_last_down = (0.0, 0, 0)        # time and position of the last press on the card (double click)

        self.poll = QTimer(interval=30, timeout=self._poll)
        self.watch = QTimer(interval=700, timeout=self._watch_screen)
        # automatic mode, overlay closed by a click (next line of a visual novel): the same area read again later
        self.click_reread = QTimer(singleShot=True, timeout=self._reread_after_click)
        self.window_watch = QTimer(interval=WINDOW_CHECK_MS, timeout=self._check_window)
        self._click_reread_rect: Optional[tuple[int, int, int, int]] = None
        self.bridge.closed_checked.connect(self._on_closed_checked)
        self.links: dict[str, Optional[bool]] = {"yomitan": None, "anki": None}   # None: not checked yet
        self.tray = self._make_tray()
        self.hotkeys = HotkeyThread(self.bridge.hotkey.emit)
        self.hotkeys.start()
        self.layer = None                    # mouse layer: only where the system has one
        if MouseLayer is not None:
            if MouseLayer.recover(CURSOR_MARKER):
                log.info("Windows cursors restored (left hidden by a crash)")
            self.layer = MouseLayer(self.bridge.pointer.emit, CURSOR_MARKER)
            self.layer.start()
            self.beat_timer = QTimer(interval=500, timeout=self.layer.beat)  # heartbeat for the mouse layer
        self.ocr_pool.submit(self._start_engine)   # loads OneOCR in the background at startup
        self.lookup_pool.submit(default_index)     # and the JLPT lists
        self.anki_pool.submit(self._refresh_known, True)  # and the words already in Anki
        # every 10 min: only the new notes (Anki no longer reads the whole collection each time)
        self.known_timer = QTimer(interval=10 * 60 * 1000,
                                  timeout=lambda: self.anki_pool.submit(self._refresh_known, True, True))
        self.known_timer.start()
        self.links_pool = Pool(1, "links")   # Yomitan / Anki open? (≤ 0.15 s each)
        self._links_busy = False
        self.links_timer = QTimer(interval=5000, timeout=self._check_links)
        self.links_timer.start()
        self._check_links()
        QTimer.singleShot(20_000, self._tidy_dictionaries)

    # ------------------------------------------------------------ start / stop
    def start(self) -> int:
        failed = self._register_hotkeys()
        if failed:
            self.notify(tr("Shortcut(s) already taken by another program: {keys}. "
                           "Change them in Settings (the う icon).").format(keys=", ".join(failed)), error=True)
        elif self.s.startup_notice and self.s.setup_shown:   # optional silent start; first start: the welcome
            how = (tr("{key} + hover").format(key=key_label(self.s.lookup_key)) if self.lookup_vk
                   else tr("hover"))
            self.notify(tr("Ready. {read}: read ({mode}). {how}: look up. {close}: close.").format(
                read=key_label(self.s.hotkey), mode=tr(CAPTURE_MODES[self.s.capture_mode]).lower(), how=how,
                close=self._close_label()))
        log.info("started (shortcuts %s / %s, area: %s)", self.s.hotkey, self.s.region_hotkey,
                 self.s.capture_mode)
        trusted = getattr(self.layer, "trusted", None)
        if trusted is not None and (self.s.wheel_adjust or self.s.mouse_layer):   # Mac: for bug reports
            log.info("Accessibility permission: %s", "granted" if trusted() else "missing")
        from .native import screen_readable
        words = builtin(getattr(self, "yomitan", None)) and self._has_word_dictionary()
        if words and self.s.pending_dictionaries:   # Uyomi was closed before the end of an install
            log.info("install of dictionaries resumed: %s", ", ".join(self.s.pending_dictionaries))
            QTimer.singleShot(1500, lambda: self.install_dictionaries(self.s.pending_dictionaries))
        if not self.s.setup_shown:   # first start: the welcome (it also asks for the screen when needed)
            QTimer.singleShot(1500, self._first_run_check)
        elif builtin(getattr(self, "yomitan", None)) and not words:
            # nothing to look words up with: the first start's download failed (no Internet then…), or every
            # dictionary was removed. The basic ones are installed again, with the welcome to show it.
            log.info("no dictionary of words: basic dictionaries installed again")
            QTimer.singleShot(1500, self._install_basics)
        elif not screen_readable():
            # Mac without the "Screen Recording" permission: the capture would contain no text.
            # The setup check says so and offers to grant it (a notification may stay hidden).
            log.warning("screen access denied by macOS: setup check opened")
            QTimer.singleShot(1500, self.open_setup)
        rc = self.qapp.exec()
        self.shutdown()
        return rc

    def _register_hotkeys(self) -> list[str]:
        """Registers the global shortcuts; returns those another program already uses."""
        failed = []
        for hid, spec in ((HK_READ, self.s.hotkey), (HK_REGION, self.s.region_hotkey), (HK_AUTO, self.s.auto_hotkey)):
            if spec and not self.hotkeys.register(hid, spec):
                failed.append(key_label(spec))
        return failed

    def _unregister_hotkeys(self) -> None:
        self.hotkeys.unregister(HK_READ)
        self.hotkeys.unregister(HK_REGION)
        self.hotkeys.unregister(HK_AUTO)

    def shutdown(self) -> None:
        if self._welcome_dlg is not None:   # its choice counts, as when the window is closed: installed next time
            self._welcome_dlg.done(0)
        if self.layer is not None:
            self.layer.stop()
        if self.scroll_watch is not None:
            self.scroll_watch.stop()
        self.hotkeys.stop()
        self.ocr_pool.shutdown(wait=False, cancel_futures=True)
        self.lookup_pool.shutdown(wait=False, cancel_futures=True)
        self.anki_pool.shutdown(wait=False, cancel_futures=True)
        self.audio_pool.shutdown(wait=False, cancel_futures=True)
        self.links_pool.shutdown(wait=False, cancel_futures=True)
        self.tray.hide()

    def notify(self, text: str, error: bool = False) -> None:
        (log.warning if error else log.info)(text)
        toaster = getattr(self, "toaster", None)
        # errors kept in the notification center; ordinary messages removed after 2 min
        if toaster is not None and toaster.show(text, error, expire_s=None if error else 120.0):
            return
        if error:
            self.tray.showMessage("Uyomi", text, QSystemTrayIcon.MessageIcon.Warning, 5000)
        else:   # the う icon (in color) in the notification, rather than Windows' "i"
            self.tray.showMessage("Uyomi", text, getattr(self, "icon", None) or self.tray.icon(), 5000)

    def _on_hotkey(self, hid: int) -> None:
        log.info("shortcut received: %s", {HK_READ: "read", HK_CLOSE: "close", HK_REGION: "area", HK_ANKI: "anki",
                                          HK_SHORTER: "shorter word", HK_LONGER: "longer word", HK_AUTO: "automatic mode"}.get(hid, hid))
        self._cancel_selection()  # Alt+A, Alt+S…: Alt was for the shortcut, not for selecting
        if hid == HK_READ:
            self.read_screen()
        elif hid == HK_CLOSE:
            self.close_overlay()
        elif hid == HK_AUTO:
            self.toggle_auto_mode()
        elif hid == HK_REGION:
            self.pick_region()
        elif hid == HK_ANKI:
            self.add_to_anki()
        elif hid == HK_SHORTER:
            self.adjust_match(-1)
        elif hid == HK_LONGER:
            self.adjust_match(+1)

    # ------------------------------------------------------------ source of the words
    def _apply_source(self) -> None:
        """Dictionary source changed (or dictionaries imported): new source, results forgotten."""
        self.yomitan = make_source(self.s, timeout=2.0)
        self.adder.yomitan = make_source(self.s, timeout=15.0)
        self.adder.forget_formats()
        self._source += 1
        self._source_req = self.req          # answers of the earlier source still on their way: ignored
        self.cache.clear()
        self.kanji_cache.clear()
        self.seen_dictionaries.clear()
        self._yomitan_down_until = 0.0
        self.links["yomitan"] = None
        log.info("dictionary source: %s", self.s.dictionary_source)
        self._check_links()

    def _dictionaries(self) -> tuple[str, str]:
        return self.s.main_dictionary, self.s.backup_dictionary

    def _known_dictionaries(self, ask_yomitan: bool = True) -> list[str]:
        """Yomitan dictionaries for the list in the settings: those seen while looking up words, plus those
        returned for a few common words (Yomitan's API does not give the list directly). Built-in
        dictionary: the imported ones."""
        try:
            imported = term_dictionary_names(self.yomitan)
        except Exception:  # noqa: BLE001 — unreadable database: empty list
            imported = []
        if imported is not None:
            return imported
        names = list(self.seen_dictionaries)
        for word in ("日本", "食べる", "見る", "人", "する") if ask_yomitan else ():
            try:
                found = dictionary_names(self.yomitan.term_entries(word))
            except Exception:  # noqa: BLE001 — Yomitan unreachable: those already seen will do
                break
            names += [n for n in found if n not in names]
        return names


def run(selftest: bool = False, image: Optional[str] = None, dev: bool = False) -> int:
    """`dev`: test run from source (tools/run_from_source.bat): the "start with Windows" entry and the Start
    menu shortcut stay with the installed Uyomi."""
    try:   # before the log opens in LOG_DIR: the folders of the former name (Ukiyomi) take the new one
        renamed = migrate_renamed()
    except OSError:
        renamed = False
    setup_logging()
    if renamed:
        log.info("folders of Ukiyomi moved to %s", CONFIG_DIR)
        try:
            from .native import LEGACY_DATA_DIR, relocate_bridge
            if relocate_bridge is not None and (done := relocate_bridge(LEGACY_DATA_DIR / "yomitan_bridge")):
                log.info("Yomitan bridge registered again from the new folder: %s", ", ".join(done))
        except OSError as e:
            log.warning("Yomitan bridge not registered again: %s", e)
    try:   # before any use of CONFIG_DIR (Start menu shortcut, hidden cursors)
        if migrate_config():
            log.info("settings moved from the old .config folder, now in %s", CONFIG_DIR)
    except OSError as e:
        log.warning("old settings not moved: %s", e)
    if not selftest and not single_instance():
        log.info("already running: this copy stops")
        from PySide6.QtWidgets import QMessageBox
        from .icon import app_icon
        qapp = QApplication.instance() or QApplication(sys.argv)
        qapp.setWindowIcon(app_icon())
        QMessageBox.information(None, "Uyomi",
                                tr("Uyomi is already running: its icon (an orange う) is in the menu bar.") if IS_MAC
                                else tr("Uyomi is already running: its icon (an orange う) is next to the clock."))
        return 0
    if not selftest and not dev:
        try:
            refresh_autostart()  # start with Windows: path updated if the folder was renamed
        except OSError as e:
            log.warning("start with Windows not updated: %s", e)
        try:   # Mac: folder moved or cloned again, otherwise the browser would start the bridge of the old folder
            if refresh_bridge is not None and refresh_bridge():
                log.info("Yomitan bridge: launcher updated for this folder (in use from the browser's next "
                         "start)")
        except OSError as e:
            log.warning("Yomitan bridge not updated: %s", e)
    fresh = False
    try:   # Start menu shortcut: name and icon of the notifications (updated if the folder moved)
        from .icon import ICO_FILE
        from .runtime import app_command, app_dir
        from .native import ensure_identity
        target, arguments = app_command("run")
        fresh = not dev and ensure_identity(app_dir(), target, CONFIG_DIR / "raccourci_menu.json", arguments=arguments,
                                icon=ICO_FILE)
        if fresh:
            log.info("Uyomi shortcut created in the Start menu")
    except OSError as e:
        log.warning("Start menu shortcut not created (notifications in the name of Python): %s", e)
    settings = Settings.load()
    log.info("interface language: %s", set_language(settings.language))
    app = App(settings)
    app.dev = dev
    if fresh:
        app.toaster = Toaster(fresh=True)   # Windows discovers it within a few seconds: balloons meanwhile
    if selftest:
        app.selftest(image)
    return app.start()
