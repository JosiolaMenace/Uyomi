"""Frequency dictionaries: ranks, numbers of occurrences or levels, told apart when they do not say."""
import json
import zipfile

import pytest

from uyomi.dictionary import LocalDictionary
from uyomi.dictionary.local import _frequency
from uyomi.frequency import COMMON, COUNTS, LEVELS, RANKS, UNCOMMON, guess_mode
from uyomi.yomitan import YomitanClient, YomitanError, frequency_rank

RANK = {w: 50 + 20 * i for i, w in enumerate(COMMON)} | {w: 9000 + 900 * i for i, w in enumerate(UNCOMMON)}
COUNT = {w: 90_000 - 5000 * i for i, w in enumerate(COMMON)} | {w: 40 - 3 * i for i, w in enumerate(UNCOMMON)}
LEVEL = {w: 5 for w in COMMON} | {w: 1 for w in UNCOMMON}


def dictionary(tmp_path, numbers: dict, name: str = "Freq", **index) -> LocalDictionary:
    """A database with this frequency dictionary and one of words (those of the frequencies)."""
    d = LocalDictionary(tmp_path / "dict.sqlite")
    for title, bank, rows, extra in (
            ("Words", "term_bank_1.json", [[w, "", "n", "", 0, [w], i, ""] for i, w in enumerate(numbers)], {}),
            (name, "term_meta_bank_1.json", [[w, "freq", n] for w, n in numbers.items()], index)):
        path = tmp_path / f"{title}.zip"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("index.json", json.dumps({"title": title, "format": 3, "revision": "1", **extra}))
            z.writestr(bank, json.dumps(rows, ensure_ascii=False))
        d.store.import_zip(path)
    return d


def rank(source, word: str):
    return frequency_rank(source.term_entries(word)[0])[0]


def test_the_numbers_of_a_few_words_tell_ranks_counts_and_levels_apart():
    def mode(numbers):
        return guess_mode({w: [n] for w, n in numbers.items()})
    assert [mode(n) for n in (RANK, COUNT, LEVEL)] == [RANKS, COUNTS, LEVELS]
    assert guess_mode({}) == RANKS and mode({w: COUNT[w] for w in COMMON}) == RANKS     # too few words to tell: as before
    # the JLPT lists know two of the uncommon words: their N1 (1) passed for "the most common word of all"
    assert mode({"人": 5, "今": 5, "時間": 5, "言う": 5, "思う": 4, "匙": 2, "蝋燭": 2}) == LEVELS
    # real numbers of BCCWJ: one per reading, some of them very rare
    assert guess_mode({"人": [55, 67, 132, 25550, 37899], "今": [99, 112, 2445], "手": [131, 177, 2944],
                       "前": [111, 127, 973, 2404], "蛍": [7747, 7766, 536048], "暁": [10817, 11311],
                       "匙": [17134, 26132, 331028], "簪": [25789, 31154]}) == RANKS


def test_a_dictionary_that_counts_occurrences_gives_ranks_too(tmp_path):
    """Its numbers were taken for ranks: a word met 13 times passed for the 13th most common one."""
    d = dictionary(tmp_path, COUNT)
    assert rank(d, "人") == 1 and rank(d, "今") == 2
    assert rank(d, "囲炉裏") == len(COUNT)
    d.store.close()


@pytest.mark.parametrize("numbers, index, expected", [
    (RANK, {}, (50, 17100)),
    (COUNT, {"frequencyMode": "rank-based"}, (90_000, 13)),          # said by the dictionary: no guess
    (RANK, {"frequencyMode": "occurrence-based"}, (20, 1)),
    (LEVEL, {}, (None, None)),                                       # JLPT levels, stars: no frequency
    (LEVEL, {"frequencyMode": "occurrence-based"}, (None, None)),    # whatever they say, to be sorted
    ({**RANK, "人": {"value": 50, "displayValue": "50㋕"}, "囲炉裏": "17,100 (rare)"}, {}, (50, 17100)),
    ({w: n / 1000 for w, n in COUNT.items()}, {}, (1, 20)),          # per thousand: 0.013 is a number too
])
def test_ranks_are_kept_and_levels_left_out(tmp_path, numbers, index, expected):
    d = dictionary(tmp_path, numbers, **index)
    assert (rank(d, "人"), rank(d, "囲炉裏")) == expected
    d.store.close()


def test_a_dictionary_imported_again_is_looked_at_again(tmp_path):
    d = dictionary(tmp_path, COUNT)
    assert rank(d, "人") == 1
    d.store.remove("Freq")
    d.store.remove("Words")
    d.store.close()
    (tmp_path / "other").mkdir()
    again = dictionary(tmp_path / "other", RANK, name="Freq")
    assert rank(again, "人") == 50
    again.store.close()


@pytest.mark.parametrize("text, number", [
    ("1234", 1234), ("12,345", 12345), ("3.5", 3.5), ("1234/5678", 1234), ("★★★ (1234)", 1234), ("1234㋕", 1234),
    ("② 120", 120), ("12² (N3)", 12), ("①", None), ("", None), ("★★★", None)])
def test_the_first_number_of_a_text_is_the_one_kept(text, number):
    """As in Yomitan. "3.5" was read 35, "1234/5678" twelve million, and ② stopped the lookup."""
    value, shown = _frequency(text)
    assert (value and value["frequency"]) == number and shown == text


@pytest.mark.parametrize("data", [float("inf"), float("nan"), True, None, [], {}, {"value": "12"}, {"value": None}])
def test_what_is_not_a_number_is_left_out(data):
    assert _frequency(data)[0] is None or data == {"value": "12"}


# ------------------------------------------------------------------ the browser's Yomitan
class Browser(YomitanClient):
    """Yomitan's API with these frequency dictionaries: name -> word -> number."""

    def __init__(self, dictionaries: dict) -> None:
        super().__init__()
        self.dictionaries, self.asked = dictionaries, []

    def _post(self, path, body=None):
        word = body["term"]
        self.asked.append(word)
        return {"dictionaryEntries": [{
            "headwords": [{"term": word, "reading": word}],
            "frequencies": [{"headwordIndex": 0, "dictionary": name, "dictionaryAlias": name, "frequency": words[word]}
                            for name, words in self.dictionaries.items() if word in words]}]}


def test_yomitan_counts_and_levels_are_left_out_after_a_few_questions_asked_once():
    client = Browser({"BCCWJ": RANK, "Innocent Corpus": COUNT, "JLPT": LEVEL})
    entry = client.term_entries("囲炉裏")[0]
    assert frequency_rank(entry) == (17100, "BCCWJ")
    assert [f["dictionary"] for f in entry["frequencies"]] == ["BCCWJ"]
    assert len(client.asked) <= 10
    client.asked.clear()
    assert rank(client, "手") == RANK["手"] and client.asked == ["手"]


def test_yomitan_without_frequencies_is_asked_nothing_more():
    client = Browser({})
    client.term_entries("人")
    assert client.asked == ["人"]


def test_yomitan_that_stops_answering_meanwhile_still_gives_the_word():
    class Closing(Browser):
        def _post(self, path, body=None):
            if self.asked:
                raise YomitanError("closed")
            return super()._post(path, body)
    client = Closing({"Innocent Corpus": COUNT})
    assert rank(client, "蛍") == COUNT["蛍"]          # not known to be a count: as given
