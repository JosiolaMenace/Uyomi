"""Automatic mode tied to the window read: Uyomi stops reading by itself while another window is in front, and
starts again when that window comes back."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from .capture import common_part
from .native import front_window, same_window, window_at, window_frame

log = logging.getLogger("uyomi")
Rect = tuple[int, int, int, int]
WINDOW_CHECK_MS = 300    # how often the window in front is looked at
RETURN_MS = 300          # back on the window: at least this long before reading (Alt+Tab fades out)


@dataclass
class LinkedWindow:
    """The window of the last read by hand."""
    id: int
    frame: Rect
    area: Rect               # what is read, moved with the window
    whole: bool              # the area is the window itself: it also follows its size
    other: Optional[int]     # window in front during the read, if it was not this one (a video on a second screen)
    away: bool = False

    def follow(self, frame: Rect) -> None:
        dx, dy = frame[0] - self.frame[0], frame[1] - self.frame[1]
        l, t, w, h = self.area
        self.area = frame if self.whole else (l + dx, t + dy, w, h)
        self.frame = frame


class WindowPart:
    """Part of App: the window the automatic mode is tied to."""
    linked: Optional[LinkedWindow] = None
    window_watch = None          # QTimer of _check_window (created by App)
    _back_on_window = False      # the read about to start is the one of a return on the window

    def _link_window(self, x: int, y: int, rect: Rect) -> None:
        """Read by hand: from now on, the automatic mode belongs to the window read."""
        self._forget_window()
        mode = self.s.capture_mode
        if mode == "region" and self.s.region:
            x, y = rect[0] + rect[2] // 2, rect[1] + rect[3] // 2
        front = front_window()
        found = front if mode == "screen" else window_at(x, y)
        frame = window_frame(found) if found else None
        if frame is None:            # desktop…: nothing to be tied to
            return
        other = None if front is None or same_window(front, found) else front
        self.linked = LinkedWindow(found, frame, tuple(rect), mode == "window", other)
        self._watch_window()

    def _watch_window(self) -> None:
        if self.window_watch is None:
            return
        if self.linked is not None and self.s.auto_mode and self.s.auto_window:
            self.window_watch.start()
        else:
            self.window_watch.stop()

    def _forget_window(self) -> None:
        self.linked, self._back_on_window = None, False
        if self.window_watch is not None:
            self.window_watch.stop()

    def _close_but_stay_linked(self) -> None:
        """Closes the overlay without ending the automatic mode of this window (close_overlay ends it: Esc…)."""
        linked = self.linked
        self.close_overlay()
        if self.s.auto_mode and self.s.auto_window:
            self.linked = linked
            self._watch_window()

    def _check_window(self) -> bool:
        """May the automatic mode read now? Closes the overlay when the window is left, and gets ready to read again
        when it comes back, or once it has been moved."""
        link = self.linked
        if link is None or not (self.s.auto_mode and self.s.auto_window):
            return True
        frame = window_frame(link.id)
        if frame is None:
            log.info("automatic mode: the window read was closed")
            self.close_overlay()
            return False
        front = front_window()
        if front is None:            # the taskbar, a window of Uyomi: neither left nor back
            return not link.away
        if same_window(front, link.id):
            link.other = None
            if not link.away and frame == link.frame:
                return True
            log.info("automatic mode: %s", "back on the window" if link.away else "the window moved")
            link.away = False
            link.follow(frame)
            self._close_but_stay_linked()
            self._back_on_window = True
            self._click_reread_rect, self._click_before = link.area, None
            self.click_reread.start(max(self.s.auto_delay_ms, RETURN_MS))
            return False
        if link.other is not None and same_window(front, link.other):
            return True
        if not link.away:
            log.info("automatic mode: another window is in front, paused")
            link.away, link.other = True, None
            self._close_but_stay_linked()
        return False

    def _area_on_screen(self, rect: Rect, monitor: dict) -> Optional[Rect]:
        """The part of a moved area still on its screen, if any."""
        return common_part(rect, (monitor["left"], monitor["top"], monitor["width"], monitor["height"]), (20, 20))
