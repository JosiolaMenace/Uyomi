"""The card with the reading above the word, the compact card, and the settings in the same colors."""
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtWidgets import QApplication

from uyomi.app_card import apply_lookup
from uyomi.card import COMPACT, EXPAND_LINK, card_html, short_gloss
from uyomi.config import Settings
from uyomi.kanji import furigana
from uyomi.overlay import COMPACT_WIDEST, POPUP_WIDTH, CardPopup
from uyomi.yomitan import Sense

KANJI = {"約": {"onyomi": ["ヤク"]}, "束": {"onyomi": ["ソク"]}, "食": {"kunyomi": ["た.べる"]}, "物": {"kunyomi": ["もの"]},
         "人": {"kunyomi": ["ひと"]}}


@pytest.fixture(autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


def entry(term, reading, *glosses):
    return {"headwords": [{"term": term, "reading": reading, "sources": [{"originalText": term}]}],
            "definitions": [{"dictionary": "Jitendex.org", "entries": [g]} for g in glosses or ("meaning",)],
            "frequencies": [{"dictionary": "BCCWJ", "frequency": 50, "headwordIndex": 0}]}


def shown(html, scale=1.0):
    popup = CardPopup(exclude_capture=False)
    popup.set_style(scale)
    popup.set_card(html)
    return popup


# ---------------------------------------------------------------- reading above the word
@pytest.mark.parametrize("term, reading, known, pieces", [
    ("約束", "やくそく", KANJI, [("約", "やく"), ("束", "そく")]),
    ("約束", "やくそく", {}, [("約束", "やくそく")]),                                  # kanji not known: as a whole
    ("食べ物", "たべもの", {}, [("食", "た"), ("べ", ""), ("物", "もの")]),
    ("人々", "ひとびと", KANJI, [("人", "ひと"), ("々", "びと")]),
    ("今年", "ことし", {"今": {"onyomi": ["コン"]}, "年": {"kunyomi": ["とし"]}}, [("今年", "ことし")]),
    ("Tシャツ", "ティーシャツ", {}, [("Tシャツ", "ティーシャツ")]),
    ("ありがとう", "ありがとう", {}, [("ありがとう", "")]),
    ("猫", "ネコ", {}, [("猫", "ネコ")]),
])
def test_each_kanji_gets_its_part_of_the_reading(term, reading, known, pieces):
    assert furigana(term, reading, known) == pieces


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
def test_the_reading_is_drawn_above_its_kanji_and_inside_the_card(scale):
    popup = shown(card_html([entry("約束", "やくそく")], readings=KANJI, kanji_links=True), scale)
    (first, yaku, _), (second, soku, _) = popup.furigana()
    assert (yaku, soku) == ("やく", "そく") and first.right() <= second.left() + 2
    assert first.top() >= 0 and first.bottom() < popup.height() / 2


def test_readings_too_wide_for_their_kanji_never_overlap():
    known = {"志": {"kunyomi": ["こころざし"]}, "承": {"kunyomi": ["うけたまわ.る"]}}
    popup = shown(card_html([entry("志承", "こころざしうけたまわ")], readings=known))
    (rect, kana, _), = popup.furigana()
    assert kana == "こころざしうけたまわ" and rect.left() >= 0                        # written as one, above both
    popup = shown(card_html([entry("東日本大震災復興構想会議" * 3, "ひがしにほんだいしんさい" * 6)]))
    (rect, _kana, px), = popup.furigana()
    assert rect.right() <= popup.width() and px < 13


def test_the_word_is_selected_and_copied_whole():
    popup = shown(card_html([entry("食べ物", "たべもの", "food")], readings=KANJI, kanji_links=True))
    popup.view.selectAll()
    assert "食べ物" in popup.selected_text()


# ---------------------------------------------------------------- word already in Anki
def mark_place(popup):
    from uyomi.card import TIP
    (_name, rect), = popup._named(TIP)
    return rect.translated(QPointF(popup.view.geometry().topLeft())).center()


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
@pytest.mark.parametrize("compact", [False, True])
@pytest.mark.parametrize("term, reading", [("約束", "やくそく"), ("ある", "ある")])
def test_where_the_word_is_in_anki_shows_only_with_the_mouse_on_the_mark(scale, compact, term, reading):
    html = card_html([entry(term, reading, "promise", "vow")], compact=compact, anki_button_shown=True,
                     anki_status="present", anki_message="Lapis <2>", audio_link=True, anki_open_shown=True)
    assert "Lapis" not in re.sub(r"<[^>]+>", "", html)                       # not written on the card
    popup = shown(html, scale)
    mark = mark_place(popup)
    assert popup.tip.isHidden()
    popup.point_at(QPointF(20, 20))
    assert popup.tip.isHidden()
    popup.point_at(mark)
    assert not popup.tip.isHidden() and popup.tip.text() == "dans Anki · Lapis <2>"
    assert popup.rect().contains(popup.tip.geometry())                        # whole, and ✓ stays visible
    assert not popup.tip.geometry().contains(mark.toPoint())
    popup.point_at(None)
    assert popup.tip.isHidden()
    popup.point_at(mark)
    popup.set_card(card_html([entry("食べ物", "たべもの")], anki_button_shown=True))   # another word: nothing left over
    popup.point_at(mark)
    assert popup.tip.isHidden()


def test_the_mark_becomes_two_plus_under_the_mouse_and_a_click_adds_a_duplicate():
    from uyomi.card import AGAIN_LINK
    popup = shown(card_html([entry("約束", "やくそく")], anki_button_shown=True, anki_status="present"))
    clicked, mark = [], mark_place(popup)
    popup.link_clicked.connect(clicked.append)

    def click():
        for kind in ("press", "release"):
            popup.send_mouse(kind, QPointF(popup.mapToGlobal(mark.toPoint())))

    def picture():
        popup.view.viewport().repaint()
        return popup.grab().toImage().copy(popup.width() - 40, 0, 40, 30)
    popup.show()
    popup.point_at(mark)                       # ✓ came under a mouse that did not move (word just added)
    click()                                    # … second click of a double click on ＋: nothing
    assert clicked == [] and not popup.again
    popup.point_at(None)
    usual = picture()
    popup.point_at(mark)
    assert popup.again and picture() != usual
    click()
    assert clicked == [AGAIN_LINK]
    popup.point_at(None)
    assert not popup.again and picture() == usual
    popup.close()


def test_a_word_just_added_says_so_without_a_note_type():
    popup = shown(card_html([entry("約束", "やくそく")], anki_button_shown=True, anki_status="added"))
    popup.point_at(mark_place(popup))
    assert popup.tip.text() == "dans Anki"


def test_the_overlay_tells_the_card_where_the_mouse_is():
    from PySide6.QtCore import QRect

    from uyomi.engines import RawLine, RawWord
    from uyomi.layout import build_page
    from uyomi.model import Box
    from uyomi.overlay import Overlay
    page = build_page([RawLine("約束", Box(200, 200, 60, 30), [RawWord("約束", Box(200, 200, 60, 30))])], 2000, 1600)
    overlay = Overlay(exclude_capture=False)
    overlay.cover(QRect(0, 0, 1000, 800), 2.0, (0, 0))                        # sharp screen: two pixels per point
    overlay.set_page(page)
    overlay.show()
    char = page.blocks[0].chars[0]
    overlay.set_hover(char, [char], card_html([entry("約束", "やくそく")], anki_button_shown=True,
                                              anki_status="present", anki_message="Lapis"), False)
    spot = overlay.popup_rect().topLeft() + mark_place(overlay.popup)
    overlay.point_at(spot.x() * 2, spot.y() * 2)
    assert not overlay.popup.tip.isHidden()
    overlay.point_at(1, 1)
    assert overlay.popup.tip.isHidden()
    overlay.close()


# ---------------------------------------------------------------- word cut by the end of a line
def cut_word(first, second, vertical=False):
    """外国 at the end of a line (`first`: corner), 人 at the start of the next one (`second`), and its card."""
    from PySide6.QtCore import QRect

    from uyomi.model import Box, Char
    from uyomi.overlay import Overlay
    dx, dy = (0, 30) if vertical else (30, 0)
    span = [Char("外", Box(first[0] + 15, first[1] + 15, 30, 30)),
            Char("国", Box(first[0] + 15 + dx, first[1] + 15 + dy, 30, 30)),
            Char("人", Box(second[0] + 15, second[1] + 15, 30, 30))]
    overlay = Overlay(exclude_capture=False)
    overlay.cover(QRect(0, 0, 1400, 900), 1.0, (0, 0))
    overlay._usable = QRectF(0, 0, 1400, 900)          # the screen of the tests is smaller
    overlay.set_hover(span[0], span, card_html([entry("外国人", "がいこくじん", "foreigner")]), vertical)
    return overlay, overlay.popup_rect(), [overlay._rect(span[:2]), overlay._rect(span[2:])]


def test_the_card_stays_beside_the_piece_of_the_word_under_the_mouse():
    overlay, card, (near, rest) = cut_word((1200, 300), (100, 350))
    assert card.left() <= near.right() and card.right() >= near.left()       # not at the other end of the page
    assert 0 <= card.top() - near.bottom() <= 10 and not card.intersects(rest)
    assert overlay.near_hover(1215, 315) and overlay.near_hover(115, 365)
    assert not overlay.near_hover(600, 340)                                  # between the pieces: another word
    overlay.close()


@pytest.mark.parametrize("first, second, vertical", [((300, 400), (240, 450), False), ((700, 400), (650, 100), True)])
def test_the_card_leaves_the_rest_of_a_cut_word_visible(first, second, vertical):
    overlay, card, (near, rest) = cut_word(first, second, vertical)
    assert not card.intersects(near) and not card.intersects(rest)
    assert overlay.popup_rect() == card                                      # and does not move afterwards
    overlay.close()


# ---------------------------------------------------------------- compact card
@pytest.mark.parametrize("gloss, short", [
    ("to live on (e.g. a salary); to subsist", "to live on"), ("promise, agreement", "promise"),
    ("(archaic)", "(archaic)"), ("word that goes on and on and on for ever", "word that goes on and on…")])
def test_one_translation_without_synonyms(gloss, short):
    assert short_gloss(Sense(glosses=[gloss, "another"])) == short


def test_compact_card_has_two_translations_on_one_line():
    html = card_html([entry("約束", "やくそく", "promise; agreement", "appointment", "contract")], compact=True,
                     anki_button_shown=True)
    text = re.sub(r"(?s)<style>.*?</style>|<[^>]+>", "", html).replace("&nbsp;", " ")
    assert "約束  やくそくpromise  |  appointment" in text
    assert "agreement" not in text and "contract" not in text
    popup, whole = shown(html), shown(card_html([entry("約束", "やくそく", "promise")]))
    # as wide as its line (Windows without a screen has no fonts: each character is a wide square there)
    line = popup.view.document().idealWidth()
    assert line <= popup.view.width() <= line + 2 and popup.width() < POPUP_WIDTH * COMPACT_WIDEST
    assert popup.height() < whole.height() / 2
    assert popup.view.document().size().height() < 45                                  # a single line
    one = card_html([entry("志", "こころざし", "will", "will")], compact=True)
    assert "class='bar'" not in one                                                    # the same word twice: once


def test_each_sense_of_a_recent_jitendex_is_read_on_its_own():
    """Its senses are marked "sense", no longer "sense-number": 甘い had a single meaning of thirty words."""
    from uyomi.yomitan import extract_senses

    def sense(*glosses):
        return {"tag": "li", "data": {"content": "sense"}, "content": [
            {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": g} for g in glosses]}]}
    definition = {"type": "structured-content", "content": [
        {"tag": "ul", "data": {"content": "sense-groups"}, "content": {
            "tag": "li", "data": {"content": "sense-group"}, "content": [
                {"tag": "span", "title": "adjective", "data": {"code": "adj-i"}, "content": "adjective"},
                {"tag": "ol", "content": [sense("sweet-tasting", "sweet"), sense("fragrant"), sense("naive")]}]}}]}
    senses = extract_senses([definition])
    assert [s.glosses for s in senses] == [["sweet-tasting", "sweet"], ["fragrant"], ["naive"]]
    assert all(s.tags == ["adjective"] for s in senses)
    html = card_html([entry("甘い", "あまい", definition)], compact=True)
    assert "sweet-tasting" in html and "fragrant" in html and "naive" not in html


def test_compact_card_says_when_anki_refuses():
    e = [entry("約束", "やくそく", "promise")]
    assert "Anki fermé" in card_html(e, compact=True, anki_status="error", anki_message="Anki fermé")
    assert "Basic" not in card_html(e, compact=True, anki_status="present", anki_message="Basic")


def test_a_click_opens_the_whole_card_and_the_next_word_is_compact_again():
    from uyomi.app_card import CardPart, Shown

    class Overlay:
        def set_hover(self, char, span, card, vertical, unfolded=None):
            self.card, self.unfolded = card, unfolded

    class Block:
        vertical = False

        def span(self, *_a):
            return []

    class Hit:
        char, block, offset = None, Block(), 0

    app = CardPart()
    app.s, app.overlay, app.kanji_cache = Settings(card_compact=True), Overlay(), {}
    app._dictionaries = lambda: ("", "")
    app.shown = Shown(None, Hit(), "約束", [entry("約束", "やくそく")])
    app._render(app.shown)
    assert app.overlay.card.startswith(COMPACT) and EXPAND_LINK in app.overlay.card
    assert app.overlay.unfolded and not app.overlay.unfolded.startswith(COMPACT)       # room kept for the whole card
    app._on_card_link(EXPAND_LINK)
    assert not app.overlay.card.startswith(COMPACT)
    app._render(Shown(None, Hit(), "食べ物", [entry("食べ物", "たべもの")]))
    assert app.overlay.card.startswith(COMPACT)
    apply_lookup(app.overlay, Hit(), [entry("約束", "やくそく")])
    assert not app.overlay.card.startswith(COMPACT)                                    # off at first


# ---------------------------------------------------------------- settings
@pytest.mark.parametrize("language, words", [("fr", ("très courant", "courant", "peu courant", "rare")),
                                             ("en", ("very common", "common", "uncommon", "rare"))])
def test_at_first_the_card_has_the_bar_and_its_word_in_the_language_of_the_user(language, words):
    from uyomi.i18n import set_language
    s = Settings()
    assert not s.frequency_details and not s.card_compact and s.language == ""       # language: the system's
    set_language(language)
    for rank, word in zip((50, 5000, 20000, 90000), words):
        e = entry("約束", "やくそく")
        e["frequencies"][0]["frequency"] = rank
        html = card_html([e], frequency_details=s.frequency_details, compact=s.card_compact)
        assert f">{word}</span>" in html and "icon:bar" in html and "BCCWJ" not in html


def test_compact_option_is_seen_in_the_preview_and_kept(tmp_path):
    from uyomi.settings_ui import SettingsDialog
    dialog = SettingsDialog(Settings(), False)
    assert not dialog.card_compact.isChecked() and not dialog.preview.compact
    dialog.card_compact.setChecked(True)
    assert dialog.preview.compact
    dialog._accept()
    dialog.result_settings()[0].save(tmp_path / "settings.json")
    assert Settings.load(tmp_path / "settings.json").card_compact is True
    dialog._reset_card_looks()
    assert not dialog.card_compact.isChecked()
    dialog.deleteLater()


def test_the_settings_are_readable_in_light_and_dark():
    from uyomi import look
    from test_card_window import contrast

    def rgb(color):
        return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    for colors in (look.LIGHT, look.DARK):
        for text, back in (("text", "page"), ("text", "card"), ("muted", "page"), ("muted", "card"), ("on", "accent")):
            assert contrast(rgb(colors[text]), rgb(colors[back])) >= 4.5, (text, back)
        assert not re.search(r"\{\w+\}", look.sheet(colors))
        assert all(Path(f).exists() for f in re.findall(r'url\("([^"]+)"\)', look.sheet(colors)))


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
def test_a_deck_name_too_long_for_the_compact_card_ends_with_dots(scale):
    popup = shown(card_html([entry("ある", "ある", "be")], compact=True, anki_button_shown=True, anki_status="present",
                            anki_message="1. JLPT Tango N5, 01 Vocabulary of the textbook"), scale)
    popup.point_at(mark_place(popup))
    assert popup.tip.text().startswith("dans Anki") and popup.tip.text().endswith("…")
    assert popup.tip.sizeHint().width() <= popup.tip.width() + 1        # nothing cut
    assert popup.rect().contains(popup.tip.geometry())
