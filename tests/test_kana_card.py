"""A word usually written in kana: two buttons on the card, 漢 (usual card) and あ (word in kana, kanji on the back)."""
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from test_adjust import make_app
from test_anki_model import ENTRY, FakeYomitan, block_of
from test_anki_replace import Deck
from uyomi.anki import AnkiAdder, AnkiResult
from uyomi.card import ADD_LINK, AGAIN_LINK, HINT, KANA_LINK, TIP, card_html
from uyomi.dictionary.furigana import in_kana
from uyomi.overlay import CardPopup

BLOCK = block_of("何も出来ませんでした。")
OTHER = {**ENTRY, "headwords": [{"term": "食べる", "reading": "たべる"}],
         "definitions": [{"dictionary": "Jitendex.org", "entries": ["to eat"]}]}


@pytest.fixture(autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


@pytest.mark.parametrize("text, term, reading, kana", [
    ("出来ませんでした", "出来る", "できる", "できませんでした"),
    ("出来る", "出来る", "できる", "できる"),
    ("できない", "出来る", "できる", "できない"),                  # already in kana on the screen
    ("此処", "此処", "ここ", "ここ"),
    ("有り難かった", "有り難い", "ありがたい", "ありがたかった"),
    ("作って", "作る", "つくる", "つくって"),
    ("来ない", "来る", "くる", "来ない"),                          # こない: not known from くる, left as it is
    ("良くない", "良い", "いい", "良くない"),                      # よくない
])
def test_the_word_of_the_sentence_in_kana(text, term, reading, kana):
    assert in_kana(text, term, reading) == kana


def add(anki, adder=None, **kw):
    adder = adder or AnkiAdder(FakeYomitan(), anki, deck="Uyomi")
    return adder.add("出来ませんでした。", BLOCK, 2, 8, [ENTRY], **kw)


def test_the_kana_card_has_its_kanji_on_the_back_only():
    from uyomi import anki_model
    anki = Deck()
    result = add(anki, kana=True)
    assert result.status == "added" and result.kana
    fields = anki.added[0]["fields"]
    front = [fields["Word"], fields["Sentence"]]
    assert front == ["できる", "何も<b>できませんでした</b>。"] and "出来" not in "".join(front)
    assert fields["Info"] == "in kanji: 出来る" and fields["Reading"] == "" and fields["Furigana"] == "できる"
    assert "出" in fields["Kanji"]
    assert "{{Info}}" in anki_model.BACK and "{{Info}}" not in anki_model.FRONT


def test_the_two_cards_of_a_word_do_not_replace_each_other():
    kanji = {"Word": "出来る", "Reading": "できる", "Info": "usually kana"}
    kana = {"Word": "できる", "Reading": "", "Info": "in kanji: 出来る"}
    homonym = {**kana, "Info": "in kanji: 出切る"}
    anki = Deck({1: kanji, 2: homonym})
    assert add(anki, force=True, kana=True).status == "added" and len(anki.added) == 1 and not anki.updated
    anki = Deck({1: kanji, 2: homonym, 3: kana})
    assert add(anki, force=True, kana=True).note_ids == [3] and not anki.added
    assert add(anki, force=True).note_ids == [1]


def test_the_app_knows_which_words_are_there_in_kana():
    anki = Deck()
    adder = AnkiAdder(FakeYomitan(), anki, deck="Uyomi")
    adder.known.loaded = True
    adder.known.add("出来る", "Uyomi", "できる", 1)
    assert not adder.probe("出来る", "できる", True).kana
    assert add(anki, adder, force=True, kana=True).kana
    assert adder.probe("出来る", "できる", True).kana
    assert add(anki, adder, force=True).kana                     # the usual card added after it: あ still there


def buttons(entry=ENTRY, **kw):
    html = card_html([entry], anki_button_shown=True, **{"anki_kana": False, **kw})
    return [name for name in ("addkana", "kanadone", "addkanji", "add'", "done'", "busy'") if f"icon:{name}" in html]


@pytest.mark.parametrize("compact", [False, True])
def test_two_buttons_only_for_a_word_usually_in_kana(compact):
    assert buttons(compact=compact) == ["addkana", "addkanji"]
    assert buttons(OTHER, compact=compact) == ["add'"]
    assert buttons(anki_kana=None, compact=compact) == ["add'"]              # Yomitan's own card formats
    assert buttons(anki_status="present", compact=compact) == ["addkana", "done'"]
    assert buttons(anki_status="added", anki_kana=True, compact=compact) == ["kanadone", "done'"]


@pytest.mark.parametrize("scale", [0.8, 1.0, 2.0])
@pytest.mark.parametrize("compact", [False, True])
def test_each_button_says_what_it_adds_and_only_the_mark_changes(scale, compact):
    popup = CardPopup(exclude_capture=False)
    popup.set_style(scale)
    popup.set_card(card_html([ENTRY], anki_button_shown=True, anki_kana=False, compact=compact))

    def places(kind):
        origin = QPointF(popup.view.geometry().topLeft())
        return [rect.translated(origin).center() for _name, rect in popup._named(kind)]
    for place, text in zip(places(HINT), ("ajouter en kana · できる", "ajouter en kanji · 出来る"), strict=True):
        popup.point_at(place)
        assert not popup.tip.isHidden() and popup.tip.text() == text and not popup.again
        assert popup.rect().contains(popup.tip.geometry()) and not popup.tip.geometry().contains(place.toPoint())
    popup.set_card(card_html([ENTRY], anki_button_shown=True, anki_kana=False, anki_status="present", compact=compact))
    popup.point_at(places(HINT)[0])
    assert popup.tip.text() == "ajouter en kana · できる" and not popup.again
    popup.point_at(places(TIP)[0])
    assert popup.tip.text() == "dans Anki" and popup.again
    popup.point_at(places(HINT)[0])
    assert popup.tip.text() == "ajouter en kana · できる" and not popup.again


def test_the_clicks():
    app, calls = make_app(), []
    app.bridge.anki_done.connect(app._on_anki_done)

    def adder_add(*args, force=False, kana=False):
        calls.append((force, kana))
        return AnkiResult("added", kana=kana)
    app.adder.add = adder_add
    app._on_card_link(KANA_LINK)
    app._on_card_link(KANA_LINK)                                 # double click: once
    assert calls == [(False, True)] and app.shown.anki.kana
    app._on_card_link(AGAIN_LINK)                                # then the usual one, with ✓
    assert calls[1:] == [(True, False)]
    app.shown.anki = AnkiResult("present", source="Uyomi")       # there in kanji: あ adds without a warning
    app._on_card_link(KANA_LINK)
    assert calls[2:] == [(True, True)]
    app.shown.anki = None
    app._on_card_link(ADD_LINK)
    assert calls[3:] == [(False, False)]
