"""The card, the messages and the area picker in awkward places: small screens, edges, long words, large text."""
import re

import pytest
from PySide6.QtCore import QPoint, QRect, QRectF, QSizeF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from uyomi import card as card_module
from uyomi import kanji as kanji_module
from uyomi.card import card_html, styled_card
from uyomi.overlay import POPUP_THEMES, CardPopup, Overlay, place_popup


@pytest.fixture(autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


def entry(term, reading, *glosses, freq=50):
    return {"headwords": [{"term": term, "reading": reading, "sources": [{"originalText": term}]}],
            "definitions": [{"dictionary": "Jitendex.org", "entries": [g]} for g in glosses or ("meaning",)],
            "frequencies": [{"dictionary": "BCCWJ", "frequency": freq, "headwordIndex": 0}]}


# ---------------------------------------------------------------- place of the card
@pytest.mark.parametrize("vertical", [False, True])
@pytest.mark.parametrize("screen, size, room", [((1440, 815), (483, 340), 556), ((1366, 728), (420, 260), 456),
                                                ((1920, 1040), (630, 420), 690)])
def test_the_card_covers_the_word_only_when_it_fits_nowhere_else(screen, size, room, vertical):
    area, (w, h) = QRectF(0, 0, *screen), size
    for x in range(0, screen[0] - 90, 60):
        for y in range(0, screen[1] - 90, 25):
            word = QRectF(x, y, 30, 90) if vertical else QRectF(x, y, 90, 30)
            card = QRectF(place_popup(word, QSizeF(w, h), area, vertical, room), QSizeF(w, h))
            assert area.contains(card), f"card outside the screen for a word at {x}, {y}"
            assert not card.intersects(word), f"card on the word at {x}, {y}"


def test_the_card_stays_on_its_side_while_it_shows_the_same_word():
    """A click on a kanji, or the word added to Anki, changes the height of the card: it must not jump to the other
    side of the word, away from the mouse that has just clicked in it."""
    overlay = Overlay(exclude_capture=False)
    overlay.resize(1000, 800)
    overlay._rect = lambda chars, grow=2.0: QRectF(100, 600, 60, 30)
    overlay.span, overlay.vertical = [object()], False
    popup = overlay.popup
    popup.set_card("<div>x</div>")
    popup.resize(300, 200)
    popup.room = 300                                       # 638 + 300 > 800: above, to have room to unfold
    assert overlay.popup_rect().bottom() == 592
    popup.resize(300, 140)
    popup.room = 0                                         # unfolded: it would fit below, but stays above
    assert overlay.popup_rect().bottom() == 592
    overlay.clear_hover()
    overlay.span = [object()]
    popup.set_card("<div>x</div>")
    popup.resize(300, 140)
    assert overlay.popup_rect().top() == 638               # another word: below, as usual…
    popup.resize(300, 200)
    assert overlay.popup_rect().bottom() == 592            # … until it no longer fits there


# ---------------------------------------------------------------- size of the card
def test_a_card_taller_than_the_screen_is_never_cut():
    """Very large text, many meanings and a small screen: a wider card, then a smaller text."""
    html = card_html([entry("読む", "よむ", *(f"meaning number {i} " * 6 for i in range(10)))], max_senses=10)
    popup = CardPopup(exclude_capture=False)
    popup.set_style(1.5)
    popup.set_card(html)
    free_width, free_height = popup.width(), popup.height()
    popup.max_width, popup.max_height = 1264, 540
    assert free_height > popup.max_height
    popup.set_card(html)
    assert popup.height() <= 540 and free_width < popup.width() <= 1264
    assert popup.view.document().size().height() <= popup.view.height()                       # everything shows
    popup.max_width, popup.max_height = 700, 420                                    # still too tall: smaller text
    popup.set_card(html)
    assert popup.height() <= 420 and popup.width() <= 700
    popup.max_width, popup.max_height = 1264, 2000
    popup.set_card(html)
    assert (popup.width(), popup.height()) == (free_width, free_height)             # room again: the usual card


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
@pytest.mark.parametrize("term, reading", [("ある", "ある"), ("読む", "よむ"), ("東日本大震災復興構想会議" * 4, "ひがしにほん" * 20)])
def test_the_buttons_are_in_the_corner_whatever_the_word(term, reading, scale):
    popup = CardPopup(exclude_capture=False)
    popup.set_style(scale)
    popup.set_card(card_html([entry(term, reading)], anki_button_shown=True, audio_link=True, anki_status="present"))
    (_text, mark), = popup._named("tip:")
    mark = mark.translated(popup.view.geometry().topLeft())
    assert 0 <= mark.top() <= 10 * scale and 0 <= popup.width() - mark.right() <= 10
    for reading_place, _kana, _px in popup.furigana():       # at the same height: never under the buttons (▶, ✓)
        assert reading_place.top() >= 0 and reading_place.right() < mark.left() - mark.width()


@pytest.mark.parametrize("scale", [0.8, 1.0, 1.5, 2.0])
def test_the_last_button_is_as_far_from_the_top_as_from_the_right(scale):
    popup = CardPopup(exclude_capture=False)
    popup.icon_ratio = 1.0
    popup.set_style(scale)
    popup.set_card(card_html([entry("約束", "やくそく")], anki_button_shown=True))
    img = popup.grab().toImage()
    ratio = img.width() / popup.width()
    corner = range(img.width() - round(40 * scale * ratio), img.width() - round(3 * ratio))
    ink = [(x, y) for x in corner for y in range(round(3 * ratio), round(40 * scale * ratio))
           if img.pixelColor(x, y).lightness() > 150]
    above, beside = min(y for _x, y in ink) / ratio, popup.width() - (max(x for x, _y in ink) + 1) / ratio
    assert abs(above - beside) <= 1.5 * max(1, scale), (above, beside)


def test_the_text_size_also_scales_margins_and_columns():
    """At 150 %, the kanji touched their readings and the lines were too close together."""
    kanji = {"読": {"onyomi": ["ドク"], "kunyomi": ["よ.む"], "definitions": ["read"]}}
    html = card_html([entry("読む", "よむ", "to read", "to guess")], kanji=kanji)
    big = styled_card(html, 1.5)
    assert "padding-right:6px" in html and "padding-right:9px" in big and "padding-right:6px" not in big
    assert "margin-top:6px" in html and "margin-top:9px" in big and "margin-top:6px" not in big


# ---------------------------------------------------------------- texts and colors of the card
def contrast(a, b):
    def light(c):
        parts = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (v / 255 for v in c)]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05
    x, y = sorted((light(a), light(b)), reverse=True)
    return x / y


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_text_of_the_card_is_readable_in_both_themes(theme):
    css = styled_card(f"<style>{card_module.CSS}{kanji_module.CSS}</style>", theme=theme)
    back = POPUP_THEMES[theme][0].getRgb()[:3]
    colors = {name: tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
              for name, color in re.findall(r"\.(\w+) \{[^}]*?(?<!-)color: #([0-9A-Fa-f]{6})", css)}
    assert {"hw", "rd", "sense", "kok", "kmean"} <= set(colors)
    from uyomi.overlay import CHIP_BACK, CHIP_JLPT
    behind = {"jl": CHIP_JLPT.getRgb()[:3], "fq": CHIP_BACK[theme].getRgb()[:3]}      # on their own background
    faint = {name: round(contrast(c, behind.get(name, back)), 1) for name, c in colors.items()
             if contrast(c, behind.get(name, back)) < 4}
    assert set(faint) <= {"ksep"}, faint                    # only the bar between the readings may be discreet


