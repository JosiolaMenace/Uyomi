"""Demo without protected content: a game scene drawn here, with a public-domain text
(Natsume Sōseki, "Botchan", 1906, Aozora Bunko) written in BIZ UDGothic (free font, SIL OFL), read by
Uyomi's real pipeline (OCR, built-in dictionary, default settings). Produces docs/demo.gif and
docs/screenshot.png for the README.

    python tools/make_demo.py            (OCR engine and dictionaries imported into the built-in dictionary)
    UYOMI_DEMO_FONTS=folder python tools/make_demo.py      (BIZ UDGothic in that folder, when not installed)

scene() is also used by the tests: an image of Japanese text that can be published, instead of private captures.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FONT_FILES = ("BIZ-UDGothicR.ttc", "BIZ-UDGothicB.ttc")   # Morisawa BIZ UD Gothic, SIL Open Font License 1.1
GOOGLE_FONT_FILES = ("BIZUDGothic-Regular.ttf", "BIZUDGothic-Bold.ttf")
SPEAKER = "坊っちゃん"
LINES = ("親譲りの無鉄砲で小供の時から損ばかりしている。",
         "小学校に居る時分学校の二階から飛び降りて",
         "一週間ほど腰を抜かした事がある。")
HOVERED = ("無鉄砲", "損", "飛び降りて", "腰を抜かした")   # words hovered in the demo
SIZE = (1280, 720)


FONT_DIRS = (Path("C:/Windows/Fonts"), Path.home() / "Library" / "Fonts", Path("/Library/Fonts"))
if os.environ.get("UYOMI_DEMO_FONTS"):   # a folder with the BIZ UDGothic files (Google Fonts), without installing them
    FONT_DIRS = (Path(os.environ["UYOMI_DEMO_FONTS"]), *FONT_DIRS)
# macOS without BIZ UDGothic (free on Google Fonts): Hiragino, for the tests; the published demo keeps BIZ UDGothic
MAC_FALLBACK = (Path("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"), Path("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc"))


def font_path(bold: bool = False) -> Path:
    name = FONT_FILES[1 if bold else 0]
    google = GOOGLE_FONT_FILES[1 if bold else 0]   # the same font, as Google Fonts names it
    for folder in FONT_DIRS:
        for file in (name, google):
            if (folder / file).exists():
                return folder / file
    if sys.platform == "darwin" and MAC_FALLBACK[bold].exists():
        return MAC_FALLBACK[bold]
    raise FileNotFoundError(f"font {name} missing (BIZ UDGothic, which comes with Windows 10 / 11)")


# Uyomi's colors (assets/uyomi.svg): the orange of the tile and the cream of the う
ORANGE, CREAM = (224, 83, 58), (255, 244, 230)


def scene(size: tuple[int, int] = SIZE) -> Image.Image:
    """Game scene in Uyomi's colors: dusk sky from deep plum to orange, a cream sun on the hills, dialogue box
    with the character's name on an orange tag and three lines in cream."""
    w, h = size
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    stops = ((0.0, (34, 22, 48)), (0.24, (104, 42, 68)), (0.46, ORANGE), (1.0, (246, 170, 112)))
    for y in range(h):                                       # sky: plum to Uyomi's orange, warmer near the hills
        t = y / h
        (t0, c0), (t1, c1) = next((a, b) for a, b in zip(stops, stops[1:]) if t <= b[0])
        k = (t - t0) / (t1 - t0)
        draw.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(c0, c1)))
    sun = (w * 0.7, h * 0.4, 130)                            # low cream sun in two flat rings, like the icon's
    for ring, mix in ((52, 0.22), (26, 0.45)):              # flat style (a soft glow bands in the GIF's palette)
        r = sun[2] / 2 + ring
        draw.ellipse((sun[0] - r, sun[1] - r, sun[0] + r, sun[1] + r),
                     fill=tuple(int(c * mix + o * (1 - mix)) for c, o in zip(CREAM, ORANGE)))
    draw.ellipse((sun[0] - sun[2] / 2, sun[1] - sun[2] / 2, sun[0] + sun[2] / 2, sun[1] + sun[2] / 2), fill=CREAM)
    for i, (top, color) in enumerate(((0.5, (92, 38, 58)), (0.58, (58, 26, 44)))):
        points = [(x, h * top + 40 * ((x / w * (3 + i)) % 1 - 0.5) ** 2 * 4) for x in range(0, w + 40, 40)]
        draw.polygon([(0, h)] + points + [(w, h)], fill=color)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    box = Image.new("RGBA", size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bx0, by0, bx1, by1 = 60, int(h * 0.64), w - 60, h - 40
    bd.rounded_rectangle((bx0, by0, bx1, by1), 18, fill=(28, 16, 24, 222), outline=(*CREAM, 150), width=2)
    bd.rounded_rectangle((bx0 + 24, by0 - 30, bx0 + 230, by0 + 14), 12, fill=(*ORANGE, 245))
    img = Image.alpha_composite(img.convert("RGBA"), box).convert("RGB")
    draw = ImageDraw.Draw(img)
    draw.text((bx0 + 44, by0 - 26), SPEAKER, font=ImageFont.truetype(str(font_path(True)), 30), fill=CREAM)
    text_font = ImageFont.truetype(str(font_path()), 38)
    for i, line in enumerate(LINES):
        draw.text((bx0 + 44, by0 + 34 + i * 58), line, font=text_font, fill=CREAM)
    return img


def _arrow(painter, x: float, y: float) -> None:
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPen, QPolygonF
    from uyomi.overlay import ARROW
    painter.setPen(QPen(QColor(0, 0, 0), 1.2))
    painter.setBrush(QColor(255, 255, 255))
    painter.drawPolygon(QPolygonF([QPointF(x + dx * 1.3, y + dy * 1.3) for dx, dy in ARROW]))


def _glide(a: tuple[float, float], b: tuple[float, float], steps: int) -> list[tuple[float, float]]:
    """Mouse positions from a to b, speeding up then slowing down (like a hand), b excluded."""
    out = []
    for i in range(steps):
        t = i / steps
        t = t * t * (3 - 2 * t)                       # smooth start and arrival
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


GLIDE_STEPS, GLIDE_MS = 12, 40     # path from one word to the next: about half a second
CARD_MS = 2200                     # card shown


def frames(image: Image.Image) -> list[tuple[Image.Image, int]]:
    """(image, duration in ms): the scene, the reading banner, then the mouse sliding from word to word; each
    word shows its card when the mouse stops on it (simple hover, Uyomi's default settings)."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from uyomi.app import apply_lookup
    from uyomi.config import Settings
    from uyomi.engines import open_engine
    from uyomi.i18n import set_language, tr
    from uyomi.overlay import Overlay
    from uyomi.pipeline import ocr_image
    from uyomi.platform_ui import key_label
    from uyomi.source import make_source
    QApplication.instance() or QApplication([])
    s = Settings(language="en")        # default settings, in English (the README's language): simple hover,
    set_language(s.language)           # built-in dictionary
    engine, _ = open_engine()
    page = ocr_image(image, engine)
    ov = Overlay(exclude_capture=False)
    ov.cover(QRect(0, 0, image.width, image.height), 1.0, (0, 0))
    ov.set_page(page)
    words = make_source(s)             # imported dictionaries (offline), as on first use
    base = QImage(image.tobytes("raw", "RGB"), image.width, image.height, 3 * image.width,
                  QImage.Format.Format_RGB888).convertToFormat(QImage.Format.Format_ARGB32)

    def shot(pointer=None) -> Image.Image:
        frame = base.copy()
        p = QPainter(frame)
        ov.render_all(p)
        if pointer:
            _arrow(p, *pointer)
        p.end()
        frame = frame.convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombuffer("RGB", (frame.width(), frame.height()), bytes(frame.constBits()), "raw", "RGB",
                                frame.bytesPerLine(), 1).copy()

    pointer = (image.width * 0.72, image.height * 0.42)      # above the dialogue box
    out = [(shot(pointer), 1000)]
    n = sum(len(b.chars) for b in page.blocks)
    ov.show_banner(tr("{n} characters read · {how} to look up · {copy}{anki}: Anki · {close} to close").format(
        n=n, how=tr("Hover"), copy=tr("{key} + drag: copy · ").format(key=key_label(s.select_key)),
        anki=key_label(s.anki_hotkey), close=key_label(s.close_key)))
    out.append((shot(pointer), 1800))
    ov.show_banner(None)
    for word in HOVERED:
        block = next(b for b in page.blocks if word in b.text)
        char = block.chars[block.text.index(word)].box
        target = (char.cx + 6, char.cy + 4)
        ov.set_hover(None, [], None, False)                  # the previous card disappears when the mouse leaves
        out += [(shot(at), GLIDE_MS) for at in _glide(pointer, target, GLIDE_STEPS)]
        out.append((shot(target), s.hover_delay_ms))         # stop on the word: the card comes after this delay
        hit = page.hit(char.cx, char.cy)
        apply_lookup(ov, hit, words.term_entries(hit.text(s.scan_length)),
                     dictionaries=(s.main_dictionary, s.backup_dictionary), audio=s.card_audio)
        out.append((shot(target), CARD_MS))
        pointer = target
    return out


def save_gif(path: Path, shots: list[tuple[Image.Image, int]], width: int = 960) -> None:
    images = [im.resize((width, round(im.height * width / im.width)), Image.LANCZOS) for im, _ in shots]
    # one palette for every frame, from a strip of several of them (the cards and the sky's gradient both count)
    picks = images[:: max(1, len(images) // 6)] + [images[-1]]
    strip = Image.new("RGB", (width, sum(im.height for im in picks)))
    for i, im in enumerate(picks):
        strip.paste(im, (0, sum(p.height for p in picks[:i])))
    palette = strip.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    frames_ = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    frames_[0].save(path, save_all=True, append_images=frames_[1:], duration=[d for _, d in shots], loop=0,
                    optimize=True)


def main() -> int:
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    shots = frames(scene())
    save_gif(docs / "demo.gif", shots)
    cards = [im for im, ms in shots if ms == CARD_MS]
    cards[0].save(docs / "screenshot.png", optimize=True)     # the card of the first word
    print(f"docs/demo.gif ({(docs / 'demo.gif').stat().st_size // 1024} KB), docs/screenshot.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
