"""Adding cards to a collection that lives its own life: words already there, decks and note types deleted, another
profile opened, another word chosen on the card. AnkiConnect is a small server that answers like the real one."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from uyomi.anki import AnkiAdder, AnkiClient
from uyomi.engines import RawLine, RawWord
from uyomi.layout import build_page
from uyomi.model import Box

TEXT = "昨日、行った。"
BLOCK = build_page([RawLine(TEXT, Box(140, 20, 280, 40), [RawWord(c, Box(20 + 40 * i, 20, 40, 40))
                                                         for i, c in enumerate(TEXT)])], 1000, 400).blocks[0]


def entry(term, reading):
    return {"headwords": [{"term": term, "reading": reading, "sources": [{"originalText": "行った"}]}],
            "definitions": [{"dictionary": "Jitendex.org", "entries": [f"meaning of {reading}"]}]}


IKU, OKONAU = entry("行く", "いく"), entry("行う", "おこなう")


class Dictionary:
    """Yomitan: 行った is いった (行く) first, and then おこなった (行う)."""
    FORMAT = {"name": "Mots", "type": "term", "deck": "Japonais", "model": "Basic",
              "fields": {"Front": {"value": "{expression}"}, "Back": {"value": "{glossary}{audio}"},
                         "Sentence": {"value": "{sentence}"}}}

    def __init__(self, builtin=True):
        self.builtin = builtin

    def term_entries(self, text):
        return [IKU, OKONAU]

    def kanji_entries(self, char):
        return []

    def anki_card_formats(self):
        return [self.FORMAT]

    def anki_fields(self, text, markers, kind="term", max_entries=1, include_media=False):
        words = [("行く", "いく", "iku.mp3"), ("行う", "おこなう", "okonau.mp3")][:max_entries]
        return {"fields": [{"expression": t, "reading": r, "furigana": f"<ruby>行<rt>{r[:-1]}</rt></ruby>{t[-1]}",
                            "glossary": f"meaning of {r}", "audio": f"[sound:{name}]"} for t, r, name in words],
                "audioMedia": [{"ankiFilename": name, "content": "AAAA"} for _t, _r, name in words],
                "dictionaryMedia": []}


@pytest.fixture
def anki():
    """The open collection: `decks`, `models` (note type -> fields), `notes`, `media`."""
    col = SimpleNamespace(decks={"Default"}, models={"Basic": ["Front", "Back", "Sentence"]}, notes=[], media=[])

    def refusal(note):
        if note["modelName"] not in col.models:
            return f"model was not found: {note['modelName']}"
        if note["deckName"] not in col.decks:
            return f"deck was not found: {note['deckName']}"
        first = col.models[note["modelName"]][0]
        if not note["options"]["allowDuplicate"] and any(
                n["modelName"] == note["modelName"] and n["fields"].get(first) == note["fields"].get(first)
                for n in col.notes):
            return "cannot create note because it is a duplicate"
        return None

    def answer(action, p):
        if action == "modelNames":
            return list(col.models)
        if action == "modelFieldNames":
            return col.models[p["modelName"]]
        if action == "createModel":
            col.models[p["modelName"]] = list(p["inOrderFields"])
        elif action == "createDeck":
            col.decks.add(p["deck"])
        elif action == "modelStyling":
            from uyomi.anki_model import CSS
            return {"css": CSS}
        elif action == "canAddNotesWithErrorDetail":
            return [{"canAdd": not (e := refusal(n)), **({"error": e} if e else {})} for n in p["notes"]]
        elif action == "addNote":
            if e := refusal(p["note"]):
                raise ValueError(e)
            col.notes.append(p["note"])
            return len(col.notes)
        elif action == "findNotes":
            deck = re.search(r'(?<!-)"deck:([^"*]+)"', p["query"])
            return [i for i, n in enumerate(col.notes, 1) if not deck or n["deckName"] == deck[1]]
        elif action == "updateNoteFields":
            col.notes[p["note"]["id"] - 1]["fields"].update(p["note"]["fields"])
        elif action == "notesInfo":
            return [{"noteId": i, "modelName": n["modelName"], "tags": [], "cards": [],
                     "fields": {name: {"value": n["fields"].get(name, ""), "order": k}
                                for k, name in enumerate(col.models.get(n["modelName"], n["fields"]))}}
                    for i, n in enumerate(col.notes, 1) if i in p["notes"]]
        elif action == "storeMediaFile":
            col.media.append(p["filename"])
        return None

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            try:
                reply = {"result": answer(body["action"], body.get("params", {})), "error": None}
            except ValueError as e:
                reply = {"result": None, "error": str(e)}
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    col.client = AnkiClient(f"http://127.0.0.1:{server.server_address[1]}")
    yield col
    server.shutdown()
    server.server_close()


def add(adder, entries, **kw):
    return adder.add("行った。", BLOCK, 3, 3, entries, **kw)


@pytest.mark.parametrize("builtin", [True, False])
def test_adding_anyway_really_adds_the_word(anki, builtin):
    """The card says "＋ again to add anyway": Anki must not refuse it because it already has the same note type.
    In the deck that already has the word, the card is replaced; in another one, it is added."""
    anki.decks |= {"Japonais", "Lecture"}
    adder = AnkiAdder(Dictionary(builtin), anki.client, format_name="Mots", deck="Japonais")
    adder.refresh_known(force=True)
    assert add(adder, [IKU, OKONAU]).status == "added"
    again = add(adder, [IKU, OKONAU])
    assert again.status == "duplicate" and again.forceable and len(anki.notes) == 1
    anki.notes[0]["fields"][anki.models[anki.notes[0]["modelName"]][-1]] = "old"
    again = add(adder, [IKU, OKONAU], force=True)
    assert again.status == "added" and again.note_ids == [1] and len(anki.notes) == 1
    assert "old" not in anki.notes[0]["fields"].values()
    anki.notes[0]["deckName"] = "Lecture"                     # the word is in another deck only
    assert add(adder, [IKU, OKONAU], force=True).status == "added"
    assert [n["deckName"] for n in anki.notes] == ["Lecture", "Japonais"]


@pytest.mark.parametrize("lost", ["deck", "note type", "both"])
def test_a_deck_or_a_note_type_deleted_in_anki_comes_back_with_the_next_card(anki, lost):
    """Deleted by the user, or another profile opened in Anki while Uyomi runs."""
    adder = AnkiAdder(Dictionary(), anki.client, deck="Uyomi")
    assert add(adder, [IKU]).status == "added"
    if lost != "note type":
        anki.decks.clear()
    if lost != "deck":
        anki.models.clear()
    probed = adder.probe("行う", "おこなう")
    assert probed.status == "absent", probed.message         # hovering a word: ＋, not an error
    result = add(adder, [OKONAU])
    assert result.status == "added", result.message
    assert "Uyomi" in anki.decks and "Uyomi" in anki.models and len(anki.notes) == 2


def test_the_note_has_the_furigana_of_the_word_chosen(anki):
    adder = AnkiAdder(Dictionary(), anki.client, deck="Uyomi")
    assert add(adder, [OKONAU, IKU]).status == "added"
    fields = anki.notes[0]["fields"]
    assert (fields["Word"], fields["Reading"]) == ("行う", "おこなう")
    assert fields["Furigana"] == "<ruby>行<rt>おこな</rt></ruby>う" and "おこなう" in fields["Meaning"]


def test_a_yomitan_format_is_filled_with_the_word_chosen(anki):
    anki.decks |= {"Japonais"}
    adder = AnkiAdder(Dictionary(builtin=False), anki.client, format_name="Mots")
    assert add(adder, [IKU, OKONAU]).status == add(adder, [OKONAU, IKU]).status == "added"
    first, second = (n["fields"] for n in anki.notes)
    assert (first["Front"], first["Back"]) == ("行く", "meaning of いく[sound:iku.mp3]")
    assert (second["Front"], second["Back"]) == ("行う", "meaning of おこなう[sound:okonau.mp3]")
    assert second["Sentence"] == "昨日、行った。"
    assert anki.media == ["iku.mp3", "okonau.mp3"]            # one sound per card, not those of the other words


def test_a_refused_card_leaves_no_file_in_anki(anki):
    anki.decks |= {"Japonais"}
    adder = AnkiAdder(Dictionary(builtin=False), anki.client, format_name="Mots")
    adder.known_match = lambda *a: None           # index of the known words not read yet: Anki itself refuses
    add(adder, [IKU])
    anki.media.clear()
    assert add(adder, [IKU]).status == "duplicate" and anki.media == []
