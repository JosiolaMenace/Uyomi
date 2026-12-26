"""Short card (HTML for QTextDocument) from the entries returned by the dictionary.

Order, from most to least important:
  1. word, reading, estimated JLPT level and frequency (BCCWJ rank, "news" tag)
  2. English translation (a few meanings)
  3. an example sentence and its translation
  4. meanings in a second language (one line, optional)
  5. other possible words (a discreet line)
"""
from __future__ import annotations

import html
import re
from typing import Optional

from .i18n import N_, current_language, tr
from .jlpt import JlptIndex, default_index
from .kanji import is_own_kanji, section_html
from .yomitan import Example, Sense, extract_senses, frequency_rank, inflection_rules, word_tags

MAX_SENSES = 3          # English meanings shown
MAX_GLOSSES = 3         # translations per sense
MAX_SECOND = 3          # translations in the second language
MAX_ALTERNATIVES = 2    # other possible words
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"
# Language of a dictionary from its name ("JMdict (French)"): automatic choice of the second language
# (the interface's) and label of its line on the card ("FR")
LANGUAGE_DICTS = {code: re.compile(pattern, re.I) for code, pattern in {
    "fr": r"french|français|francais|\(fr\)", "de": r"german|deutsch|\(de\)", "es": r"spanish|español|espanol|\(es\)",
    "it": r"italian|italiano|\(it\)", "pt": r"portuguese|português|portugues|\(pt\)", "nl": r"dutch|nederlands|\(nl\)",
    "ru": r"russian|русский|\(ru\)", "sv": r"swedish|svenska|\(sv\)", "hu": r"hungarian|magyar|\(hu\)",
    "sl": r"slovenian|slovene|slovenščina|\(sl\)",
}.items()}


# Conjugation rules found by the deinflection (Yomitan's names), shown briefly on the card: 読んだ ← past
INFLECTION_LABELS = {
    "-た": N_("past"), "negative": N_("negative"), "volitional": N_("volitional"),
    "volitional slang": N_("volitional (casual)"), "-まい": N_("negative volitional"),
    "-ます": N_("polite"), "-て": N_("te-form"), "-ば": N_("conditional (-ba)"),
    "-ゃ": N_("conditional (casual)"), "-たら": N_("conditional (-tara)"), "-たり": N_("listing (-tari)"),
    "-たい": N_("wanting to"), "-そう": N_("looks like"), "-すぎる": N_("too much"), "-過ぎる": N_("too much"),
    "potential": N_("potential"), "passive": N_("passive"), "potential or passive": N_("potential or passive"),
    "causative": N_("causative"), "short causative": N_("causative (short)"), "imperative": N_("imperative"),
    "imperative negative slang": N_("negative imperative (casual)"), "-なさい": N_("polite command"),
    "continuative": N_("stem"), "-ちゃう": N_("completed (casual)"), "-ちまう": N_("completed (casual)"),
    "-しまう": N_("completed"), "-ちゃ": N_("-te wa (casual)"), "-おく": N_("done in advance"),
    "-いる": N_("ongoing"), "-ず": N_("without"), "-ぬ": N_("negative (literary)"), "-ん": N_("negative (casual)"),
    "-ざる": N_("negative (literary)"), "-ねば": N_("negative conditional"), "-んばかり": N_("as if about to"),
    "-んとする": N_("about to"), "-む": N_("volitional (archaic)"), "-く": N_("adverb"), "-さ": N_("noun (-sa)"),
    "-げ": N_("seeming"), "-がる": N_("showing signs of"), "-やがる": N_("contemptuous"),
    "-やしない": N_("emphatic negative"), "-やしません": N_("emphatic negative"), "-え": N_("casual pronunciation"),
    "n-slang": N_("casual"), "kansai-ben": N_("Kansai dialect"), "-き": N_("attributive (archaic)"),
    "-ふ": N_("archaic"),
}


def inflection_text(rules: list[str]) -> str:
    """"past · negative": the rules from the dictionary form to the form read, each named once in a row."""
    out: list[str] = []
    for name in rules:
        label = tr(INFLECTION_LABELS[name]) if name in INFLECTION_LABELS else name
        if not out or out[-1] != label:
            out.append(label)
    return " · ".join(out)


