"""Reading the screen: the area to read, the text recognition, reading again when the text changes, and closing."""
from __future__ import annotations

import logging
import sys
import time
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from .app_base import HK_ANKI, HK_CLOSE
from .capture import Capture, around_rect, capture_screen, choose_capture_rect, common_part
from .change import ChangeDetector, grid, still
from .config import AROUND_SIZES
from .engines import open_engine
from .i18n import tr
from .model import Page
from .native import cursor_pos, window_rect_at
from .pipeline import ocr_image
from .platform_ui import key_label

log = logging.getLogger("uyomi")
# Automatic re-read (text changed on screen): wait until the text is still (text written letter
# by letter, fade…), at most SETTLE_MAX_S; after MAX_EMPTY_REREADS reads without text, the overlay closes
SETTLE_STEP_S, SETTLE_MAX_S, MAX_EMPTY_REREADS = 0.25, 3.0, 3
CLICK_CHANGE_S = 4.0   # after a click, how long the screen may take to change


def mss_monitor_at(x: int, y: int) -> tuple[int, dict]:
    from .capture import open_mss
    with open_mss() as s:
        for i, m in enumerate(s.monitors[1:], 1):
            if m["left"] <= x < m["left"] + m["width"] and m["top"] <= y < m["top"] + m["height"]:
                return i, dict(m)
        return 1, dict(s.monitors[1])


def qt_screen_at_physical(x: int, y: int):
    """Qt screen containing the physical point (x, y)."""
    largest = max((s.devicePixelRatio() for s in QGuiApplication.screens()), default=1.0)
    for s in QGuiApplication.screens():
        g, dpr = s.geometry(), s.devicePixelRatio()
        # Windows keeps native monitor origins in Qt's virtual desktop. Only offsets
        # within a screen are scaled. On a Mac, the capture multiplies every origin by the
        # largest scale (see native/macos/system.py).
        origin_scale = 1 if sys.platform == "win32" else largest
        left, top = round(g.x() * origin_scale), round(g.y() * origin_scale)
        if left <= x < left + round(g.width() * dpr) and top <= y < top + round(g.height() * dpr):
            return s
    return QGuiApplication.primaryScreen()


