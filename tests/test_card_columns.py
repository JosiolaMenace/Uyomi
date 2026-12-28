"""Alignment of the kanji of the opened card (card_columns), measured on the card as it is laid out."""
import pytest
from PySide6.QtGui import QTextTable
from PySide6.QtWidgets import QApplication

from uyomi.card import card_html
from uyomi.card_columns import share
from uyomi.kanji import is_own_kanji
from uyomi.overlay import CardPopup


def k(on, kun, *meanings):
    return {"onyomi": on, "kunyomi": kun, "definitions": list(meanings)}


KANJI = {"食": k(["ショク", "ジキ"], ["く.う", "た.べる", "は.む"], "eat", "food"), "物": k(["ブツ"], ["もの"], "thing"),
         "高": k(["コウ"], ["たか.い"], "tall", "high"), "等": k(["トウ"], ["ひと.しい", "など"], "etc.", "and so forth"),
         "学": k(["ガク"], ["まな.ぶ"], "study", "learning"), "校": k(["コウ", "キョウ"], [], "exam", "school"),
         "自": k(["ジ", "シ"], ["みずか.ら", "おの.ずから"], "oneself"), "動": k(["ドウ"], ["うご.く"], "move", "motion"),
         "車": k(["シャ"], ["くるま"], "car")}
WORDS = [("食べ物", "たべもの"), ("高等学校", "こうとうがっこう"), ("お車", "おくるま"), ("自動車", "じどうしゃ"),
         ("自動食物車", "じどうしょくもつしゃ")]


def lines(doc, block):
    """Left and right of each line of text of a block, and its text."""
    x, out = doc.documentLayout().blockBoundingRect(block).x(), []
    for i in range(block.layout().lineCount()):
        line = block.layout().lineAt(i)
        text = block.text()[line.textStart():line.textStart() + line.textLength()]
        if text.strip("\xa0 \u2028"):
            rect = line.naturalTextRect()
            out.append((x + rect.x(), x + rect.right(), text))
    return out


@pytest.mark.parametrize("scale, width", [(1.0, 1.0), (1.5, 1.0), (0.8, 1.0), (1.0, 0.8), (1.0, 1.4)])
@pytest.mark.parametrize("term, reading", WORDS)
def test_each_kanji_is_centered_above_its_meaning_and_readings(term, reading, scale, width):
    QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    popup.set_style(scale=scale, width=width)
    entry = {"headwords": [{"term": term, "reading": reading}],
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["meaning"]}]}
    popup.set_card(card_html([entry], anki_status="present", anki_button_shown=True, anki_open_shown=True,
                             audio_link=True, kanji_links=True, kanji={c: KANJI[c] for c in term if c in KANJI}))
    doc = popup.view.document()
    tables = [f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)]

    def cell(table, row, column):
        return lines(doc, table.cellAt(row, column).firstCursorPosition().block())
    characters = [found for found, _count, _kana in popup._named_glyphs()]
    if not characters:                               # long word: tiles of the same width under it
        each = (popup.width() - 32) / 3
        for row in range(tables[1].rows()):
            if tables[1].cellAt(row, 0).columnSpan() > 1:      # "reading of the whole word"
                continue
            for column in range(3):
                for left, right, text in cell(tables[1], row, column):
                    assert abs((left + right) / 2 - each * (column + 0.5)) <= 1.2, text
        return
    kanji, edges = [rect for rect, glyph, _font in characters if is_own_kanji(glyph.text)], []
    for column, rect in enumerate(kanji):
        below = cell(tables[0], 1, column) + cell(tables[0], 2, column)
        if len(kanji) > 1:
            for left, right, text in below:
                assert abs((left + right) / 2 - rect.center().x()) <= 1.0, text
        found = below + cell(tables[0], 0, column)
        assert len(cell(tables[0], 0, column)) == 1            # the characters stay on one line
        edges.append((min(f[0] for f in found), max(f[1] for f in found)))
    assert abs(edges[0][0]) <= 1.0                              # in line with the text of the card
    gaps = [b[0] - a[1] for a, b in zip(edges, edges[1:])]
    assert not gaps or (min(gaps) > 5 * scale and max(gaps) - min(gaps) <= 2.0), gaps
    buttons = tables[0].childFrames()[0]
    assert edges[-1][1] <= doc.documentLayout().frameBoundingRect(buttons).x()
    assert buttons.cellAt(0, 0).firstCursorPosition().block().layout().lineCount() == 1


def test_readings_are_never_cut():
    QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    entry = {"headwords": [{"term": "高等学校", "reading": "こうとうがっこう"}],
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["meaning"]}]}
    popup.set_card(card_html([entry], anki_button_shown=True, kanji_links=True, kanji=KANJI))
    table = next(f for f in popup.view.document().rootFrame().childFrames() if isinstance(f, QTextTable))
    shown = [text.strip("\u2028\xa0 ") for _l, _r, text in
             lines(popup.view.document(), table.cellAt(2, 1).firstCursorPosition().block())]
    whole = {"トウ", "ひとしい", "など"}
    assert {part.strip("\xa0 ") for text in shown for part in text.split("·")} == whole


def test_share_keeps_room_for_the_characters():
    assert share([50, 60], 200, [10, 10]) == [50, 60]
    widths = share([50, 200, 120], 210, [40, 40, 100])
    assert abs(sum(widths) - 210) < 0.01 and widths[0] == 50 and widths[2] >= 100
