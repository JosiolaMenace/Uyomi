"""Uyomi's icon (the hiragana う, its initial, drawn as a wave on an orange tile): notification area, menu bar
and desktop shortcut.

Source drawing: assets/uyomi.svg. Its images (assets/uyomi.ico, one sharp image per size from 16 to 256 px,
and assets/uyomi_512.png) are made by  python tools/render_icon.py  (rendered by Qt, on Windows and Mac alike).
"""
from __future__ import annotations

import struct

from .runtime import resources

ASSETS = resources() / "assets"
ICO_FILE = ASSETS / "uyomi.ico"
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def ico_bytes(pngs: dict[int, bytes]) -> bytes:
    """.ico file made of one PNG image per size (format accepted since Windows Vista)."""
    items = sorted(pngs.items())
    header = struct.pack("<HHH", 0, 1, len(items))
    offset = 6 + 16 * len(items)
    entries, blobs = b"", b""
    for size, data in items:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset + len(blobs))
        blobs += data
    return header + entries + blobs


def read_ico(data: bytes) -> dict[int, bytes]:
    """PNG images of an .ico written by ico_bytes(), per size."""
    _, kind, count = struct.unpack_from("<HHH", data, 0)
    if kind != 1:
        raise ValueError("not an .ico file")
    out = {}
    for i in range(count):
        w, _, _, _, _, _, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        blob = data[offset:offset + length]
        if blob.startswith(PNG_MAGIC):
            out[w or 256] = blob
    return out


# The two strokes of う in the 100 x 100 drawing of assets/uyomi.svg, centred on the tile: (width, path).
U_STROKES = ((10, ((39, 17.75), (59, 22.75))),
             (11, ((27, 45.75), (43, 35.75), (73, 33.75), (73, 54.75), (73, 71.75), (57, 79.75), (39, 81.75))))


def u_path(scale: float, dx: float = 0.0, dy: float = 0.0):
    """The strokes of う as Qt paths (one per stroke, with its width), the drawing scaled by `scale`."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPainterPath
    out = []
    for width, points in U_STROKES:
        pts = [QPointF(dx + x * scale, dy + y * scale) for x, y in points]
        path = QPainterPath(pts[0])
        if len(pts) == 2:
            path.lineTo(pts[1])
        else:
            for i in range(1, len(pts), 3):
                path.cubicTo(pts[i], pts[i + 1], pts[i + 2])
        out.append((width * scale, path))
    return out


def menu_bar_icon():
    """Mac: the tile as a silhouette with う cut out, for the menu bar. Marked as a mask ("template image"),
    so that macOS draws it in the menu bar's colour (black, or white in dark mode), like the system's icons."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
    icon = QIcon()
    side, top = 18.0, 2.0                      # the tile, in the 22-point square of the menu bar
    scale = side / 92                          # the drawing's tile spans 4..96
    for factor in (1, 2, 3):
        pix = QPixmap(22 * factor, 22 * factor)
        pix.setDevicePixelRatio(factor)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("black"))
        p.drawRoundedRect(QRectF(top, top, side, side), 20 * scale, 20 * scale)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width, path in u_path(scale, top - 4 * scale, top - 4 * scale):
            pen = QPen(QColor("black"), width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)
        p.end()
        icon.addPixmap(pix)
    icon.setIsMask(True)
    return icon


def app_icon():
    """Icon of the notification area and of the windows (empty if assets/uyomi.ico is missing)."""
    from PySide6.QtGui import QIcon, QPixmap
    icon = QIcon()
    try:
        images = read_ico(ICO_FILE.read_bytes())
    except (OSError, ValueError, struct.error):
        return icon
    for blob in images.values():
        pix = QPixmap()
        if pix.loadFromData(blob, "PNG"):
            icon.addPixmap(pix)
    return icon