def warm_up(engine) -> None:
    """First dry run: the first real OCR no longer has to load the model."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (640, 160), "white")
    try:
        font = ImageFont.load_default(size=48)
    except TypeError:
        font = ImageFont.load_default()
    ImageDraw.Draw(img).text((20, 50), "OCR warm-up 0123", fill="black", font=font)
    engine.recognize(img)


class ReadingPart:
    """Part of App: from the shortcut to the overlay shown over the text, and back."""
    _read = 0                 # number of the current read: the result of an older one is ignored
    _auto_read = False        # read in progress started by the automatic re-read (not by Alt+S)
    _empty_reads = 0          # reads in a row without any text found
    _click_before = None      # automatic mode, overlay closed by a click: what the screen showed (ChangeDetector)
    _scroll_closing = False   # overlay closed by a scroll: the cursor stays where it is

    # ------------------------------------------------------------ text recognition engine
    def _start_engine(self) -> None:
        """At startup: OCR engine loaded in advance; if it is missing (no Snipping Tool…), say so at once
        rather than at the first Alt+S."""
        try:
            self._ensure_engine()
        except Exception as e:  # noqa: BLE001
            log.exception("OCR engine")
            self.bridge.warning.emit(tr("Text recognition is not available: {error}").format(error=e))

    def _ensure_engine(self):
        if self.engine is None:
            t = time.perf_counter()
            engine, fallback = open_engine(self.s.engine)
            self._engine_fallback = bool(fallback)
            if fallback:   # Windows: no Snipping Tool; Mac: no Live Text (a weaker engine)
                log.warning("best OCR engine unavailable (%s): %s instead", fallback, engine.name)
                from .native import ocr_fallback_note
                note = ocr_fallback_note()     # empty on Windows 10, which has no better engine
                if note:
                    self.bridge.warning.emit(note)
            try:
                warm_up(engine)
                mss_monitor_at(0, 0)   # and the screen capture (first call: ~35 ms of loading)
            except Exception:  # noqa: BLE001 — the warm-up is optional
                log.exception("OCR warm-up")
            self.engine = engine
            log.info("OCR engine ready: %s (%.0f ms, warm-up included)", engine.name,
                     (time.perf_counter() - t) * 1000)
        return self.engine

    # ------------------------------------------------------------ area to read
    _lost_region: Optional[tuple[int, int, int, int]] = None   # fixed area on a screen unplugged: already told
    _picker = None                        # fixed area being drawn (RegionPicker)

    def pick_region(self) -> None:
        if self._picker is not None:
            return
        from .picker import RegionPicker
        self.close_overlay()
        x, y = cursor_pos()
        _, mon = mss_monitor_at(x, y)
        screen = qt_screen_at_physical(mon["left"] + 1, mon["top"] + 1)
        current = tuple(self.s.region) if self.s.region else None
        self._picker = RegionPicker(screen.geometry(), screen.devicePixelRatio(), (mon["left"], mon["top"]), current)
        self._picker.picked.connect(self._on_region_picked)
        self._picker.show()

    def _stop_picking(self) -> None:
        """The area being drawn is given up: its dark veil would cover the window about to open."""
        if self._picker is not None:
            self._picker.close()

    def _on_region_picked(self, rect) -> None:
        self._picker = None
        if rect is None:
            return
        self.s.region = list(rect)
        self.s.capture_mode = "region"
        self._keep_choice()
        log.info("fixed area: %s", rect)
        self.notify(tr("Fixed area saved ({w} × {h}). {key} will now read this area; change the mode from the "
                       "icon (Area to read).").format(w=rect[2], h=rect[3], key=key_label(self.s.hotkey)))
        QTimer.singleShot(200, self.read_screen)

    def _area_to_read(self, x: int, y: int) -> tuple[int, int, int, int]:
        """The area to read chosen in the settings, for the mouse at x, y."""
        _, mon = mss_monitor_at(x, y)
        monitor = (mon["left"], mon["top"], mon["width"], mon["height"])
        mode = self.s.capture_mode
        window = window_rect_at(x, y) if mode == "window" else None
        around = around_rect((x, y), AROUND_SIZES[self.s.around_size][1], monitor) if mode == "around" else None
        region = self._fixed_area() if mode == "region" and self.s.region else None
        return choose_capture_rect(mode, monitor, window, region, around)

    def _fixed_area(self) -> Optional[tuple[int, int, int, int]]:
        """The fixed area, or its part still on its screen (the resolution may have changed). None, with a
        message, if that screen is no longer connected: the screen under the mouse is read instead."""
        region = tuple(self.s.region)
        _, mon = mss_monitor_at(region[0] + region[2] // 2, region[1] + region[3] // 2)
        inside = common_part(region, (mon["left"], mon["top"], mon["width"], mon["height"]), (20, 20))
        if inside is None and region != self._lost_region:
            self._lost_region = region   # said once, not at every read
            self.notify(tr("The fixed area is on a screen that is no longer connected: Uyomi reads the screen under "
                           "the mouse. {key}: choose another area.").format(key=key_label(self.s.region_hotkey)))
        return inside

    # ------------------------------------------------------------ reading
    def read_screen(self, rect: Optional[tuple[int, int, int, int]] = None, auto: bool = False) -> None:
        """Reads the screen (Alt+S); `rect` and `auto`: automatic re-read of the same area, without a message."""
        if self.busy or self._picker is not None:   # area being drawn: the screen is under its dark veil
            return
        self.click_reread.stop()   # read by hand meanwhile: no second read
        self.busy = True
        self._read += 1
        read = self._read
        self._auto_read = auto
        if not auto:
            self._empty_reads = 0
        x, y = self._pointer_pos()
        try:
            rect = rect or self._area_to_read(x, y)
            _, mon = mss_monitor_at(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)  # screen of the area read
        except Exception as e:  # noqa: BLE001 — no screen at this moment (locked, being unplugged…)
            log.exception("area to read")
            self._on_ocr_failed(str(e), read)   # said, and the next Alt+S reads again
            return
        if not auto:
            self._link_window(x, y, rect)
        self.cap_rect = rect
        screen = qt_screen_at_physical(mon["left"] + 1, mon["top"] + 1)
        self.overlay.cover(screen.geometry(), screen.devicePixelRatio(), (mon["left"], mon["top"]))
        if not auto:
            self.overlay.show_banner(tr("Reading the screen…"))
        self.overlay.show()
        if self._scroll_closes():
            self.scroll_watch.start()   # scrolling during or after the read closes the overlay
        self._watch_wheel(True)
        # from Alt+S, the mouse goes onto the overlay: moving during the read changes nothing on the screen read
        self._engage_layer((x, y), (mon["left"], mon["top"], mon["width"], mon["height"]))
        if not self._esc_registered:  # Esc also cancels a read in progress
            self._esc_registered = self.hotkeys.register(HK_CLOSE, self.s.close_key)
        if not self.overlay.excluded:  # the overlay would show in the capture: remove it first
            self.overlay.hide()
            QTimer.singleShot(80, lambda: self.ocr_pool.submit(self._ocr_task, rect, read))
        else:
            self.ocr_pool.submit(self._ocr_task, rect, read)

    def _ocr_task(self, rect, read: int) -> None:
        if read != self._read:   # closed (Esc) before its turn: the next read does not wait for it
            return
        try:
            engine = self._ensure_engine()
            cap = capture_screen(region=rect)
            page = ocr_image(cap.image, engine, (cap.left, cap.top))
            log.info("OCR (%s, %dx%d): %d blocks, %d furigana, %.0f ms", self.s.capture_mode, rect[2], rect[3],
                     len(page.blocks), len(page.furigana), page.ocr_ms)
            self.bridge.ocr_done.emit(page, cap, read)
        except Exception as e:  # noqa: BLE001
            log.exception("OCR failed")
            self.bridge.ocr_failed.emit(str(e), read)

    def _on_ocr_failed(self, msg: str, read: Optional[int] = None) -> None:
        if read not in (None, self._read):   # closed (Esc) meanwhile
            return
        # the overlay goes away, even over an earlier text: an automatic re-read would fail again and again
        self.close_overlay()
        self.notify(tr("Could not read the screen: {error}").format(error=msg), error=True)

    def _on_ocr_done(self, page: Page, cap: Capture, read: Optional[int] = None) -> None:
        if read not in (None, self._read):   # Esc during the read: nothing to show
            return
        self.busy = False
        self.page, self.cap, self.active = page, cap, True
        self.cur_key = None
        self.req += 1
        self.overlay.set_page(page)
        n = sum(len(b.chars) for b in page.blocks)
        auto, self._auto_read = self._auto_read, False
        self._empty_reads = 0 if n else self._empty_reads + 1
        if auto and not n and self._empty_reads >= MAX_EMPTY_REREADS:
            log.info("automatic re-read: no text left, overlay removed")
            self._close_but_stay_linked()
            return
        if auto:
            self.overlay.show_banner(None)   # automatic re-read: no message at each line of dialogue
        elif n:
            how = (tr("{key} + hover").format(key=key_label(self.s.lookup_key)) if self.lookup_vk
                   else tr("Hover"))
            copy = (tr("{key} + drag: copy · ").format(key=key_label(self.s.select_key)) if self.sel_vk else "")
            self.overlay.show_banner(tr("{n} characters read · {how} to look up · {copy}{anki}: Anki · "
                                        "{close} to close").format(
                n=n, how=how, copy=copy, anki=key_label(self.s.anki_hotkey), close=self._close_label()),
                2500)
        else:
            self.overlay.show_banner(tr("No text found"), 1500)
        self.overlay.show()
        if self._layer_on():
            self._draw_pointer(*self.layer.pos)
        if not self._esc_registered:
            self._esc_registered = self.hotkeys.register(HK_CLOSE, self.s.close_key)
        if not self._anki_registered:
            self._anki_registered = self.hotkeys.register(HK_ANKI, self.s.anki_hotkey)
            if not self._anki_registered:
                log.warning("Anki shortcut %s unavailable", self.s.anki_hotkey)
        self._hold_quit_key(True)
        self._mouse_was_down = True
        self.sel, self._sel_press = None, "stale"  # Alt still held after Alt+S: not a selection
        self.poll.start()
        self._start_watch()

    def _start_watch(self) -> None:
        """Watches the area just read, if something is to be done when it changes."""
        self.watch.stop()
        self.detector = None
        page, cap, reread = self.page, self.cap, self._text_change() == "reread"
        if self._text_change() != "nothing" and self.overlay.excluded and (page.blocks or reread):
            if page.blocks:   # watch the text read
                regions = []
                for b in page.blocks:
                    l, t, r, bt = b.box().bounds()
                    regions.append((l - cap.left, t - cap.top, r - cap.left, bt - cap.top))
                self.detector = ChangeDetector(cap.image, regions)
            else:             # automatic re-read without text: the whole area, to see the text arrive
                self.detector = ChangeDetector(cap.image, grid(cap.image.size), area_fraction=0.05)
            self.watch.setInterval(400 if reread else 700)
            self.watch.start()

    def _close_label(self) -> str:
        """How to close the overlay, for messages: "Esc", or "Esc or scroll" on a Mac."""
        key = key_label(self.s.close_key)
        scroll = self._scroll_closes()
        if scroll and self._layer_on():   # mouse on the overlay: its wheel option decides
            scroll = self.s.layer_wheel_passes
        return tr("{key} or scroll").format(key=key) if scroll else key

    # ------------------------------------------------------------ closing
    def close_overlay(self) -> None:
        self.click_reread.stop()   # settings, setup check, choice of an area…: all close the overlay first
        self._forget_window()
        self.active = False
        self.busy = False          # the read in progress is given up, another one can start at once
        self._read += 1
        self._release_layer()  # the real cursor reappears where it was frozen
        self.poll.stop()
        self.watch.stop()
        self.detector = None
        self.page = None
        self.cur_key = None
        self.req += 1
        self.overlay.set_page(None)
        self.overlay.show_banner(None)
        self.overlay.hide()
        self._scroll_closing = False
        self._watch_wheel(False)
        if self.scroll_watch is not None:
            self.scroll_watch.stop()
        self.shown = None
        self.sel = None
        if self._esc_registered:
            self.hotkeys.unregister(HK_CLOSE)
            self._esc_registered = False
        if self._anki_registered:
            self.hotkeys.unregister(HK_ANKI)
            self._anki_registered = False
        self._set_adjust_keys(False)
        self._hold_quit_key(False)

    def _close_by_click(self) -> None:
        """A click outside the card closed the overlay; in automatic mode, the same area is read again after the
        chosen time (visual novels: the click has shown the next line). When only the changes of the screen count,
        it is read again only if the click changed it."""
        rect, before = getattr(self, "cap_rect", None), getattr(self, "detector", None)
        self._close_but_stay_linked()
        if self.s.auto_mode and rect and rect[2] > 0 and (self.s.auto_on_click or (self.s.auto_on_change and before)):
            self._click_reread_rect = tuple(rect)
            self._click_before = None if self.s.auto_on_click else before
            self.click_reread.start(self.s.auto_delay_ms)

    def _reread_after_click(self) -> None:
        rect, self._click_reread_rect = self._click_reread_rect, None
        before, self._click_before = self._click_before, None
        back, self._back_on_window = self._back_on_window, False
        if rect is None or self.active or self.busy or not self.s.auto_mode:
            return
        if self._in_uyomi() or not self._check_window():
            return
        if back:
            rect = self._area_on_screen(rect, mss_monitor_at(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)[1])
            if rect is None:
                return
            log.info("read again: the window is back in its place")
            # no text at this moment: watched until some appears, if the changes of the screen count
            self._empty_reads = 0 if self.s.auto_on_change else MAX_EMPTY_REREADS - 1
            self.read_screen(rect, auto=True)
            return
        if before is not None:
            self.ocr_pool.submit(self._closed_task, before, rect, self._read)
            return
        log.info("read again %.1f s after the click", self.s.auto_delay_ms / 1000)
        self._empty_reads = MAX_EMPTY_REREADS - 1   # no text (yet): nothing is shown
        self.read_screen(rect, auto=True)

    def _in_uyomi(self) -> bool:
        """Choosing an area, in the settings, the setup check or the icon's menu: nothing is read over them."""
        return bool(self._picker is not None or QApplication.activeWindow() or QApplication.activePopupWidget())

    def _closed_task(self, before: ChangeDetector, rect, read: int) -> None:
        """Waits for the click to change the screen: a game may take a moment. Given up as soon as something else is
        read or closed, or the mode turned off (worker thread, shared with the reads)."""
        deadline = time.monotonic() + CLICK_CHANGE_S
        changed = self._has_changed(before, rect)
        while not changed and time.monotonic() < deadline and read == self._read and self.s.auto_mode:
            time.sleep(SETTLE_STEP_S)
            changed = self._has_changed(before, rect)
        self.bridge.closed_checked.emit(rect, read, changed)

    def _on_closed_checked(self, rect, read: int, changed: bool) -> None:
        """Overlay closed by a click, only the changes of the screen count: did it change? `read`: number of the last
        read then (another one, or a closing with Esc, came meanwhile: nothing to do)."""
        if (changed and read == self._read and not self.active and not self.busy and self.s.auto_mode
                and not self._in_uyomi() and self._check_window()):
            log.info("the click changed the screen: read again")
            self._empty_reads = MAX_EMPTY_REREADS - 1
            self.read_screen(rect, auto=True)

    def _scroll_closes(self) -> bool:
        """Mac, "Scrolling the page closes the overlay" setting. With the mouse on the overlay, its option
        "The wheel outside the word goes to the game" decides, as on Windows: scrolling outside the word then goes
        to the game under Uyomi's pointer, or does nothing. The scroll watch keeps running: it is used if macOS
        refuses the overlay (no Accessibility) or pauses it."""
        return self.scroll_watch is not None and self.s.scroll_closes

    def _on_scrolled(self) -> None:
        """The page scrolls (trackpad, wheel): the text read is no longer in place, the overlay closes."""
        if self.overlay.isVisible():
            # with "wheel on the word": was the wheel held, and was the pointer on the word (for bug reports)
            log.info("scrolling: overlay removed (wheel on the word: %s, word zone: %s)",
                     "held" if getattr(self.layer, "wheel_only", False) else "not held",
                     getattr(self.layer, "wheel_zone", None))
            self._scroll_closing = True
            QTimer.singleShot(0, self.close_overlay)   # after the current event (the watch stops inside it)

    # ------------------------------------------------------------ text changed on the screen
    def _text_change(self) -> str:
        """What to do then: "reread" in automatic mode, otherwise the setting (TEXT_CHANGES)."""
        return "reread" if self.s.auto_mode and self.s.auto_on_change else self.s.text_change

    @staticmethod
    def _has_changed(det: ChangeDetector, rect) -> bool:
        """Is something else on the screen where `det` was made, in the area `rect` (worker thread)?"""
        l, t, w, h = det.crop_rect   # only the rectangle of the text, not the whole screen read
        try:
            return bool(det.changed(capture_screen(region=(rect[0] + l, rect[1] + t, w, h)).image))
        except Exception:  # noqa: BLE001
            return False

    def _watch_screen(self) -> None:
        if self._watch_busy or self.detector is None or self.busy:
            return
        self._watch_busy = True
        det, rect = self.detector, self.cap_rect
        self.ocr_pool.submit(lambda: self.bridge.screen_checked.emit(det, self._has_changed(det, rect)))

    def _on_screen_checked(self, det, changed: bool) -> None:
        self._watch_busy = False
        if not (changed and self.active and det is self.detector and not self._selftest) or self.busy:
            return   # busy: already being read again (Alt+S), that read must not be given up
        if not self._check_window():           # another window came over it (Alt+Tab): not a new text
            return
        if self._text_change() == "nothing":   # automatic mode turned off meanwhile
            self.watch.stop()
            return
        if self._text_change() != "reread":
            log.info("text changed on the screen: overlay removed")
            self.close_overlay()
            return
        log.info("text changed on the screen: read again once it is still")
        self._drop_page()
        self._watch_busy = True   # no other watch during the wait
        self.ocr_pool.submit(self._settle_task, det, self.cap_rect)

    def _drop_page(self) -> None:
        """The text read is no longer on screen: no more hover, card or selection on it."""
        self.page = None
        self.cur_key = None
        self.req += 1
        self.shown = None
        self.sel = None
        self.overlay.set_page(None)
        self._set_adjust_keys(False)

    def _settle_task(self, det, rect) -> None:
        """Waits for the chosen time, then until the area read stops changing (text written letter by letter…), at
        most SETTLE_MAX_S more."""
        def go_on(until: float) -> bool:
            # closed, or read again by hand (Alt+S) meanwhile: that read is waiting for this thread
            return time.monotonic() < until and det is self.detector and not self.busy and self.s.auto_mode
        chosen = time.monotonic() + self.s.auto_delay_ms / 1000
        while go_on(chosen):
            time.sleep(max(0.0, min(0.1, chosen - time.monotonic())))
        deadline = time.monotonic() + SETTLE_MAX_S
        try:
            prev = capture_screen(region=rect).image
            while go_on(deadline):
                time.sleep(SETTLE_STEP_S)
                cur = capture_screen(region=rect).image
                if still(prev, cur):
                    break
                prev = cur
        except Exception:  # noqa: BLE001 — capture impossible: re-read right away
            log.exception("waiting for the text to be still")
        self.bridge.text_settled.emit(det)

    def _on_text_settled(self, det) -> None:
        self._watch_busy = False
        if self.active and det is self.detector and self._check_window():
            if self._text_change() == "reread":
                self.read_screen(self.cap_rect, auto=True)
            else:   # automatic mode turned off during the wait: the old text is already gone
                self.close_overlay()

    # ------------------------------------------------------------ automatic mode on / off
    def set_auto_mode(self, on: bool) -> None:
        """Icon's menu, or shortcut. On while a text is shown: it applies to it at once."""
        self.s.auto_mode = bool(on)
        if on and not (self.s.auto_on_change or self.s.auto_on_click):
            self.s.auto_on_change = self.s.auto_on_click = True   # nothing would make it read again
        if not on:
            self.click_reread.stop()
            if self.active:
                self._watch_window()    # still known, if the mode is turned on again over this text
            else:
                self._forget_window()
        elif self.active and self.page is not None:
            self._start_watch()
            self._watch_window()
        self._keep_choice()
        log.info("automatic mode: %s", "on" if on else "off")

    def toggle_auto_mode(self) -> None:
        """Shortcut: the change is said, on the overlay or in a notification."""
        self.set_auto_mode(not self.s.auto_mode)
        text = tr("Automatic mode off")
        if self.s.auto_mode:
            text = tr("Automatic mode on") if self.active else tr("Automatic mode on: {key} to start reading").format(
                key=key_label(self.s.hotkey))
        if self.active:
            self.overlay.show_banner(text, 2000)
        else:
            self.notify(text)