def dictionary_language(name: str) -> str:
    """Language code of a dictionary from its name ("fr"), empty if unknown."""
    return next((code for code, pattern in LANGUAGE_DICTS.items() if pattern.search(name or "")), "")


JLPT_COLOR = "#7B4FC9"

CSS = """
.hw { font-size: 22px; font-weight: 600; color: #FFFFFF; }
.rd { font-size: 15px; color: #9CC7FF; }
.uk { font-size: 11.5px; color: #6FD1C1; }
.infl { font-size: 12px; color: #9A9A9A; }
.num { color: #8A8A8A; }
.sense { font-size: 14px; color: #ECECEC; }
.more { font-size: 11px; color: #8A8A8A; }
.exjp { font-size: 15px; color: #E6E6E6; }
.kw { color: #7FD38A; }
.exen { font-size: 12px; color: #A8A8A8; }
.fr { font-size: 12.5px; color: #A8A8A8; }
.lbl { font-size: 10.5px; color: #7A7A7A; }
.alt { font-size: 11.5px; color: #8A8A8A; }
.err { font-size: 13px; color: #FF9C8A; }
.ankiok { font-size: 12px; color: #7FD38A; }
.ankiwarn { font-size: 12px; color: #E8C26A; }
"""


# Light theme: each text color of the card (made for a dark background) and its equivalent readable on a
# light background. Texts on a colored background (badges) use #FEFEFE, absent here: they stay light
# in both themes. The ▶ ＋ ↗ buttons are images (icon_button), the same in both themes.
LIGHT_TEXT = {
    "#FFFFFF": "#1A1A1A", "#ECECEC": "#222222", "#E6E6E6": "#2A2A2A", "#C9C9C9": "#3A3A3A",
    "#9CC7FF": "#1F5FBF", "#6FD1C1": "#13756A", "#A9B6C8": "#44556B", "#A8A8A8": "#5A5A5A",
    "#9A9A9A": "#666666", "#8A8A8A": "#6B6B6B", "#7A7A7A": "#707070", "#5E5E5E": "#A3A3A3", "#7FD38A": "#1E7B34",
    "#FF9C8A": "#B3261E", "#E8C26A": "#8A5A00",
    "#A3ADBA": "#5F6977", "#5FC77A": "#1F7A38", "#62A8F7": "#1C62C4", "#B98AF5": "#7A3FC8", "#F2B544": "#955F00",
}
_STYLE_PX = re.compile(r"((?:font-size|margin-top|margin-bottom|padding-left|padding-right):\s*)([\d.]+)px")
_CELL_WIDTH = re.compile(r"(<td\b[^>]*? width=')(\d+)(')")
_ICON_TAG = re.compile(r"<img src='icon:[^>]*>")
_ICON_SIZE = re.compile(r"((?:width|height)=')([\d.]+)'")
_TEXT_COLOR = re.compile(r"(?<![\w-])(color:\s*)(#[0-9A-Fa-f]{6})")


def styled_card(card: str, scale: float = 1.0, theme: str = "dark") -> str:
    """Card at the size (`scale`: 1.15 = 115 %) and theme ("dark", "light") chosen in the settings:
    every size in pixels is multiplied, and in the light theme the text colors are replaced."""
    if scale != 1.0:
        card = _STYLE_PX.sub(lambda m: f"{m.group(1)}{float(m.group(2)) * scale:g}px", card)
        card = _CELL_WIDTH.sub(lambda m: f"{m.group(1)}{round(int(m.group(2)) * scale)}{m.group(3)}", card)
        card = _ICON_TAG.sub(lambda t: _ICON_SIZE.sub(   # buttons: in whole pixels, drawn sharp at this size
            lambda m: f"{m.group(1)}{icon_size(scale)}'", t.group(0)), card)
    if theme == "light":
        card = _TEXT_COLOR.sub(lambda m: m.group(1) + LIGHT_TEXT.get(m.group(2).upper(), m.group(2)), card)
    return card


