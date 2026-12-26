"""Rarity of a word from 1 to 10: the scale, the gem that fills up, and the option."""
import pytest

from uyomi import card
from uyomi.card import COMMONNESS, RARITY_COLORS, RARITY_MAX, card_html, commonness, rarity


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
    assert RARITY_MAX == 10 == 2 * len(RARITY_COLORS)


def test_scale_agrees_with_the_badge_it_replaces():
    lines = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 2, 7: 2, 8: 3, 9: 3, 10: 3}   # rarity -> line of COMMONNESS
    for limit in (*card.RARITY_RANKS, *(c[0] for c in COMMONNESS if c[0])):
        for rank in (limit, limit + 1):
            assert lines[rarity(rank)] == commonness(rank), rank
    for level in (5, 4, 3, 2, 1):                                            # no frequency dictionary knows the word
        assert lines[rarity(None, level)] == commonness(None, level)
    assert lines[rarity(None, None, news=True)] == commonness(None, None, news=True)
    assert rarity(None) is None


def test_gem_replaces_the_badge_or_the_rank_only_when_asked():
    plain, gem = card_html([entry(25789)]), card_html([entry(25789)], rarity_gem=True)
    assert "rare" in plain and "icon:gem" not in plain
    assert "icon:gem8" in gem and ">8</span>" in gem and "/10" in gem and "background-color:#5A5A5A" not in gem
    details = card_html([entry(25789, ["news2k"])], rarity_gem=True, frequency_details=True)
    assert "news2k" in details and "icon:gem8" in details and "BCCWJ" not in details
    assert "icon:gem" not in card_html([entry()], rarity_gem=True)           # nothing known: no gem


def test_gem_fills_up_little_by_little(qt):
    from uyomi.overlay import gem_icon
    for theme in ("dark", "light"):
        filled = []
        for level in range(1, RARITY_MAX + 1):
            img = gem_icon(level, 22, 4.0, theme)
            filled.append(sum(img.pixelColor(x, y).alpha() > 200 for x in range(0, 88) for y in range(0, 88)))
        steps = [b - a for a, b in zip(filled, filled[1:])]
        # equal shares of the surface (the outline, always drawn, hides a part of the first and last ones)
        assert min(steps) > 0.4 * max(steps), filled


@pytest.mark.parametrize("scale", [0.8, 1.0, 1.5, 2.0])
def test_gem_and_number_stay_on_one_line_beside_the_buttons(qt, scale):
    from uyomi.overlay import CardPopup
    popup = CardPopup()
    popup.set_style(scale)
    popup.set_card(card_html([entry(300_000)], anki_button_shown=True, audio_link=True, rarity_gem=True))
    doc = popup.view.document()
    block, middles = doc.begin(), {}
    while block.isValid():
        text = block.text()
        if text.strip() and block.layout().lineCount():
            line = block.layout().lineAt(0)
            middles[text] = (doc.documentLayout().blockBoundingRect(block).top() + line.y() + line.height() / 2,
                             block.layout().lineCount())
        block = block.next()
    number, lines = middles["10/10"]
    assert lines == 1
    gem = middles["\ufffc"][0]
    assert abs(number - gem) <= 2 * scale


def test_option_is_off_at_first_and_kept(qt, tmp_path):
    from uyomi.config import Settings
    from uyomi.settings_ui import SettingsDialog
    s = Settings()
    assert s.rarity_gem is False
    d = SettingsDialog(s, False)
    before = d.preview.html
    d.rarity_gem.setChecked(True)
    assert "icon:gem" in d.preview.html and "icon:gem" not in before         # seen at once in the preview
    d._accept()
    kept = d.result_settings()[0]
    assert kept.rarity_gem is True
    kept.save(tmp_path / "settings.json")
    assert Settings.load(tmp_path / "settings.json").rarity_gem is True
