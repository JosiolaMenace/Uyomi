# Offline mode: the built-in dictionary

Uyomi can look words up in two ways, chosen in the settings ("Dictionary source"):

- **Yomitan** (as before): the Yomitan browser extension, through its local API (`uyomi/yomitan.py`,
  `YomitanClient`). The browser must stay open.
- **Built-in**: dictionaries in Yomitan's format (.zip), imported once into an SQLite database
  (`uyomi/dictionary/`, `LocalDictionary`). No browser. Pure Python: works on a Mac too.

Nothing comes with Uyomi: users import their own .zip files (Jitendex, JMdict, JMdict French, frequency
dictionaries, KANJIDIC…).

## The contract: what the rest of Uyomi expects from a source

`LocalDictionary` has the same methods as `YomitanClient` and returns data **of the same shape**, so that the card
(`card.py`), Anki (`anki.py`), the kanji (`kanji.py`), the JLPT levels (`jlpt.py`) and `App` hardly change. Only
the fields below are read by Uyomi; the other fields of Yomitan's answers may be missing.

| Method | Called by | Role |
|---|---|---|
| `listening() -> bool` | `app_tray.py` (connection state), `setup_check.py` | immediate answer: is the source ready? |
| `available() -> bool` | – | the same, with a real request |
| `term_entries(text) -> list[dict]` | `app_card.py` (hover), `app.py` (list of dictionaries), `anki.py`, `__main__.py lookup` | longest match at the start of `text` |
| `kanji_entries(char) -> list[dict]` | `app_card.py` (kanji section), `anki.py` (tiles) | readings and meanings of a kanji |
| `anki_fields(text, markers, kind, max_entries, include_media) -> dict` | `anki.py` | values of the markers for Yomitan's own card formats; in built-in mode, only `{furigana}` |
| `anki_card_formats() -> list[dict]` | `anki.py`, `app_dialogs.py` (settings) | Yomitan's card formats; in built-in mode: `[]` |

Errors: `YomitanError` (or a subclass) when the source does not answer, so that the existing `except` clauses of
`app_card.py` and `anki.py` stay valid.

### `term_entries(text)`: a list of entries, the best first

```python
{
  "maxOriginalTextLength": 6,          # app_card.py: length underlined on the screen; __main__.py
  "headwords": [{                      # only headwords[0] is read
      "term": "食べる",                 # dictionary form
      "reading": "たべる",
      "sources": [{"originalText": "食べさせられなかった"}],   # text found on the screen (the card's "← …" line)
      "tags": [{"name": "news1"}, {"name": "ichi1"}],          # tags of the word ("news" badge)
  }],
  "definitions": [{                    # one per dictionary, in order of priority
      "dictionary": "Jitendex.org [2025-01-01]",   # name; short_dict removes the version in brackets
      "entries": [...],                # the term bank's "glossary" as it is: texts or structured content
      "sequences": [1358280],          # JMdict number (jlpt.py: JLPT level)
  }],
  "frequencies": [{                    # card.frequency_rank: the smallest rank, headwordIndex 0 (always ranks, see below)
      "headwordIndex": 0, "dictionary": "BCCWJ", "dictionaryAlias": "BCCWJ", "frequency": 1234,
  }],
  "inflectionRuleChainCandidates": [{  # the card's "← causative · passive · negative · past" line
      "inflectionRules": [{"name": "causative"}, {"name": "passive"}, {"name": "negative"}, {"name": "past"}],
  }],
}
```

In `definitions[].entries`, `yomitan.extract_senses` reads both kinds of "glossary" found in the .zip files: plain
texts (JMdict) and structured content (`{"type": "structured-content", …}` in Jitendex, with tags, examples,
`data.content` = `glossary`, `example-sentence`…). The built-in mode copies them as they are in the .zip, without
changing them.

### `kanji_entries(char)`

```python
[{"character": "食", "onyomi": ["ショク", "ジキ"], "kunyomi": ["く.う", "た.べる"],
  "definitions": ["eat", "food"]}]
```

### `anki_fields(text, ["furigana"])`

