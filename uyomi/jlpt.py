"""Estimated JLPT level of a word (lists by Jonathan Waller, see data/jlpt/SOURCE.md).

Matched by JMdict entry number (given by Yomitan), otherwise by written form + reading,
otherwise by written form alone (see entry_level). A word in several lists gets the easiest level.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .runtime import resources
from .yomitan import frequency_rank

DATA_DIR = resources() / "data" / "jlpt"
COMMON_RANK = 10_000   # frequency rank up to which a reading is in common use


class JlptIndex:
    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.by_seq: dict[int, int] = {}
        self.by_pair: dict[tuple[str, str], int] = {}
        self.by_term: dict[str, int] = {}
        for level in (5, 4, 3, 2, 1):  # from easiest to hardest: setdefault keeps the easiest
            path = data_dir / f"n{level}.csv"
            if not path.exists():
                continue
            with open(path, encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    kana = (row.get("kana") or "").strip()
                    kanji = (row.get("kanji") or "").strip()
                    seq = (row.get("jmdict_seq") or "").strip()
                    if seq.isdigit():
                        self.by_seq.setdefault(int(seq), level)
                    term = kanji or kana
                    if term:
                        self.by_pair.setdefault((term, kana), level)
                        self.by_term.setdefault(term, level)

    def __len__(self) -> int:
        return len(self.by_pair)

    def level(self, term: str, reading: str = "", sequences: tuple[int, ...] = ()) -> Optional[int]:
        """5 for N5 (the easiest) … 1 for N1; None if the word is in no list."""
        lvl = self._listed(term, reading, sequences)
        return lvl if lvl is not None else self.by_term.get(term)

    def _listed(self, term: str, reading: str, sequences: tuple[int, ...]) -> Optional[int]:
        found = [self.by_seq[s] for s in sequences if s in self.by_seq]
        return max(found) if found else self.by_pair.get((term, reading or term))

    def entry_level(self, entry: dict) -> Optional[int]:
        """Level of an entry returned by the Yomitan API. The lists may give its written form with another reading only.
        Either that reading is a slip of theirs (空間 あきま), and the usual one (くうかん) gets the level; or the entry is
        a rarer word written the same (人気 ひとけ is not the N3 of にんき), and it has none. The frequency of the
        reading tells them apart, or, if no frequency dictionary knows it, the score of the entry (0: not common)."""
        hw = (entry.get("headwords") or [{}])[0]
        seqs: list[int] = []
        for d in entry.get("definitions", []):
            for s in d.get("sequences") or []:
                if isinstance(s, int) and s > 0 and s not in seqs:
                    seqs.append(s)
        term, reading, sequences = hw.get("term", ""), hw.get("reading", ""), tuple(seqs)
        if reading and reading != term and self._listed(term, reading, sequences) is None:
            rank, _ = frequency_rank(entry)
            if not (rank <= COMMON_RANK if rank is not None else (entry.get("score") or 0) > 0):
                return None
        return self.level(term, reading, sequences)


@lru_cache(maxsize=1)
def default_index() -> JlptIndex:
    return JlptIndex()
