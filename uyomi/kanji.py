"""Readings of the kanji of the word shown (KANJIDIC through the dictionary), with the reading used in this word.

Splitting the word's reading between its kanji (食べ物 たべもの → 食 た, 物 もの) is done by trying
the on / kun readings of each kanji, with the sound changes of compound words: voicing
(人々 ひとびと), doubled consonant (学校 がっこう). A reading specific to the whole word (今年 ことし) is not
split: it is shown as such.
"""
from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Optional

from .i18n import tr
from .textutil import is_kanji, to_hiragana

MAX_ON = 3        # on readings shown per kanji
MAX_KUN = 3       # kun readings shown per kanji (one per stem)
MAX_MEANINGS = 2
REPEAT = "々"
NOT_OWN = "々ヵヶ"   # marks and small ヶ: not kanji to explain

_VOICED = dict(zip("かきくけこさしすせそたちつてとはひふへほ", "がぎぐげござじずぜぞだぢづでどばびぶべぼ"))
_SEMI = dict(zip("はひふへほ", "ぱぴぷぺぽ"))
_EXTRA = {"ち": "じ", "つ": "ず"}   # 鼻血 はなぢ / はなじ


@dataclass
class Reading:
    text: str        # as in KANJIDIC: "ショク" or "た.べる"
    kind: str        # "on" or "kun"
    base: str        # in hiragana, without okurigana: しょく, た

    @property
    def okurigana(self) -> str:
        return self.text.split(".", 1)[1] if "." in self.text else ""

    @property
    def full(self) -> str:
        return self.text.replace(".", "")

    def same(self, other: Optional["Reading"]) -> bool:
        """Same reading, whatever the split of the okurigana (と.り and とり)."""
        return other is not None and self.kind == other.kind and self.full == other.full


def readings_of(entry: dict) -> list[Reading]:
    """Usable readings of a KANJIDIC entry (affix forms "-び", "なま-" are left out)."""
    out = [Reading(r, "on", to_hiragana(r)) for r in entry.get("onyomi") or [] if r]
    for r in entry.get("kunyomi") or []:
        if r and not r.startswith("-") and not r.endswith("-"):
            out.append(Reading(r, "kun", r.split(".", 1)[0]))
    return out


def sound_variants(base: str) -> list[str]:
    """The reading and its forms in a compound word (voicing, doubled consonant)."""
    found = [base]
    if base and base[0] in _VOICED:
        found.append(_VOICED[base[0]] + base[1:])
        if base[0] in _SEMI:
            found.append(_SEMI[base[0]] + base[1:])
    if base and base[0] in _EXTRA:
        found.append(_EXTRA[base[0]] + base[1:])
    for v in list(found):
        if len(v) > 1 and v[-1] in "くきちつ":
            found.append(v[:-1] + "っ")
    return found


def _split_run(chars: str, seg: str, entries: dict[str, dict], after: str) -> Optional[list[tuple]]:
    """Splits the reading `seg` of a run of kanji, one (reading, kana) per kanji
    (None: impossible; no reading for 々)."""
    if not chars:
        return [] if not seg else None
    ch = chars[0]
    options = readings_of(entries.get(ch) or {})
    if ch in "ヵヶ":  # 一ヶ月 いっかげつ, 三ヶ所 さんかしょ
        options = [Reading("か", "on", "か"), Reading("こ", "on", "こ")]
    if ch == REPEAT:
        return None  # handled by the caller (same reading as the previous kanji)
    last = len(chars) == 1
    # okurigana of the word (食べる → "べる"): the kun reading that announces it comes first, then the readings
    # without okurigana (来 "き" in 出来る rather than "き.たす")
    def rank(r: Reading) -> tuple[int, int]:
        if last and r.okurigana and after.startswith(r.okurigana):
            return 0, -len(r.base)
        return (1 if not r.okurigana else 2), -len(r.base)
    options.sort(key=rank)
    for r in options:
        for v in sound_variants(r.base):
            if v and seg.startswith(v):
                rest_chars = chars[1:]
                rest_seg = seg[len(v):]
                repeat = []
                while rest_chars[:1] == REPEAT:  # 々: the reading of the previous kanji, often voiced
                    hit = next((w for w in sound_variants(r.base) if w and rest_seg.startswith(w)), None)
                    if hit is None:
                        break
                    repeat.append((None, hit))
                    rest_chars, rest_seg = rest_chars[1:], rest_seg[len(hit):]
                rest = _split_run(rest_chars, rest_seg, entries, after)
                if rest is not None:
                    return [(r, v)] + repeat + rest
    return None


@dataclass
class Split:
    used: dict[str, Reading]                 # kanji -> reading used in this word
    whole: list[tuple[str, str]]             # runs of kanji read as a whole: (今年, ことし)


