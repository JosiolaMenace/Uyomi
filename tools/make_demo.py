"""Demo without protected content: a game scene drawn here, with a public-domain text
(Natsume Sōseki, "Botchan", 1906, Aozora Bunko) written in BIZ UDGothic (free font, SIL OFL), read by
Uyomi's real pipeline (OCR, built-in dictionary, default settings). Produces docs/demo.gif,
docs/screenshot.png, docs/cards.png and docs/kanji.png for the README.

    python tools/make_demo.py            (OCR engine and dictionaries imported into the built-in dictionary)
    UYOMI_DEMO_FONTS=folder python tools/make_demo.py      (BIZ UDGothic in that folder, when not installed)

scene() is also used by the tests: an image of Japanese text that can be published, instead of private captures.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
# macOS without BIZ UDGothic (free on Google Fonts): Hiragino, for the tests; for the published demo too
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


def _mix(a: tuple[int, ...], b: tuple[int, ...], t: float) -> tuple[int, ...]:
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def scene(size: tuple[int, int] = SIZE) -> Image.Image:
    """Game scene in Uyomi's colors, like washi paper by day: a cream background whose bottom deepens to peach,
    covered by a wave pattern (seigaiha) in orange that is bold at the bottom and fades away towards the top, a
    pale sun, and a dark dialogue box framed in orange with the character's name on an orange tag."""
    w, h = size

    def depth(y: float) -> float:                            # 1 at the bottom, 0 from 15 % of the height upwards
        return max(0.0, min(1.0, (y - h * 0.15) / (h * 0.85))) ** 1.4

    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    for y in range(h):                                       # paper: cream, deeper peach at the bottom
        draw.line([(0, y), (w, y)], fill=_mix(CREAM, _mix(CREAM, ORANGE, 0.32), depth(y)))
    r = 46
    waves = Image.new("RGBA", size, (0, 0, 0, 0))            # each row of waves drawn over the one above it
    wd = ImageDraw.Draw(waves)
    for row, y in enumerate(range(-r, h + r, r // 2)):
        t = depth(y)
        ground = _mix(CREAM, _mix(CREAM, ORANGE, 0.32), t)
        stroke = (*_mix(ground, ORANGE, 0.12 + 0.5 * t), int(40 + 215 * t))
        for x in range(-r * 2, w + r * 2, r * 2):
            cx = x + (r if row % 2 else 0)
            for k in (r, r * 0.72, r * 0.44):
                wd.ellipse((cx - k, y - k, cx + k, y + k), outline=stroke, width=2 if t < 0.5 else 3,
                           fill=(*ground, 255) if k == r else None)
    img = Image.alpha_composite(img.convert("RGBA"), waves)
    draw = ImageDraw.Draw(img)
    for k, t in ((0, 0.35), (16, 0.55)):                     # a pale orange sun with one paper-thin ring
        draw.ellipse((w - 330 + k, 80 + k, w - 190 - k, 220 - k), fill=_mix(CREAM, ORANGE, t))
    box = Image.new("RGBA", size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bx0, by0, bx1, by1 = 60, int(h * 0.64), w - 60, h - 40
    bd.rounded_rectangle((bx0, by0, bx1, by1), 18, fill=(36, 22, 28, 235), outline=(*ORANGE, 200), width=2)
    bd.rounded_rectangle((bx0 + 24, by0 - 30, bx0 + 230, by0 + 14), 12, fill=(*ORANGE, 255))
    img = Image.alpha_composite(img, box).convert("RGB")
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


def _readings(words, term: str) -> dict[str, dict]:
    """KANJIDIC entries of the word's kanji: the card puts the reading above each of them."""
    from uyomi.kanji import kanji_chars
    return {c: k for c in kanji_chars(term) for k in words.kanji_entries(c)[:1]}


GLIDE_STEPS, GLIDE_MS = 12, 40     # path from one word to the next: about half a second
CARD_MS = 2200                     # card shown


def frames(image: Image.Image) -> list[tuple[Image.Image, int]]:
    """(image, duration in ms): the scene, the reading banner, then the mouse sliding from word to word; each
    word shows its card when the mouse stops on it (simple hover, Uyomi's default settings)."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from uyomi.app_card import apply_lookup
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
        entries = words.term_entries(hit.text(s.scan_length))
        apply_lookup(ov, hit, entries, kanji_measure=_readings(words, entries[0]["headwords"][0]["term"]),
                     dictionaries=(s.main_dictionary, s.backup_dictionary), audio=s.card_audio)
        out.append((shot(target), CARD_MS))
        pointer = target
    return out


# docs/cards.png, by column: word, look of the card
CARD_LOOKS = (((("約束", {}), "dark"), (("甘い", {"compact": True}), "light")),
              ((("食べ物", {"frequency_details": True}), "light"), (("空気", {"compact": True}), "dark")))
CARD_GAP = 28


# docs/kanji.png: the same card before and after a click on a kanji
KANJI_LOOKS = (((("図書館", {}), "dark"),), ((("図書館", {"opened": True}), "light"),))


def cards_image(card_looks=CARD_LOOKS):
    """The card in its forms, on Uyomi's colors: dark, light with the exact frequencies, and compact (QImage)."""
    from PySide6.QtCore import QPoint, QPointF, QRectF
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter
    from uyomi.card import card_html
    from uyomi.config import Settings
    from uyomi.overlay import CardPopup
    from uyomi.source import make_source
    words, ratio = make_source(Settings(language="en")), 2
    columns = []
    for looks in card_looks:
        columns.append([])
        for (word, look), theme in looks:
            card = CardPopup(exclude_capture=False)
            card.icon_ratio = float(ratio)
            card.set_style(theme=theme)
            known = _readings(words, word)
            look = {**look, "kanji": known if look.get("opened") else None}
            look.pop("opened", None)
            card.set_card(card_html(words.term_entries(word), anki_button_shown=True, audio_link=True,
                                    dictionaries=("", "none"), readings=known, **look))
            columns[-1].append(card)
    rows = [max(column[i].height() for column in columns) for i in range(len(columns[0]))]
    widths = [max(card.width() for card in column) for column in columns]
    width = sum(widths) + (len(widths) + 1) * CARD_GAP
    height = sum(rows) + (len(rows) + 1) * CARD_GAP
    img = QImage(width * ratio, height * ratio, QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(ratio)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    back = QLinearGradient(QPointF(0, 0), QPointF(width, height))
    back.setColorAt(0, QColor(*_mix(CREAM, ORANGE, 0.35)))
    back.setColorAt(1, QColor(*ORANGE))
    p.setBrush(back)
    p.setPen(QColor(0, 0, 0, 0))
    p.drawRoundedRect(QRectF(0, 0, width, height), 24, 24)
    x = CARD_GAP
    for column, wide in zip(columns, widths):
        y = CARD_GAP
        for card, tall in zip(column, rows):
            card.render(p, QPoint(x, y + (tall - card.height()) // 2), renderFlags=card.RenderFlag.DrawChildren)
            y += tall + CARD_GAP
        x += wide + CARD_GAP
    p.end()
    return img


def save_gif(path: Path, shots: list[tuple[Image.Image, int]], width: int = 960) -> None:
    images = [im.resize((width, round(im.height * width / im.width)), Image.LANCZOS) for im, _ in shots]
    # one palette for every frame, from a strip of the first frame and every card (the highlight's amber and the
    # card's colors must not lose their place to the background's many pinks)
    picks = [images[0]] + [im for im, (_, ms) in zip(images, shots) if ms == CARD_MS]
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
    cards_image().save(str(docs / "cards.png"))
    cards_image(KANJI_LOOKS).save(str(docs / "kanji.png"))
    print(f"docs/demo.gif ({(docs / 'demo.gif').stat().st_size // 1024} KB), docs/screenshot.png, docs/cards.png, docs/kanji.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