`{"fields": [{"furigana": "<ruby>食<rt>た</rt></ruby>べる"}]}`. All the fields of the "Uyomi" note type
(`anki_model.py`), furigana included, are computed by Uyomi from the entry shown on the card
(`AnkiAdder.build_own_fields`), whichever the source. Yomitan's own card formats (`{glossary}`, `{audio}`…) are only
for the Yomitan mode: in built-in mode, the list of formats is empty and only the Uyomi note type is offered.

## Importing .zip files (Yomitan's format)

| File in the .zip | Content (JSON arrays) | Stored in |
|---|---|---|
| `index.json` | `title`, `revision`, `format`/`version`, `frequencyMode` | `dictionaries` table |
| `term_bank_*.json` | `[written form, reading, definition tags, rules, score, glossary, sequence, term tags]` | `terms` table (indexed by written form and reading) |
| `term_meta_bank_*.json` | `[written form, "freq", value]` (value: number, text, `{value, displayValue}` or `{reading, frequency}`) | `term_meta` table |
| `kanji_bank_*.json` | `[kanji, on, kun, tags, meanings, stats]` | `kanji` table |
| `tag_bank_*.json` | `[name, category, order, notes, score]` | `tags` table |

Database: `dictionaries.sqlite` in `native.DATA_DIR` (Windows: `%LOCALAPPDATA%\Uyomi`; Mac:
`~/Library/Application Support/Uyomi`). A dictionary already imported (same title) is replaced. Dictionaries can
be removed and reordered (priority, as in Yomitan).

**Frequency dictionaries** give ranks (1: the most common word), numbers of occurrences, or levels. `frequencyMode`
says which, but many leave it out, BCCWJ to begin with: `frequency.py` then tells them apart by comparing a few very
common words with uncommon ones. A number of occurrences becomes a rank (its place among all the words of the
dictionary), and levels are left out, so that `frequencies` holds nothing but ranks. `YomitanClient` does the same
with what Yomitan answers, except that a number of occurrences is left out too: the rank cannot be known.

Lookups and the settings never wait for an import (`store.py`): each file of the .zip is stored in a short
transaction of its own, under a number that is not in the `dictionaries` table yet, and the last transaction puts it
there, in the place of the older edition. Until then the number is in the `unfinished` table: an import that was
cancelled, failed or was killed leaves nothing on the card, and its rows are deleted later. The same goes for a
dictionary removed or replaced. The disk space is given back afterwards (`compact`, `tidy`), and a damaged database is
set aside and started again.

## Lookup (as in Yomitan)

1. For each prefix of the text, from the longest to the shortest: variants (katakana → hiragana, full-width
   digits…), then **deinflection**: Yomitan's Japanese rules (`japanese-transforms`), keeping the chain of
   transformations applied.
2. Each candidate form is looked up in `terms` (written form or reading); only the entries whose rules (`v1`,
   `v5`, `adj-i`…) accept the last transformation are kept.
3. Sorting, as in Yomitan with its default settings: longest original text, fewer conversions (katakana →
   hiragana…), fewer transformations, word found by its written form rather than its reading, dictionary
   priority, dictionary score. Frequency is not a sorting criterion (Yomitan uses it only when a "sort
   dictionary" is chosen): it is only shown. With BCCWJ-LUW, sorting by frequency would put 日本語 【にっぽんご】
   before 【にほんご】. Entries with the same word and reading are grouped (one `definition` per dictionary entry).

## Measurements (December 2026, real dictionaries)

- Importing Jitendex (301,765 entries): 28 s, 241 MB; with JMdict French, BCCWJ-LUW and KANJIDIC: 342 MB.
- Looking up a 16-character text: 3 to 12 ms.
- Compared with Yomitan (same .zip files) on 32 words, inflected or not: same word, same reading, same text found
  and same chain of transformations for all 32.

From the command line: `python -m uyomi dict` (list), `--import file.zip`, `--remove title`, `--lookup text`.

## What changes in the interface

- Settings: "Dictionary source: Yomitan / built-in" and, in built-in mode, the list of imported dictionaries with
  "Import…" and "Remove".
- Installation check: the Yomitan line becomes "Dictionaries: N imported", with an import button.
- Lists of dictionaries (main / second language): in built-in mode, read directly from the database.