def _match(term: str, reading: str, entries: dict[str, dict]) -> list[tuple[str, Optional[str], Optional[list]]]:
    """The word cut into runs of kanji and runs of kana: (text, its part of the reading, its reading per kanji)."""
    runs: list[tuple[bool, str]] = []
    for c in term:
        kanji = is_kanji(c) or c == REPEAT
        if runs and runs[-1][0] == kanji:
            runs[-1] = (kanji, runs[-1][1] + c)
        else:
            runs.append((kanji, c))

    def walk(k: int, pos: int, strict: bool) -> Optional[list]:
        if k == len(runs):
            return [] if pos == len(reading) else None
        kanji, text = runs[k]
        if not kanji:
            t = to_hiragana(text)
            if not reading.startswith(t, pos):
                return None
            rest = walk(k + 1, pos + len(t), strict)
            return None if rest is None else [(text, None, None)] + rest
        after = to_hiragana(runs[k + 1][1]) if k + 1 < len(runs) else ""
        for end in range(pos + 1, len(reading) + 1):
            seg = reading[pos:end]
            parts = _split_run(text, seg, entries, after)
            if strict and parts is None:
                continue
            rest = walk(k + 1, end, strict)
            if rest is not None:
                return [(text, seg, parts)] + rest
        return None

    return ((walk(0, 0, True) or walk(0, 0, False)) if reading and reading != term else None) or []


def split_reading(term: str, reading: str, entries: dict[str, dict]) -> Split:
    """Gives each kanji of `term` the reading it has in this word."""
    used: dict[str, Reading] = {}
    whole: list[tuple[str, str]] = []
    for text, seg, parts in _match(term, to_hiragana(reading or ""), entries):
        if seg is None:
            continue
        if parts is None:
            whole.append((text, seg))
            continue
        for ch, (r, _kana) in zip(text, parts):
            if r is not None and ch not in NOT_OWN:
                used.setdefault(ch, r)
    return Split(used, whole)


def furigana(term: str, reading: str, entries: dict[str, dict]) -> list[tuple[str, str]]:
    """The word in pieces, each with the reading to write above it ("" above kana): 食べ物 -> (食, た) (べ, "") (物, もの).
    Kanji whose own readings are not known (`entries`), or that are read as a whole (今年 ことし), stay together."""
    if not reading or reading == term:
        return [(term, "")]
    kana, out = to_hiragana(reading), []
    shown = reading if len(reading) == len(kana) else kana   # as the dictionary writes it, katakana included
    at = 0
    for text, seg, parts in _match(term, kana, entries):
        if seg is None:
            out.append((text, ""))
            at += len(to_hiragana(text))
            continue
        for piece, size in ([(text, len(seg))] if parts is None else [(c, len(k)) for c, (_r, k) in zip(text, parts)]):
            out.append((piece, shown[at:at + size]))
            at += size
    return out or [(term, reading)]


def main_readings(entry: dict, used: Optional[Reading] = None) -> list[Reading]:
    """Main readings: a few on, then one kun per stem; the word's reading is always kept."""
    on: list[Reading] = []
    kun: list[Reading] = []
    for r in readings_of(entry):
        if r.kind == "on":
            if len(on) < MAX_ON:
                on.append(r)
            continue
        if len(kun) < MAX_KUN and not any(
                k.base == r.base or k.full.startswith(r.full) or r.full.startswith(k.full) for k in kun):
            kun.append(r)
    out = on + kun
    if used is not None and not any(r.same(used) for r in out):
        out.append(used)
    return out


# ---------------------------------------------------------------- HTML (card)
CSS = """
.kc { font-size: 34px; font-weight: 600; color: #FFF4E6; }
.kmean { font-size: 13.5px; font-weight: 600; color: #FFF4E6; }
.kread { font-size: 12.5px; color: #B8AA9D; }
.kok { color: #A3958A; }
.kuse { color: #F27E67; font-weight: 600; }
.kwhole { font-size: 11.5px; color: #A3958A; }
"""
KANJI_PX, KANA_PX = 42, 32   # characters of the opened word (card.CSS: .hwo, .hwk)
WIDEST_OPEN = 240            # an opened word wider than this would be cut: it stays whole, its kanji go under it
CELL_PAD = 6                 # on each side of a kanji
PER_ROW = 3                  # kanji side by side under a long word
TILE_LINE = "rgba(224,83,58,0.45)"


def _reading_html(r: Reading, used: bool) -> str:
    stem, _, oku = r.text.partition(".")
    body = html.escape(stem) + (f"<span class='kok'>{html.escape(oku)}</span>" if oku else "")
    return f"<span class='kuse'>{body}</span>" if used else body