def short_dict(name: str) -> str:
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", name or "").strip()


# One simple measure of how common a word is, instead of a JLPT level, a newspaper tag and a frequency dictionary's
# rank side by side. From the rank (BCCWJ: 1 = the most frequent word of written Japanese), else from the JLPT
# level or the newspaper tag when no frequency dictionary knows the word.
COMMONNESS = ((2000, N_("very common"), "#2E7D32"),     # rank up to…
              (8000, N_("common"), "#3E7C3A"),
              (25000, N_("uncommon"), "#9A6B00"),
              (None, N_("rare"), "#5A5A5A"))
JLPT_COMMONNESS = {5: 0, 4: 0, 3: 1, 2: 1, 1: 2}   # JLPT level -> line of COMMONNESS


def commonness(rank: Optional[int], jlpt_level: Optional[int] = None, news: bool = False) -> Optional[int]:
    """Line of COMMONNESS for a word (0: very common … 3: rare), None when nothing is known about it."""
    if rank is not None:
        return next(i for i, (limit, _label, _color) in enumerate(COMMONNESS) if limit is None or rank <= limit)
    if jlpt_level in JLPT_COMMONNESS:
        return JLPT_COMMONNESS[jlpt_level]
    return 1 if news else None


# Rarity from 1 to 10 (setting): a gem that fills up, in the colors games give to rarity. The limits of COMMONNESS are
# among these: very common 1 to 3, common 4 and 5, uncommon 6 and 7, rare 8 to 10.
RARITY_RANKS = (500, 1000, 2000, 4000, 8000, 15000, 25000, 50000, 100000)   # rank up to which a word is 1, 2, 3…
RARITY_MAX = len(RARITY_RANKS) + 1
JLPT_RARITY = {5: 2, 4: 3, 3: 4, 2: 5, 1: 6}   # word that no frequency dictionary knows
RARITY_COLORS = ("#A3ADBA", "#5FC77A", "#62A8F7", "#B98AF5", "#F2B544")   # two levels each: gray … gold


def rarity(rank: Optional[int], jlpt_level: Optional[int] = None, news: bool = False) -> Optional[int]:
    """How rare a word is, from 1 (among the most common) to RARITY_MAX, None when nothing is known about it."""
    if rank is not None:
        return 1 + sum(rank > limit for limit in RARITY_RANKS)
    return JLPT_RARITY.get(jlpt_level, 5 if news else None)


