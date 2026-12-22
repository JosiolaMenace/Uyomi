"""Uyomi without a user: the automatic test (python -m uyomi run --selftest) and the images of `uyomi demo`."""
from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from .app_card import apply_lookup
from .capture import Capture, capture_screen
from .config import Settings
from .engines import open_engine
from .model import Page
from .overlay import Overlay
from .pipeline import ocr_image
from .source import make_source
from .yomitan import YomitanError

log = logging.getLogger("uyomi")


class DemoPart:
    """Part of App: the automatic test."""
    _selftest = False

    def selftest(self, image: Optional[str] = None) -> None:
        """Reads the screen, looks up the first Japanese word, checks the capture exclusion, then quits.
        With `image`, shows it full screen first (to have Japanese to read).
        The result is written to the log (%LOCALAPPDATA%\\Uyomi\\logs\\app.log)."""
        self._selftest = True
        if image:
            from PySide6.QtWidgets import QLabel
            screen = QGuiApplication.primaryScreen()
            win = QLabel()
            win.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                               | Qt.WindowType.Tool)
            win.setPixmap(QPixmap(image).scaled(screen.geometry().size()))
            win.setGeometry(screen.geometry())
            win.show()
            self._demo_win = win
        self.bridge.ocr_done.connect(self._selftest_ocr)
        self.bridge.lookup_done.connect(self._selftest_lookup)
        QTimer.singleShot(1500, self.read_screen)
        QTimer.singleShot(25000, lambda: (log.error("SELFTEST: timed out"), self.qapp.exit(2)))

    def _selftest_ocr(self, page: Page, cap: Capture, _read: int) -> None:
        log.info("SELFTEST ocr: %d blocks, %d characters, overlay visible=%s, excluded from captures=%s",
                 len(page.blocks), sum(len(b.chars) for b in page.blocks),
                 self.overlay.isVisible(), self.overlay.excluded)
        from .textutil import has_kanji
        for b in page.blocks:
            for i, c in enumerate(b.chars):
                if has_kanji(c.text):
                    hit = page.hit(c.box.cx, c.box.cy)
                    if hit is not None:
                        self.cur_key = (id(hit.block), hit.offset)
                        self._lookup(hit)
                        if self.overlay.has_popup:  # already cached
                            self._selftest_lookup(self.req, (hit, ""), None)
                        return
        log.info("SELFTEST: no kanji on the screen")
        self.qapp.exit(0)

    def _selftest_lookup(self, req: int, payload, res) -> None:
        if req != self.req:
            return
        hit = payload[0]
        span = "".join(c.text for c in self.overlay.span)
        log.info("SELFTEST lookup: hovered “%s” -> highlighted word “%s”, card shown=%s",
                 hit.char.text, span, self.overlay.has_popup)
        QTimer.singleShot(400, self._selftest_capture_check)

    def _selftest_capture_check(self) -> None:
        r = self.overlay.popup_rect()
        if r is None:
            self.qapp.exit(1)
            return
        geo = self.overlay.geometry()
        dpr = self.overlay._dpr
        region = (int(self.overlay._origin[0] + r.x() * dpr), int(self.overlay._origin[1] + r.y() * dpr),
                  int(r.width() * dpr), int(r.height() * dpr))
        with_overlay = capture_screen(region=region).image
        self.close_overlay()

        def after() -> None:
            import numpy as np
            without = capture_screen(region=region).image
            diff = float(np.abs(np.asarray(with_overlay, np.float32) - np.asarray(without, np.float32)).mean())
            log.info("SELFTEST capture: mean difference with / without the overlay over the card = %.2f "
                     "(≈ 0 if screen captures do not see the card); screen %dx%d", diff,
                     geo.width(), geo.height())
            log.info("SELFTEST done")
            if getattr(self, "_demo_win", None):
                self._demo_win.close()
            self.qapp.exit(0)
        QTimer.singleShot(200, after)


def render_demo(image_path: str, points: list[tuple[float, float]], out_prefix: str,
                settings: Optional[Settings] = None, show_boxes: bool = False) -> list[str]:
    """OCR of an image, then rendering of the overlay for each hovered point, saved as PNG.

    Used to check the display without touching the mouse or the keyboard.
    """
    from PIL import Image
    settings = settings or Settings()
    QApplication.instance() or QApplication([])
    img = Image.open(image_path).convert("RGB")
    page = ocr_image(img, open_engine(settings.engine)[0])   # the best engine of this system (Mac: Live Text)
    ov = Overlay(exclude_capture=False)
    ov.cover(QRect(0, 0, img.width, img.height), 1.0, (0, 0))
    ov.set_page(page)
    ov.show_boxes = show_boxes
    yt = make_source(settings)
    base = QImage(image_path).convertToFormat(QImage.Format.Format_ARGB32)
    outputs = []
    for i, (x, y) in enumerate(points):
        hit = page.hit(x, y)
        if hit is None:
            ov.clear_hover()
        else:
            try:
                res = yt.term_entries(hit.text(settings.scan_length))
            except YomitanError as e:
                res = e
            apply_lookup(ov, hit, res)
        frame = base.copy()
        p = QPainter(frame)
        ov.render_all(p)
        p.end()
        out = f"{out_prefix}_{i + 1}.png"
        frame.save(out)
        outputs.append(out)
    return outputs