def test_no_english_left_on_a_french_card():
    uk = {"type": "structured-content", "content": [
        {"tag": "span", "title": "word usually written using kana alone", "data": {"code": "uk"}, "content": "kana"},
        {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": "xxx"}]}]}
    html = card_html([entry("今年", "ことし", uk, "yyy", "zzz"), entry("来年", "らいねん", "www")], max_senses=1,
                     anki_status="present", anki_message="Basic", anki_button_shown=True,
                     kanji={"今": {"onyomi": ["コン"], "kunyomi": ["いま"], "definitions": ["vvv"]},
                            "年": {"onyomi": ["ネン"], "kunyomi": ["とし"], "definitions": ["uuu"]}})
    text = re.sub(r"(?s)<style>.*?</style>|<(?!img)[^>]+>", " ", html)   # with the text shown on ✓
    for english in ("usually kana", "more", "in Anki", "reading of the whole word"):
        assert english not in text.replace("dans Anki", "")
    for french in ("surtout en kana", "+ 2 sens", "dans Anki · Basic", "lecture du mot entier"):
        assert french in text


def test_every_language_offered_gets_its_label():
    from uyomi.card import dictionary_language
    from uyomi.dictionary_ui import LANGUAGES
    labels = {name: dictionary_language(f"JMdict ({name.capitalize()})") for name in LANGUAGES.values()
              if name != "english"}
    assert all(labels.values()), labels


# ---------------------------------------------------------------- messages and area picker
def ink(img, rect):
    """Pixels drawn in this rectangle."""
    r = rect.intersected(img.rect())
    return sum(img.pixelColor(x, y).alpha() > 0 for x in range(r.left(), r.right() + 1)
               for y in range(r.top(), r.bottom() + 1))


def drawn(widget):
    img = QImage(widget.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    painter = QPainter(img)
    widget.render(painter, QPoint(), renderFlags=widget.RenderFlag.DrawChildren)
    painter.end()
    return img


def test_a_message_wider_than_the_screen_goes_on_several_lines():
    overlay = Overlay(exclude_capture=False)
    overlay.resize(500, 300)
    overlay.show_banner("Texte trop long pour tenir sur une seule ligne d'un petit écran. " * 3)
    img = drawn(overlay)
    assert ink(img, QRect(0, 0, 15, 300)) == 0 and ink(img, QRect(485, 0, 15, 300)) == 0   # nothing cut at the edges
    assert ink(img, QRect(200, 45, 100, 20)) == 2000                                       # more than one line high
    overlay.show_banner("Court")
    img = drawn(overlay)
    assert ink(img, QRect(0, 43, 500, 257)) == 0                                           # one line: as before


def test_the_size_of_the_area_is_always_visible_in_the_picker():
    from uyomi.picker import RegionPicker
    picker = RegionPicker(QRect(0, 0, 800, 600), 2.0, (0, 0))
    screen = QRectF(0, 0, 800, 600)
    for area in (QRect(100, 100, 300, 200), QRect(100, 400, 300, 199), QRect(0, 0, 30, 30), QRect(0, 570, 30, 30),
                 QRect(770, 570, 30, 30), QRect(0, 0, 800, 600)):
        label = picker._size_label(area, QSizeF(110, 30))
        assert screen.contains(label), area
        assert label.top() > area.bottom() or area.height() == 600 or label.bottom() < 600
    inside = picker._size_label(QRect(400, 400, 390, 195), QSizeF(110, 30))
    assert (790 - inside.right(), 595 - inside.bottom()) == (7, 7)              # beside the border, not on it
    picker.deleteLater()


def test_the_text_behind_the_preview_goes_down_to_its_end():
    """With a card at its largest size, the background was bare under the 12th line: its opacity did not show."""
    from uyomi.config import Settings
    from uyomi.settings_ui import SettingsDialog
    dialog = SettingsDialog(Settings(), False)
    backdrop = dialog.preview_backdrop
    dialog.preview.hide()
    dialog.preview_area.setWidgetResizable(False)
    backdrop.resize(560, 900)
    img = drawn(backdrop)
    for top in range(0, 870, 30):
        band = [img.pixelColor(x, y).lightness() for y in range(top, top + 30, 3) for x in range(14, 200, 3)]
        assert max(band) - min(band) > 40, top
    dialog.deleteLater()
