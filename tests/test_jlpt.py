"""JLPT level: matching by JMdict number, written form/reading, and badge on the card."""
from uyomi.card import card_html
from uyomi.jlpt import DATA_DIR, JlptIndex

HEADER = "jmdict_seq,kana,kanji,waller_definition\n"


def make_index(tmp_path) -> JlptIndex:
    (tmp_path / "n5.csv").write_text(HEADER + "1358280,たべる,食べる,to eat\n1584640,あさって,,day after tomorrow\n",
                                     encoding="utf-8")
    (tmp_path / "n3.csv").write_text(HEADER + "1358280,たべる,食べる,to eat (doublon)\n"
                                     "1000001,ちゃ,茶,tea\n", encoding="utf-8")
    (tmp_path / "n1.csv").write_text(HEADER + '1000002,ああ,嗚呼,"Ah!, Oh!"\n', encoding="utf-8")
    return JlptIndex(tmp_path)


def test_levels_by_sequence_pair_and_term(tmp_path):
    idx = make_index(tmp_path)
    assert idx.level("食べる", "たべる") == 5            # N5/N3 duplicate: the easiest
    assert idx.level("あさって", "あさって") == 5          # word without kanji
    assert idx.level("whatever", "", (1000001,)) == 3   # the JMdict number wins
    assert idx.level("茶") == 3                          # written form only
    assert idx.level("嗚呼", "ああ") == 1
    assert idx.level("似顔絵", "にがおえ") is None


def test_entry_level_uses_yomitan_sequences(tmp_path):
    idx = make_index(tmp_path)
    entry = {"headwords": [{"term": "x", "reading": "y"}], "definitions": [{"sequences": [1000002]}]}
    assert idx.entry_level(entry) == 1


def test_a_rarer_word_written_the_same_has_no_level(tmp_path):
    (tmp_path / "n3.csv").write_text(HEADER + "1367010,にんき,人気,popularity\n", encoding="utf-8")
    (tmp_path / "n1.csv").write_text(HEADER + "1676080,あきま,空間,vacancy\n", encoding="utf-8")
    idx = JlptIndex(tmp_path)

    def level(term, reading, seq, rank=None, score=0):
        return idx.entry_level({"headwords": [{"term": term, "reading": reading}], "score": score,
                                "definitions": [{"sequences": [seq]}],
                                "frequencies": [{"dictionary": "BCCWJ", "frequency": rank}] if rank else []})
    assert level("人気", "にんき", 1367010, 1200) == 3
    assert level("人気", "ひとけ", 1367000, 36000) is None and level("人気", "ひとけ", 1367000) is None
    # the list gives a wrong reading for this word: the usual one gets the level
    assert level("空間", "くうかん", 1245450, 1353) == 1 and level("空間", "くうかん", 1245450, score=200) == 1
    assert level("人気", "", 0) == 3 and level("人気", "人気", 0) == 3   # reading not known


def test_badge_on_card_before_frequency(tmp_path):
    idx = make_index(tmp_path)
    entry = {"headwords": [{"term": "食べる", "reading": "たべる", "tags": [{"name": "news13k"}]}],
             "frequencies": [{"dictionary": "BCCWJ", "frequency": 199}],
             "definitions": [{"dictionary": "Jitendex.org", "sequences": [1358280], "entries": ["to eat"]}]}
    h = card_html([entry], jlpt=idx, frequency_details=True)
    assert h.index("JLPT&nbsp;N5") < h.index("news13k") < h.index("BCCWJ&nbsp;<b>199</b>")
    none = dict(entry, headwords=[{"term": "似顔絵", "reading": "にがおえ"}],
                definitions=[{"dictionary": "Jitendex.org", "sequences": [1314620], "entries": ["portrait"]}])
    assert "JLPT" not in card_html([none], jlpt=idx, frequency_details=True)


def test_one_simple_badge_says_how_common_the_word_is(tmp_path):
    from uyomi.card import commonness
    idx = make_index(tmp_path)
    entry = {"headwords": [{"term": "食べる", "reading": "たべる", "tags": [{"name": "news13k"}]}],
             "frequencies": [{"dictionary": "BCCWJ", "frequency": 199}],
             "definitions": [{"dictionary": "Jitendex.org", "sequences": [1358280], "entries": ["to eat"]}]}
    h = card_html([entry], jlpt=idx)
    assert "très courant" in h and "JLPT" not in h and "news13k" not in h and "BCCWJ" not in h
    assert [commonness(r) for r in (199, 5000, 20000, 90000)] == [0, 1, 2, 3]
    assert commonness(None, jlpt_level=3) == 1 and commonness(None, news=True) == 1
    assert commonness(None) is None   # nothing known: no badge


def test_bundled_lists_are_present():
    assert all((DATA_DIR / f"n{n}.csv").exists() for n in range(1, 6))
    assert len(JlptIndex()) > 8000
