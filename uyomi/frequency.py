"""What the numbers of a frequency dictionary are: ranks (1: the most common word) or numbers of occurrences.

The index.json of a dictionary may say which ("frequencyMode"), but many do not, BCCWJ to begin with, and Yomitan's
API never does. Very common words are then compared with uncommon ones: their numbers are the smaller ones in a
list of ranks, the larger ones in a count. Taken for a rank, the count of a word met twice would make it the second
most common word of all."""
from __future__ import annotations

from typing import Iterable, Mapping

RANKS, COUNTS = "rank-based", "occurrence-based"   # as in index.json
LEVELS = "levels"                                  # neither: JLPT levels, stars…
COMMON = ("人", "今", "時間", "言う", "見る", "行く", "思う", "自分", "前", "手")
UNCOMMON = ("蛍", "暁", "匙", "錨", "狼煙", "蝋燭", "鍬", "梟", "簪", "囲炉裏")
MIN_WORDS = 3      # words of each list the dictionary must know for the comparison to mean something
MAX_LEVEL = 20     # no number above this, even for uncommon words: levels


def guess_mode(numbers: Mapping[str, Iterable[float]]) -> str:
    """RANKS, COUNTS or LEVELS, from the numbers a dictionary gives to the words of COMMON and UNCOMMON (several
    for a word: one per reading). RANKS, the usual case, when it knows too few of them."""
    common, uncommon = ([(min(n), max(n)) for n in (list(numbers.get(w) or ()) for w in words) if n]
                        for words in (COMMON, UNCOMMON))
    if len(common) >= MIN_WORDS and max(high for _, high in common + uncommon) <= MAX_LEVEL:
        return LEVELS                 # (a JLPT list knows few uncommon words, or none)
    if len(common) < MIN_WORDS or len(uncommon) < MIN_WORDS:
        return RANKS
    # lowest and highest number of each word: a rare reading (女 おみな) has a large rank, and a small count
    larger = sum((u > c) - (u < c) for c_ in common for u_ in uncommon for c, u in zip(c_, u_))
    return COUNTS if larger < 0 else RANKS
