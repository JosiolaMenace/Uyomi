"""The mouse over the text read: hovering a word, selecting text to copy, the wheel, and the mouse kept on the
overlay (mouse layer)."""
from __future__ import annotations

import logging
import time
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from .app_base import HK_LONGER, HK_SHORTER
from .i18n import tr
from .native import VK, cursor_pos, key_down, mask_menu_key, other_keys_down
from .selection import Selection, pos_of, preview

log = logging.getLogger("uyomi")
# Mac, wheel on the word: the mouse must have rested this long on the highlighted word (or its card); moving
# then scrolling right away means leaving (the scroll goes to the page and closes the overlay)
WHEEL_DWELL_S = 0.4
QUIT_KEY = "ctrl+q"   # "ctrl" is ⌘ on a Mac: see _hold_quit_key


class MousePart:
    """Part of App: what the mouse does while the overlay is shown."""

    # ------------------------------------------------------------ hover
    _hover_key = None
    _hover_since = 0.0

    def _poll(self) -> None:
        if not self.active or self.page is None or self._selftest:
            return
        x, y = self._pointer_pos()
        self._sync_wheel_hold(x, y)
        self._sync_click_keep()
        # on the card (or selecting on it): select, copy or click "＋"
        on_card = self._card_press is not None or self.overlay.on_popup(x, y)
        self.overlay.point_at(x, y)
        if self.s.close_on_click and not self._layer_on():  # mouse on the overlay: clicks from the hook
            down = key_down(VK["lbutton"]) or key_down(VK["rbutton"])
            if down and not self._mouse_was_down and not on_card:
                self._close_by_click()
                return
            self._mouse_was_down = down
        if not self._esc_registered and key_down(VK["esc"]):
            self.close_overlay()
            return
        if self._poll_selection(x, y, on_card):
            return
        if on_card:
            return
        if self.lookup_vk is None or key_down(self.lookup_vk):
            hit = self.page.hit(x, y)
            if hit is None:
                self._hover_key = None   # hover delay: it starts from zero when back on the text
                if self.cur_key is not None and not self.overlay.near_hover(x, y, 0.3):
                    self._clear_hover()
                return
            key = (id(hit.block), hit.offset)
            if key != self.cur_key and not self._hover_wait(key):
                self.cur_key = key
                self._lookup(hit)
        elif self.cur_key is not None and not self.overlay.near_hover(x, y):
            self._clear_hover()

    def _hover_wait(self, key) -> bool:
        """Plain hover with a delay (setting): True while the mouse has not rested long enough on this
        character; the card no longer flickers when the mouse crosses the text."""
        delay = self.s.hover_delay_ms if self.lookup_vk is None else 0
        if delay <= 0:
            return False
        now = time.monotonic()
        if key != self._hover_key:
            self._hover_key, self._hover_since = key, now
        return (now - self._hover_since) * 1000 < delay

    def _clear_hover(self) -> None:
        self.cur_key = None
        self.req += 1
        self.shown = None
        self.overlay.clear_hover()
        self._set_adjust_keys(False)

    # ------------------------------------------------------------ selection to copy text
    _held_before: frozenset = frozenset()   # keys already held when the selection key was pressed

    def _poll_selection(self, x: int, y: int, on_card: bool) -> bool:
        """Selection key held: the selection goes from the starting character to the one under the mouse;
        on release, the text is copied. True while it is visible (no card meanwhile)."""
        if self.sel_vk is None or self.page is None:
            return False
        if not key_down(self.sel_vk):
            self._sel_press = None
            self._held_before = other_keys_down()
            sel, self.sel = self.sel, None
            if sel is not None and sel.active:
                self._finish_selection(sel)
                return True
            return False
        if self._sel_press is None:
            self._sel_press = "fresh"
        if self._sel_press != "fresh":
            return False  # press started before the overlay (Alt+S) or selection cancelled: ignored until release
        # Alt+Tab, Alt+A…: it was not a selection. Only a key pressed after Alt counts: macOS can give a key as held
        # for days (its release was missed), and nothing could be copied any more
        held = other_keys_down()
        self._held_before &= held   # released meanwhile: pressed again, it counts
        if held - self._held_before:
            self._cancel_selection()
            return False
        pos = pos_of(self.page, self.page.hit(x, y))
        if self.sel is None:
            if pos is not None and not on_card:
                self.sel = Selection(self.page, pos, pos)
            return False
        if self.sel.move(pos):
            mask_menu_key()  # releasing Alt will not open the menu bar of the program underneath
        if not self.sel.active:
            return False
        if self._sel_drawn != self.sel.bounds or not self.overlay.selecting:
            self._sel_drawn = self.sel.bounds
            self.overlay.show_selection(self.sel.chars(), self.sel.vertical)
        return True

    def _cancel_selection(self) -> None:
        sel, self.sel = self.sel, None
        if self._sel_press is not None:
            self._sel_press = "stale"  # the rest of this press is ignored
        self._sel_drawn = None
        if sel is not None and sel.active and self.active:
            if self.shown is not None:
                self._render(self.shown)  # the previous card comes back (Alt+A uses it)
            else:
                self._clear_hover()

    def _finish_selection(self, sel: Selection) -> None:
        self._sel_drawn = None
        text = sel.text()
        self._clear_hover()
        if not text:
            return
        self._set_clipboard(text)
        log.info("text copied: %d characters", len(text))
        chars = sel.chars()
        self.overlay.flash_copied(chars, sel.vertical)
        self.overlay.show_banner(tr("Copied: {text}").format(text=preview(text)), 1800)
        QTimer.singleShot(700, lambda: self._end_flash(chars))

    def _end_flash(self, chars) -> None:
        if self.active and self.overlay.copied and self.overlay.span is chars:
            self.overlay.clear_hover()

    @staticmethod
    def _set_clipboard(text: str) -> None:
        QGuiApplication.clipboard().setText(text)

    # ------------------------------------------------------------ mouse on the overlay
    _card_press: Optional[str] = None
    _card_last_down = (0.0, 0, 0)

    def _layer_on(self) -> bool:
        return self.layer is not None and self.layer.active

    def _pointer_pos(self) -> tuple[int, int]:
        """Mouse position; that of Uyomi's pointer when the mouse is on the overlay."""
        return self.layer.pos if self._layer_on() else cursor_pos()

    def _engage_layer(self, start: tuple[int, int], bounds: tuple[int, int, int, int]) -> None:
        """Holds the mouse: the real cursor stays frozen (and hidden), Uyomi's pointer takes over."""
        if self.layer is None or not self.s.mouse_layer or self._selftest:
            return
        self._set_wheel_capture(False)   # the overlay already holds the wheel
        # Windows and Mac: a click or the wheel outside the card leaves the overlay; on Mac, this option
        # decides for the wheel on the overlay, not "Scrolling the page closes the overlay" (see _scroll_closes)
        if hasattr(self.layer, "take_left"):
            self.layer.pass_clicks = self.s.close_on_click and self.s.layer_click_passes
            self.layer.pass_wheel = self.s.layer_wheel_passes
            self.layer.set_keep([])
            self.layer.wheel_zone = False
        if self.layer.active:   # re-read: same pointer, on the screen read this time
            self.layer.set_bounds(bounds)
        elif self.layer.engage(start, bounds):
            self.beat_timer.start()
            log.info("mouse on the overlay")
        else:
            log.warning("mouse on the overlay unavailable: the system refused the mouse hook")
            if getattr(self.layer, "denied", False) and not self._layer_denied_told:   # Mac: no Accessibility
                self._layer_denied_told = True
                self.notify(self.layer.permission_text(), error=True)
            return
        self._draw_pointer(*self.layer.pos)

    def _draw_pointer(self, x: int, y: int) -> None:
        """Uyomi's pointer drawn on the overlay, only when needed. Mac: the real cursor is the pointer
        when macOS lets it move (Uyomi is not the frontmost app); before the first move, it is
        still where the mouse is: nothing to draw, so that only one shows."""
        if getattr(self.layer, "pointer_needed", True):
            self.overlay.show_pointer(x, y)
        else:
            self.overlay.hide_pointer()

    def _release_layer(self) -> None:
        self._card_press = None
        if self.layer is None:
            return
        if self.layer.state.engaged:
            # the real cursor reappears where it was before, or where Uyomi's pointer was (setting); closed
            # by a scroll, it stays where it is: the page scrolls under it, it must not jump elsewhere
            stay = self.s.cursor_return == "pointer" or self._scroll_closing
            warp = self.layer.pos if self.layer.active and stay else None
            self.layer.release(warp)
        self.beat_timer.stop()
        self.overlay.hide_pointer()

    def _on_pointer(self) -> None:
        """Uyomi's pointer moved or a button was pressed (signal from the mouse hook's thread)."""
        layer = self.layer
        layer.ack()
        if getattr(layer, "take_left", None) is not None and layer.take_left():
            # click outside the card or wheel outside the word: it went to the program underneath, the overlay goes away
            log.info("mouse left the overlay: click or wheel passed on")
            if getattr(layer, "left_by_click", True):
                self._close_by_click()
            else:   # wheel: no new line to wait for
                self.close_overlay()
            return
        if layer.active:
            x, y = layer.pos
            self._draw_pointer(x, y)
            if self._card_press is not None:   # selection in progress on the card
                self.overlay.popup.send_mouse("move", self.overlay.global_point(x, y))
        elif not layer.wheel_only:
            return
        for kind, button, bx, by in layer.take_events():
            if not (layer.active or layer.wheel_only):
                break
            self._on_layer_button(kind, button, bx, by)

    def _on_layer_button(self, kind: str, button, x: int, y: int) -> None:
        """Click held by the overlay: it goes to the card if it lands on it; elsewhere, it closes the overlay (Windows:
        it is not even held, it goes to the program underneath, see PointerState.pass_clicks). Wheel (`button`:
        notches, +120 upwards): lengthens or shortens the word of the card."""
        if not self.active:
            return   # read in progress
        if kind == "wheel":
            self._on_wheel(int(button))
            return
        popup = self.overlay.popup
        gpos = self.overlay.global_point(x, y)
        if kind == "down":
            if self.overlay.on_popup(x, y):
                if button == "left":
                    t0, x0, y0 = self._card_last_down
                    now = time.monotonic()
                    double = ((now - t0) * 1000 < QApplication.styleHints().mouseDoubleClickInterval()
                              and abs(x - x0) <= 4 and abs(y - y0) <= 4)
                    self._card_last_down = (0.0, 0, 0) if double else (now, x, y)
                    self._card_press = popup.selected_text()
                    popup.send_mouse("double" if double else "press", gpos)
            elif self.s.close_on_click and button in ("left", "right"):
                self._close_by_click()
        elif kind == "up" and button == "left" and self._card_press is not None:
            before, self._card_press = self._card_press, None
            popup.send_mouse("release", gpos)   # a link (＋, ↗, kanji…) reacts here
            text = popup.selected_text().strip() if self.active and self.overlay.has_popup else ""
            if text and text != before:   # text selected on the card: copied, as with Alt on screen
                self._set_clipboard(text)
                log.info("card text copied: %d characters", len(text))
                self.overlay.show_banner(tr("Copied: {text}").format(text=preview(text)), 1800)

    def _sync_click_keep(self) -> None:
        """Windows, mouse on the overlay: the card is the area where clicks stay with Uyomi; elsewhere, a click
        removes the overlay and goes to the program underneath."""
        if not self._layer_on() or not hasattr(self.layer, "set_keep"):
            return
        zone = self.overlay.popup_zone()
        self.layer.set_keep([zone] if zone else [])

    # ------------------------------------------------------------ wheel and keys that change the length of the word
    _wheel = 0   # wheel notches in progress (fine wheels: less than 120 per event)
    _wheel_capturing = False
    _quit_held = False    # see _hold_quit_key
    _zone = (None, 0.0)   # card whose word (or the card) is under the mouse, and since when
    _wheel_denied_told = False   # "wheel on the word" refused by macOS: said once per launch
    _wheel_ready_logged = False

    def _set_adjust_keys(self, on: bool) -> None:
        """Shift+Q / Shift+D are taken from Windows only while a card is shown (the wheel too, without the
        mouse layer). Mac: on a highlighted word, the wheel changes its length instead of closing the overlay."""
        # Windows: wheel held while a card is shown. Mac: see _watch_wheel and _sync_wheel_hold.
        self._set_wheel_capture(on and self.s.wheel_adjust and not self._layer_on() and self.scroll_watch is None)
        if on and not self._adjust_registered:
            for hid, spec in ((HK_SHORTER, self.s.shorter_hotkey), (HK_LONGER, self.s.longer_hotkey)):
                if spec and not self.hotkeys.register(hid, spec):   # empty: shortcut off (wheel only)
                    log.warning("shortcut %s unavailable", spec)
            self._adjust_registered = True
        elif not on and self._adjust_registered:
            for hid, spec in ((HK_SHORTER, self.s.shorter_hotkey), (HK_LONGER, self.s.longer_hotkey)):
                if not (self._quit_held and spec == QUIT_KEY):
                    self.hotkeys.unregister(hid)
            self._adjust_registered = False

    def _hold_quit_key(self, on: bool) -> None:
        """Overlay shown or closed. With ⌘ as the key held to look up (Ctrl on Windows), the word is shortened by ⌘Q
        on an AZERTY keyboard: pressed just after the card is gone, it would quit the game or the browser being read.
        It stays with Uyomi, without effect, as long as the overlay is shown."""
        if on and not self._quit_held:
            for hid, spec in ((HK_SHORTER, self.s.shorter_hotkey), (HK_LONGER, self.s.longer_hotkey)):
                if spec == QUIT_KEY:
                    self._quit_held = self.hotkeys.register(hid, spec)
        elif not on and self._quit_held:
            self._quit_held = False
            self.hotkeys.unregister(HK_SHORTER)   # both: the shortcuts may have changed meanwhile
            self.hotkeys.unregister(HK_LONGER)

    def _set_wheel_capture(self, on: bool) -> None:
        """Without the mouse layer: the wheel is held (for the word's length) only while a card is
        shown; the rest of the time it scrolls the page normally."""
        if self.layer is None or on == self._wheel_capturing:
            return
        self._wheel_capturing = on
        self.layer.capture_wheel(on)
        if on:
            self.beat_timer.start()
        elif not self._layer_on():
            self.beat_timer.stop()

    def _watch_wheel(self, on: bool) -> None:
        """Mac: during the overlay, each scroll is seen (wheel only) and decided at its start: for the word
        (area of _sync_wheel_hold) or for the page."""
        watch = getattr(self.layer, "watch_wheel", None)
        if watch is None:
            return
        if on and self.s.wheel_adjust:
            if watch(True):
                self.beat_timer.start()   # heartbeat: without it, the wheel is released (WATCHDOG_S)
                if not self._wheel_ready_logged:
                    self._wheel_ready_logged = True
                    log.info("wheel on the word: ready")
            elif not self._wheel_denied_told:
                # without the Accessibility permission the wheel cannot be held: scrolling on the word reaches
                # the page, which closes the overlay. Said once, not left for the user to guess.
                self._wheel_denied_told = True
                log.warning("wheel on the word unavailable: %s",
                            getattr(self.layer, "denied_reason", "") or "wheel hook refused")
                if getattr(self.layer, "denied", False):
                    # macOS's own dialog: it adds this very app to the Accessibility list (an entry added by
                    # hand with + can be an older Uyomi of the same name), then opens the settings
                    self._ask_layer_permission()
        else:
            watch(False)
            self._zone = (None, 0.0)

    def _sync_wheel_hold(self, x: int, y: int) -> None:
        """"Wheel on the word" option: tells the overlay where the wheel is for the word; elsewhere it removes the
        overlay and goes to the program underneath. The mouse must be on the highlighted word or on its card; on
        a Mac, resting there for WHEEL_DWELL_S: another word highlighted in passing, or a scroll right after
        moving, means leaving. Mac: each gesture is then decided at its start (native, mouse_layer._scroll_hold)."""
        if self.layer is None or not hasattr(self.layer, "wheel_zone"):
            return
        if self.scroll_watch is None and not self._layer_on():
            return   # Windows without the mouse layer: the wheel is held while a card is shown
        dwell = WHEEL_DWELL_S if self.scroll_watch is not None else 0.0
        on = self.s.wheel_adjust and self.shown is not None and (
            self._pointer_on_word(x, y) or self.overlay.on_popup(x, y))
        now = time.monotonic()
        if not on:
            self._zone = (None, 0.0)
        elif self._zone[0] is not self.shown:      # another word: the wait starts again
            self._zone = (self.shown, now)
        self.layer.wheel_zone = on and now - self._zone[1] >= dwell

    def _pointer_on_word(self, x: int, y: int) -> bool:
        """Is the mouse on the highlighted word of the card shown (not on a word still pending)?"""
        if self.shown is None:
            return False
        chars = self.overlay.span or ([self.overlay.hover] if self.overlay.hover else [])
        return any(c.area.contains(x, y, min(c.area.w, c.area.h) * 0.15) for c in chars)

    def _on_wheel(self, delta: int) -> None:
        """Mouse on the overlay, card shown: wheel up = longer word, down = shorter
        (食 → 食べる → 食べ物), without letting go of the mouse."""
        if self.shown is None or not self.s.wheel_adjust:   # setting off: the wheel does nothing
            self._wheel = 0
            return
        self._wheel += delta
        while abs(self._wheel) >= 120:
            step = 1 if self._wheel > 0 else -1
            self._wheel -= 120 * step
            self.adjust_match(step)
