"""A word added again: into the chosen deck, over the card this deck already has for it."""
from test_anki import FORMAT
from test_anki_model import ENTRY, FakeAnki, FakeYomitan, block_of
from uyomi import anki_model
from uyomi.anki import AnkiAdder, AnkiError, word_fields

BLOCK = block_of("何も出来ませんでした。")


class Deck(FakeAnki):
    """Anki whose search finds `notes`: {id: fields}."""

    def __init__(self, notes=None, broken=False):
        super().__init__(models=["Uyomi"], css=anki_model.CSS)
        self.notes, self.broken, self.queries, self.updated = notes or {}, broken, [], []

    def invoke(self, action, **params):
        if action == "findNotes":
            if self.broken:
                raise AnkiError("closed")
            self.queries.append(params["query"])
            return list(self.notes)
        if action == "notesInfo":
            return [{"noteId": i, "fields": {k: {"value": v} for k, v in self.notes[i].items()}}
                    for i in params["notes"]]
        return super().invoke(action, **params)

    def update_note(self, note_id, fields):
        self.updated.append((note_id, fields))


def add(anki, force=True):
    return AnkiAdder(FakeYomitan(), anki, deck="Uyomi").add("出来ませんでした。", BLOCK, 2, 8, [ENTRY], force=force)


def test_the_card_of_the_chosen_deck_is_replaced_and_no_second_one_is_added():
    anki = Deck({9: {"Word": "出来る", "Reading": "できる"}, 5: {"Word": "出来る", "Reading": "できる"}})
    res = add(anki)
    assert res.status == "added" and res.deck == "Uyomi" and res.note_ids == [5]     # the oldest: most reviews
    assert not anki.added and [i for i, _ in anki.updated] == [5]
    assert anki.updated[0][1]["Sentence"] == "何も<b>出来ませんでした</b>。"
    assert '"note:Uyomi" "deck:Uyomi" -"deck:Uyomi::*" "Word:出来る"' in anki.queries


def test_no_card_in_the_chosen_deck_or_another_reading_adds_a_new_one():
    for notes in ({}, {5: {"Word": "出来る", "Reading": "しゅったいる"}}):
        anki = Deck(notes)
        assert add(anki).status == "added" and not anki.updated
        assert anki.added[0]["deckName"] == "Uyomi" and anki.added[0]["options"]["allowDuplicate"] is True


def test_nothing_is_replaced_without_asking_nor_added_when_the_search_fails():
    anki = Deck({5: {"Word": "出来る", "Reading": "できる"}})
    anki.can_add = lambda note: False
    assert add(anki, force=False).status == "duplicate" and not anki.updated and not anki.added
    broken = Deck(broken=True)
    assert add(broken).status == "error" and not broken.updated and not broken.added


def test_the_word_of_a_yomitan_card_is_recognized_by_its_own_fields():
    assert word_fields(FORMAT) == ["Front", "Reading"]
    assert word_fields({"fields": {"Front": {"value": "{sentence}"}, "Back": {"value": "{expression}: {glossary}"},
                                   "Kana": {"value": "{reading}"}}}) == []   # nothing sure: a new card is added


# ---------------------------------------------------------------- the deck shown on ✓
class Decks(Deck):
    def decks_of(self, note_ids):
        if self.broken:
            raise AnkiError("busy")
        return ["Genki::L1", "Uyomi"] if note_ids else []


def known(broken=False):
    adder = AnkiAdder(FakeYomitan(), Decks(broken=broken), deck="Uyomi")
    adder.known.loaded = True
    adder.known.add("出来る", "Ukiyomi", "できる", 5)
    return adder


def test_the_decks_of_a_known_word_come_with_the_chosen_one_first():
    assert known().probe("出来る", "できる").decks == ["Uyomi", "Genki::L1"]
    dup = known().add("出来ませんでした。", BLOCK, 2, 8, [ENTRY])
    assert dup.status == "duplicate" and dup.decks == ["Uyomi", "Genki::L1"]
    assert known().add("出来ませんでした。", BLOCK, 2, 8, [ENTRY], force=True).decks == ["Uyomi"]
    busy = known(broken=True).probe("出来る", "できる")
    assert busy.status == "present" and busy.decks == []          # ✓ all the same, without the deck


def test_a_deck_is_shown_by_its_own_name():
    from uyomi.app_card import deck_names
    assert deck_names(["Japanese::Vocab::Yomitan"]) == "Yomitan" and deck_names([]) == ""
    assert deck_names(["A::x", "B::x", "C::y"]) == "x, y" and deck_names(["a", "b", "c"]) == "a, b, …"
