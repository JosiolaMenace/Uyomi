"""How common a word is: the scale from 1 to 10, the bar of the card, and the exact values."""
import pytest

from uyomi import card
from uyomi.card import COMMONNESS, RARITY_MAX, card_html, commonness, rarity


def entry(rank=None, tags=()):
    e = {"headwords": [{"term": "簪", "reading": "かんざし", "sources": [{"originalText": "簪"}],
                        "tags": [{"name": t} for t in tags]}],
         "definitions": [{"dictionary": "Jitendex.org", "entries": ["ornamental hairpin"]}]}
    if rank is not None:
        e["frequencies"] = [{"dictionary": "BCCWJ", "frequency": rank, "headwordIndex": 0}]
    return e


@pytest.fixture
def qt():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_scale_goes_from_1_to_10_with_the_rank():
    assert [rarity(r) for r in (1, 500, 501, 1602, 2983, 6175, 8952, 19424, 25789, 75993, 100_000, 100_001, 10**6)] == [
        1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 10, 10]
    assert RARITY_MAX == 10


def test_scale_agrees_with_the_word_beside_the_bar():
    lines = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 2, 7: 2, 8: 3, 9: 3, 10: 3}   # rarity -> line of COMMONNESS
    for limit in (*card.RARITY_RANKS, *(c[0] for c in COMMONNESS if c[0])):
        for rank in (limit, limit + 1):
            assert lines[rarity(rank)] == commonness(rank), rank
    for level in (5, 4, 3, 2, 1):                                            # no frequency dictionary knows the word
        assert lines[rarity(None, level)] == commonness(None, level)
    assert lines[rarity(None, None, news=True)] == commonness(None, None, news=True)
    assert rarity(None) is None


def test_bar_is_full_for_the_most_common_words():
    assert ">rare</span>" in card_html([entry(25789)]) and "icon:bar3'" in card_html([entry(25789)])   # rarity 8
    assert "icon:bar10'" in card_html([entry(1)]) and "icon:bar1'" in card_html([entry(10**6)])
    assert "icon:bar" not in card_html([entry()])                            # nothing known: no bar


def test_bar_has_ten_marks_and_the_right_number_filled(qt):
    from uyomi.overlay import IMAGE_EMPTY, ORANGE, bar_icon
    for theme in ("dark", "light"):
        for filled in range(1, RARITY_MAX + 1):
            img = bar_icon(filled, 100, 8, 2.0, theme)
            marks = [img.pixelColor(20 * i + 10, 8) for i in range(RARITY_MAX)]
            assert marks == [ORANGE] * filled + [IMAGE_EMPTY[theme]] * (RARITY_MAX - filled)


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
def test_exact_values_are_under_the_word_each_on_its_background(qt, scale):
    from PySide6.QtGui import QFontMetrics
    from uyomi.overlay import CardPopup
    popup = CardPopup()
    popup.set_style(scale)
    popup.set_card(card_html([entry(25789, ["news2k"])], frequency_details=True))
    (news, first), (rank, second) = popup.chips()
    metrics = QFontMetrics(popup.view.document().defaultFont())
    for rect, text in ((news, "news2k"), (rank, "BCCWJ 25789")):             # behind the whole text, not its start
        assert rect.width() > 0.8 * metrics.horizontalAdvance(text)
    assert not first and not second and news.right() < rank.left() and rank.right() < popup.width()
    assert news.left() >= 0 and news.top() > popup.furigana()[0][0].bottom()
    assert "icon:bar3'" in popup.html                                        # the bar stays
    popup.set_card(card_html([entry(25789, ["news2k"])]))
    assert popup.chips() == [] and "news2k" not in popup.html                # off at first


def test_an_old_settings_file_with_the_gem_still_opens(tmp_path):
    from uyomi.config import Settings
    (tmp_path / "settings.json").write_text('{"rarity_gem": true, "card_senses": 5}', encoding="utf-8")
    assert Settings.load(tmp_path / "settings.json").card_senses == 5
