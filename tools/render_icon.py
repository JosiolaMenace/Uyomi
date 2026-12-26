"""Images of Uyomi's icon from the drawing assets/uyomi.svg, rendered by Qt (works on Windows and Mac alike).

    .venv/bin/python tools/render_icon.py          (Windows: .venv\\Scripts\\python.exe tools\\render_icon.py)
    ->  assets/uyomi.ico (one sharp image per size, 16 to 256 px) and assets/uyomi_512.png,
        and assets/ui: the check and the arrows of the settings (uyomi/look.py)

The drawing has no text (the う is two strokes), so no font is needed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from uyomi.icon import ASSETS, ICO_FILE, ICO_SIZES, ico_bytes  # noqa: E402

SVG = ASSETS / "uyomi.svg"
BIG = ASSETS / "uyomi_512.png"


def render(renderer, size: int) -> bytes:
    """PNG of the drawing at size x size pixels, on a transparent background."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(p, QRectF(0, 0, size, size))
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    return bytes(data.data())


def ui_marks(folder: Path) -> None:
    """The marks of the settings, in round strokes like the う, at the three sharpnesses Qt looks for (name@2x.png)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
    folder.mkdir(exist_ok=True)
    check, arrow = ((3.5, 8.5), (6.7, 11.5), (12.5, 4.8)), ((3, 6), (8, 11), (13, 6))
    for name, points, color in (("check", check, "#FFFFFF"), ("arrow-light", arrow, "#B8AA9D"),
                                ("arrow-dark", arrow, "#6C5F57")):
        for ratio in (1, 2, 3):
            image = QImage(16 * ratio, 16 * ratio, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            p = QPainter(image)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(ratio, ratio)
            p.setPen(QPen(QColor(color), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(*xy) for xy in points]))
            p.end()
            image.save(str(folder / (name + (f"@{ratio}x" if ratio > 1 else "") + ".png")))


def main() -> None:
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtSvg import QSvgRenderer
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841  (Qt needs it for painting)
    renderer = QSvgRenderer(str(SVG))
    if not renderer.isValid():
        raise SystemExit(f"{SVG}: not a valid drawing")
    BIG.write_bytes(render(renderer, 512))
    pngs = {s: render(renderer, s) for s in ICO_SIZES}
    ICO_FILE.write_bytes(ico_bytes(pngs))
    ui_marks(ASSETS / "ui")
    print(f"{ICO_FILE} ({len(pngs)} sizes) and {BIG}")


if __name__ == "__main__":
    main()