def is_own_kanji(c: str) -> bool:
    """Kanji that has its own readings (neither 々 nor the ヶ of 一ヶ月)."""
    return is_kanji(c) and c not in NOT_OWN


def kanji_chars(term: str) -> list[str]:
    return list(dict.fromkeys(c for c in term if is_own_kanji(c)))


def _explained(ch: str, entry: Optional[dict], used: Optional[Reading]) -> tuple[str, str]:
    """Meaning and readings of a kanji, under it (the word's reading in orange)."""
    if not entry:
        return "", ""
    meaning = html.escape(", ".join((entry.get("definitions") or [])[:MAX_MEANINGS]))
    readings = " ·&nbsp;".join(_reading_html(r, r.same(used)) for r in main_readings(entry, used))
    return f"<span class='kmean'>{meaning}</span>", f"<span class='kread'>{readings}</span>"


def _whole_html(split: Split) -> str:
    return "".join(f"<div class='kwhole'>{html.escape(t)} → {html.escape(s)}"
                   f" · {html.escape(tr('reading of the whole word'))}</div>" for t, s in split.whole)


def word_cells(term: str) -> list[str]:
    """The word cut after each kanji and the kana that follow it: 取り扱い -> 取り, 扱い; お茶 stays whole."""
    cells: list[str] = []
    for c in term:
        if not cells or (is_own_kanji(c) and any(is_own_kanji(x) for x in cells[-1])):
            cells.append("")
        cells[-1] += c
    return cells


def can_open(term: str) -> bool:
    cells = word_cells(term)
    return (sum(KANJI_PX if is_kanji(c) else KANA_PX for c in term) + 2 * CELL_PAD * len(cells)) <= WIDEST_OPEN


def opened_rows(term: str, reading: str, entries: dict[str, dict], characters: list[str], right: str,
                room: int) -> str:
    """Rows of the opened word: its characters (`characters`: the HTML of each) spread out, each kanji above its
    meaning and its readings. `right`: cell of the buttons; `room`: kept above the word for its reading."""
    split, cells, at = split_reading(term, reading, entries), word_cells(term), 0
    rows = ["", "", ""]
    align = "center" if len(cells) > 1 else "left"   # a single kanji: in line with the text below it
    pad = f"padding-left:{CELL_PAD if len(cells) > 1 else 0}px; padding-right:{CELL_PAD}px;"
    for cell in cells:
        ch = next((c for c in cell if is_own_kanji(c)), "")
        body = "".join(characters[at:at + len(cell)])
        at += len(cell)
        meaning, readings = _explained(ch, entries.get(ch), split.used.get(ch))
        rows[0] += f"<td align='{align}' valign='bottom' style='{pad} padding-top:{room}px;'><nobr>{body}</nobr></td>"
        rows[1] += f"<td align='{align}' valign='top' style='{pad}'>{meaning}</td>"
        rows[2] += f"<td align='{align}' valign='top' style='{pad}'>{readings}</td>"
    whole = _whole_html(split)
    return (f"<tr>{rows[0]}{right}</tr><tr>{rows[1]}<td></td></tr><tr>{rows[2]}<td></td></tr>"
            + (f"<tr><td colspan='{len(cells) + 1}' style='{pad} padding-top:3px;'>{whole}</td></tr>" if whole else ""))


def section_html(term: str, reading: str, entries: dict[str, dict]) -> str:
    """The kanji of a long word, under it: side by side, each with its meaning and its readings."""
    chars = [c for c in kanji_chars(term) if entries.get(c)]
    if not chars:
        return ""
    split, rows = split_reading(term, reading, entries), []
    for start in range(0, len(chars), PER_ROW):
        row = ""
        for i, ch in enumerate(chars[start:start + PER_ROW]):
            meaning, readings = _explained(ch, entries[ch], split.used.get(ch))
            line = f"border-left:1px solid {TILE_LINE};" if i else ""
            row += (f"<td width='{100 // PER_ROW}%' align='center' valign='top' style='{line} padding-left:6px; "
                    f"padding-right:6px; padding-bottom:4px;'><span class='kc'>{html.escape(ch)}</span><br>"
                    f"{meaning}<br>{readings}</td>")
        if start:
            rows.append("<tr><td style='font-size:6px;'>&nbsp;</td></tr>")
        rows.append(f"<tr>{row}</tr>")
    whole = _whole_html(split)
    if whole:
        rows.append(f"<tr><td colspan='{PER_ROW}'>{whole}</td></tr>")
    return ("<table width='100%' cellspacing='0' cellpadding='0' style='margin-top:6px; margin-bottom:3px;'>"
            + "".join(rows) + "</table>")