def rarity_color(level: int, theme: str = "dark") -> str:
    color = RARITY_COLORS[(level - 1) // 2]
    return LIGHT_TEXT[color] if theme == "light" else color


def rarity_html(level: int) -> str:
    """The gem, filled up to this level, and the number: a cell each, so that they stay side by side, level with one
    another, and leave the height of the badges alone."""
    return (f"<td valign='middle' style='padding-left:4px;'>{icon_image(f'{GEM}{level}', '◆')}</td>"
            f"<td valign='middle' style='padding-left:3px; padding-right:3px;'><nobr><span style='"
            f"color:{rarity_color(level)}; font-size:13px; font-weight:600;'>{level}</span>"
            f"<span class='lbl'>/{RARITY_MAX}</span></nobr></td>")


def rank_color(rank: int) -> str:
    """The rank itself (advanced setting) in the color of the badge that would sum it up."""
    return COMMONNESS[commonness(rank)][2]


def _badge(text: str, color: str) -> str:
    return (f"<span style='background-color:{color}; color:#FEFEFE; font-size:11px; font-weight:600;'>"
            f"&nbsp;{html.escape(text)}&nbsp;</span>")


def _gloss_line(s: Sense) -> str:
    g = s.glosses[:MAX_GLOSSES]
    text = "; ".join(g) + ("; …" if len(s.glosses) > MAX_GLOSSES else "")
    return html.escape(text)


def _second_test(backup_dict: str):
    """Recognizes the second-language dictionary: the chosen one, or (empty) a dictionary in the language of
    the interface when it is not English; "none": none."""
    if backup_dict == "none":
        return lambda name: False
    if backup_dict:
        return lambda name: name == backup_dict
    lang = current_language()
    return lambda name: lang != "en" and dictionary_language(name) == lang


def split_dictionaries(entry: dict, main_dict: str = "", backup_dict: str = "") -> tuple[list[Sense], list[Sense]]:
    """Meanings from the main dictionary (English) and from the second-language dictionary (optional line).

    `main_dict` / `backup_dict`: names chosen in the settings (without version: "Jitendex.org"). Empty:
    automatic choice (the first dictionary in Yomitan's order; for the second language, a dictionary in the
    interface's language); "none" for the second language: no line. A chosen dictionary that does not have
    this word gives way to the automatic choice (main meanings) or to nothing (second language)."""
    defs = [(short_dict(d.get("dictionary", "")), d) for d in entry.get("definitions", [])]
    is_backup = _second_test(backup_dict)
    backup = [s for name, d in defs if is_backup(name) for s in extract_senses(d.get("entries", []))]
    names = [name for name, _ in defs if not is_backup(name)]
    main_name = main_dict if main_dict in names else (names[0] if names else None)
    main = [s for name, d in defs if name == main_name for s in extract_senses(d.get("entries", []))]
    return main, backup


def dictionary_names(entries: list[dict]) -> list[str]:
    """Names (without version) of the dictionaries present in lookup results, in their order."""
    return list(dict.fromkeys(short_dict(d.get("dictionary", "")) for e in entries or []
                              for d in e.get("definitions", []) if d.get("dictionary")))


def first_example(senses: list[Sense]) -> Optional[Example]:
    for s in senses:
        if s.examples:
            return s.examples[0]
    return None


ADD_LINK = "anki:add"
OPEN_LINK = "anki:open"
KANJI_LINK = "kanji:toggle"
ALT_LINK = "alt:"   # "alt:3": show entry number 3 instead (another match of the text)
AUDIO_LINK = "audio:play"   # ▶: listen to the word's pronunciation (JapanesePod101)


# Card buttons: images, drawn by the card's window (overlay.card_icon) in the center of their
# frame. A font symbol (▶ ＋ ↗) does not fall in the middle of its frame, nor at the same place on Windows and
# on a Mac (different fonts).
ICON_SCHEME = "icon:"
ICON_NAMES = ("play", "add", "open", "done", "busy")   # ▶ ＋ ↗ in a frame; ✓ and … without a frame
GEM = "gem"    # "gem7": rarity 7 out of 10, a gem filled up to there (rarity_html)
ICON_PX = 22   # side of a button at a text size of 100 %


def icon_size(scale: float = 1.0) -> int:
    """Side of a button, in whole pixels, at this text size (setting)."""
    return max(1, round(ICON_PX * scale))


def icon_image(name: str, alt: str) -> str:
    """Image `name` (ICON_NAMES, or a gem), centered on the text line; `alt`: the symbol it draws."""
    return (f"<img src='{ICON_SCHEME}{name}' alt='{alt}' width='{ICON_PX}' height='{ICON_PX}' "
            "style='vertical-align: middle;'>")


def icon_button(link: str, name: str, alt: str) -> str:
    """Button `name` (ICON_NAMES) that opens the link `link`."""
    return f"<a href='{link}' style='text-decoration:none;'>{icon_image(name, alt)}</a>"


def audio_button() -> str:
    """▶ button left of ＋ / ✓: listen to the word's pronunciation."""
    return icon_button(AUDIO_LINK, "play", "▶")


def headword_html(term: str, links: bool) -> str:
    """The word, each kanji being a link that opens / closes the readings section."""
    if not links:
        return html.escape(term)
    out = []
    for c in term:
        if is_own_kanji(c):
            out.append(f"<a href='{KANJI_LINK}' style='text-decoration:none; color:#FFFFFF;'>{html.escape(c)}</a>")
        else:
            out.append(html.escape(c))
    return "".join(out)


def open_button() -> str:
    """↗ button left of ＋ / ✓: opens in Anki the card that already contains the word."""
    return icon_button(OPEN_LINK, "open", "↗")


def anki_button(status: Optional[str], forceable: bool = False) -> str:
    """Button at the top right of the card: ＋ (add), … (in progress) or ✓ (already in Anki)."""
    if status in ("present", "added") or (status == "duplicate" and not forceable):
        return icon_image("done", "✓")
    if status == "adding":
        return icon_image("busy", "…")
    return icon_button(ADD_LINK, "add", "＋")


def anki_line(status: Optional[str], message: str = "") -> str:
    """Status line at the bottom of the card: where the word already is, addition refused, or error."""
    if status == "error":
        return f"<div class='err' style='margin-top:6px;'>{html.escape(message)}</div>"
    if status == "duplicate":
        return (f"<div class='ankiwarn' style='margin-top:6px;'>"
                f"{html.escape(message or tr('already in Anki — not added again'))}</div>")
    if status == "present" and message:
        where = tr("in Anki · {model}").format(model=message)
        return f"<div class='ankiok' style='margin-top:6px;'>{html.escape(where)}</div>"
    return ""


def card_html(entries: list[dict], jlpt: Optional[JlptIndex] = None,
              anki_status: Optional[str] = None, anki_message: str = "", anki_button_shown: bool = False,
              anki_forceable: bool = False, anki_open_shown: bool = False,
              kanji_links: bool = False, kanji: Optional[dict[str, dict]] = None, alt_links: bool = False,
              dictionaries: tuple[str, str] = ("", ""), audio_link: bool = False,
              max_senses: int = MAX_SENSES, frequency_details: bool = False, rarity_gem: bool = False) -> str:
    """`kanji_links`: the word's kanji are clickable (KANJI_LINK link); `kanji`: KANJIDIC entries
    per character, to show the readings section under the header (None: section folded);
    `dictionaries`: (main, backup) chosen in the settings (see split_dictionaries);
    `audio_link`: ▶ button (AUDIO_LINK) next to ＋ / ✓, to listen to the word; `frequency_details`: the JLPT
    level, newspaper tag and frequency rank themselves (advanced setting) instead of one "common / rare" badge;
    `rarity_gem`: the rarity from 1 to 10 (setting) instead of that badge, or of the rank in the details."""
    if not entries:
        return ""
    e = entries[0]
    hw = (e.get("headwords") or [{}])[0]
    term, reading = hw.get("term", ""), hw.get("reading", "")
    original = ((hw.get("sources") or [{}])[0]).get("originalText", "")
    main, backup = split_dictionaries(e, *dictionaries)
    if not main:  # no English dictionary: the second language becomes the main one
        main, backup = backup, []
    is_second = _second_test(dictionaries[1] if len(dictionaries) > 1 else "")
    second_names = [short_dict(d.get("dictionary", "")) for d in e.get("definitions", [])
                    if is_second(short_dict(d.get("dictionary", "")))]
    second_label = (dictionary_language(second_names[0]) if second_names else "").upper() or "·"

    parts = [f"<style>{CSS}</style>"]

    # 1. word, reading, frequency
    head = f"<span class='hw'>{headword_html(term, kanji_links)}</span>"
    if reading and reading != term:
        head += f"&nbsp;&nbsp;<span class='rd'>{html.escape(reading)}</span>"
    if reading and reading != term and main and main[0].usually_kana:
        # main meaning usually written in kana (JMdict "uk")
        head += f"&nbsp;&nbsp;<span class='uk'>{html.escape(tr('usually kana'))}</span>"
    badges = []
    level = (jlpt or default_index()).entry_level(e)
    news = [t for t in word_tags(e) if t.lower().startswith("news")]
    rank, freq_dict = frequency_rank(e)
    if frequency_details:
        if level is not None:
            badges.append(_badge(f"JLPT N{level}", JLPT_COLOR))
        if news:
            badges.append(_badge(news[0], "#2B6CB0"))
        if rank is not None and not rarity_gem:   # both would not fit beside the buttons
            badges.append(_badge(f"{freq_dict} {rank}", rank_color(rank)))
    elif not rarity_gem:
        line = commonness(rank, level, bool(news))
        if line is not None:
            _limit, label, color = COMMONNESS[line]
            badges.append(_badge(tr(label), color))
    rare = rarity(rank, level, bool(news)) if rarity_gem else None
    # right column: ▶ (listen), ↗ (open in Anki) if the word is already there, and ＋ / ✓. The last one keeps its
    # place when the word is added: a second click there must not fall on ↗
    side = [audio_button()] if audio_link else []
    if anki_button_shown:
        side += [open_button()] if anki_open_shown else []
        side.append(anki_button(anki_status, anki_forceable))
    right = f"<td valign='middle'>{'&nbsp;'.join(badges)}</td>" if badges or rare is None else ""
    if rare is not None:
        right += rarity_html(rare)
    if side:  # small nested table: the buttons stay next to the badges
        right += f"<td align='right' valign='top' style='padding-left:4px;'>{'&nbsp;'.join(side)}</td>"
    parts.append("<table width='100%' cellspacing='0' cellpadding='0'><tr>"
                 f"<td valign='middle'>{head}</td>"
                 "<td align='right' valign='middle'><table cellspacing='0' cellpadding='0'><tr>"
                 f"{right}</tr></table></td></tr></table>")
    rules = inflection_rules(e)
    if original and original != term:
        chain = inflection_text(rules) if rules else ""
        parts.append(f"<div class='infl'>{html.escape(original)}"
                     f"{' ← ' + html.escape(chain) if chain else ''}</div>")
    if kanji:  # readings of the word's kanji (opened by a click on a kanji)
        parts.append(section_html(term, reading, kanji))

    # 2. English
    rows = []
    for i, s in enumerate(main[:max_senses]):
        num = f"<span class='num'>{CIRCLED[i]}</span> " if len(main) > 1 else ""
        rows.append(f"<div class='sense' style='margin-top:3px;'>{num}{_gloss_line(s)}</div>")
    if len(main) > max_senses:
        rows.append(f"<div class='more'>{tr('+ {n} more').format(n=len(main) - max_senses)}</div>")
    parts.append("".join(rows))

    # 3. example
    ex = first_example(main)
    if ex:
        en = f"<div class='exen'>{html.escape(ex.en)}</div>" if ex.en else ""
        parts.append("<table cellspacing='0' cellpadding='0' style='margin-top:7px;'><tr>"
                     "<td width='3' bgcolor='#4A78C2'></td><td width='8'></td>"
                     f"<td><div class='exjp'>{ex.jp_html}</div>{en}</td></tr></table>")

    # 4. second language
    fr = []
    for s in backup:
        for g in s.glosses:
            if g not in fr:
                fr.append(g)
    if fr:
        more = " …" if len(fr) > MAX_SECOND else ""
        parts.append(f"<div class='fr' style='margin-top:7px;'><span class='lbl'>{html.escape(second_label)}"
                     f"&nbsp;&nbsp;</span>{html.escape(' · '.join(fr[:MAX_SECOND]))}{more}</div>")

    # 5. other possible words
    alts: list[tuple[str, int]] = []
    for i, other in enumerate(entries[1:], 1):
        ohw = (other.get("headwords") or [{}])[0]
        t, r = ohw.get("term", ""), ohw.get("reading", "")
        label = t if not r or r == t else f"{t} {r}"
        # the same spelling with another reading is another word (辛い: からい, つらい)
        if t and label not in (a for a, _ in alts) and (t, r or t) != (term, reading or term):
            alts.append((label, i))
        if len(alts) >= MAX_ALTERNATIVES:
            break
    if alts:
        items = [(f"<a href='{ALT_LINK}{i}' style='color:#A9B6C8; text-decoration:none;'>{html.escape(label)}</a>"
                  if alt_links else html.escape(label)) for label, i in alts]
        parts.append(f"<div class='alt' style='margin-top:6px;'>{html.escape(tr('also'))}&nbsp;&nbsp;"
                     f"{' · '.join(items)}</div>")
    parts.append(anki_line(anki_status, anki_message))
    return "".join(parts)


def message_html(text: str, error: bool = False) -> str:
    cls = "err" if error else "infl"
    return f"<style>{CSS}</style><div class='{cls}'>{html.escape(text)}</div>"
