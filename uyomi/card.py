"""Short card (HTML for QTextDocument) from the entries returned by the dictionary.

Order, from most to least important:
  1. word, its reading in small characters above it (furigana); as a setting, its exact frequencies under it
  2. English translation (a few meanings)
  3. an example sentence and its translation
  4. meanings in a second language (one line, optional) and, on the right, how common the word is
Or, on the compact card (setting): the word, its reading and two translations, on one line.
"""
from __future__ import annotations

import html
import re
from typing import Optional

from .i18n import N_, current_language, tr
from .jlpt import JlptIndex, default_index
from .kanji import CSS as KANJI_CSS, can_open, furigana, is_own_kanji, opened_rows, section_html
from .textutil import is_kanji
from .yomitan import Example, Sense, extract_senses, frequency_rank, inflection_rules, word_tags

MAX_SENSES = 3          # English meanings shown
MAX_GLOSSES = 3         # translations per sense
MAX_SECOND = 3          # translations in the second language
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


# Colors of the icon (assets/uyomi.svg): cream text on a warm black, or the reverse, and its orange as only accent.
# The word is in a rounded font, like the う of the icon, where there is one (the Mac's Hiragino Maru).
CSS = """
.hw { font-size: 34px; color: #FFF4E6; }
.hwm { font-size: 28px; color: #FFF4E6; }
.hwl { font-size: 22px; color: #FFF4E6; }
.hwc { font-size: 20px; color: #FFF4E6; }
.hwo { font-size: 42px; color: #FFF4E6; }
.hwk { font-size: 32px; color: #FFF4E6; }
.hw, .hwm, .hwl, .hwc, .hwo, .hwk { font-weight: 600; font-family: 'Hiragino Maru Gothic ProN', 'Zen Maru Gothic',
  'Yu Gothic UI', 'Meiryo'; }
.rd { font-size: 13px; color: #F27E67; }
.uk { font-size: 12px; color: #B8AA9D; }
.infl { font-size: 12px; color: #B8AA9D; }
.num { color: #A3958A; }
.sense { font-size: 15px; color: #FFF4E6; }
.more { font-size: 11px; color: #A3958A; }
.exjp { font-size: 15px; color: #FFF4E6; }
.kw { color: #F27E67; }
.exen { font-size: 12.5px; color: #B8AA9D; }
.fr { font-size: 12.5px; color: #B8AA9D; }
.lbl { font-size: 11px; color: #A3958A; }
.bar { color: #F27E67; }
.fq { font-size: 12.5px; color: #FFF4E6; }
.jl { font-size: 12.5px; font-weight: 600; color: #FEFEFE; }
.err { font-size: 13px; color: #FF9C8A; }
.ankiwarn { font-size: 12px; color: #E8C26A; }
"""


# Light theme: each text color of the card (made for a dark background) and its equivalent readable on a
# light background. The buttons and the bar are images, drawn in the theme's colors (overlay.py).
# The JLPT level is on orange in both themes: its white (#FEFEFE) is not here.
LIGHT_TEXT = {
    "#FFF4E6": "#2A211D", "#E3D6C9": "#4A3E37", "#B8AA9D": "#6C5F57", "#A3958A": "#75675E", "#6A5D55": "#C2B3A5",
    "#F27E67": "#B53822", "#FF9C8A": "#B3261E", "#E8C26A": "#8A5A00",
}
_STYLE_PX = re.compile(r"((?:font-size|margin-top|margin-bottom|padding-top|padding-left|padding-right):\s*)([\d.]+)px")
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
            lambda m: f"{m.group(1)}{scaled(float(m.group(2)), scale)}'", t.group(0)), card)
    if theme == "light":
        card = _TEXT_COLOR.sub(lambda m: m.group(1) + LIGHT_TEXT.get(m.group(2).upper(), m.group(2)), card)
    return card


def short_dict(name: str) -> str:
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", name or "").strip()


# One simple measure of how common a word is, instead of a JLPT level, a newspaper tag and a frequency dictionary's
# rank side by side. From the rank (BCCWJ: 1 = the most frequent word of written Japanese), else from the JLPT
# level or the newspaper tag when no frequency dictionary knows the word.
COMMONNESS = ((2000, N_("very common")),     # rank up to…
              (8000, N_("common")),
              (25000, N_("uncommon")),
              (None, N_("rare")))
JLPT_COMMONNESS = {5: 0, 4: 0, 3: 1, 2: 1, 1: 2}   # JLPT level -> line of COMMONNESS


def commonness(rank: Optional[int], jlpt_level: Optional[int] = None, news: bool = False) -> Optional[int]:
    """Line of COMMONNESS for a word (0: very common … 3: rare), None when nothing is known about it."""
    if rank is not None:
        return next(i for i, (limit, _label) in enumerate(COMMONNESS) if limit is None or rank <= limit)
    if jlpt_level in JLPT_COMMONNESS:
        return JLPT_COMMONNESS[jlpt_level]
    return 1 if news else None


# The same measure from 1 to 10, for the bar of the card: full for the most common words (the ones worth learning
# first), with its word beside it. The limits of COMMONNESS are among these: very common 1 to 3, common 4 and 5,
# uncommon 6 and 7, rare 8 to 10.
RARITY_RANKS = (500, 1000, 2000, 4000, 8000, 15000, 25000, 50000, 100000)   # rank up to which a word is 1, 2, 3…
RARITY_MAX = len(RARITY_RANKS) + 1
JLPT_RARITY = {5: 2, 4: 3, 3: 4, 2: 5, 1: 6}   # word that no frequency dictionary knows


def rarity(rank: Optional[int], jlpt_level: Optional[int] = None, news: bool = False) -> Optional[int]:
    """How rare a word is, from 1 (among the most common) to RARITY_MAX, None when nothing is known about it."""
    if rank is not None:
        return 1 + sum(rank > limit for limit in RARITY_RANKS)
    return JLPT_RARITY.get(jlpt_level, 5 if news else None)


CHIP = "chip:"   # "chip:7:jlpt": the 7 characters from there are on a rounded background, drawn by the card's window


def frequency_chips(level: Optional[int], news: list[str], freq_dict: str, rank: Optional[int]) -> str:
    """The exact values (advanced setting), under the word: JLPT level, newspaper tag, rank in the dictionary."""
    def chip(text: str, number: str = "", kind: str = "") -> str:
        style = "jl" if kind else "fq"
        shown = html.escape(text).replace(" ", "&nbsp;") + (f"&nbsp;<b>{number}</b>" if number else "")
        count = len(text) + (len(number) + 1 if number else 0)
        return f"<a name='{CHIP}{count}:{kind}'><span class='{style}'>{shown}</span></a>"

    chips = [chip(f"JLPT N{level}", kind="jlpt")] if level is not None else []
    chips += [chip(news[0])] if news else []
    chips += [chip(freq_dict, str(rank))] if rank is not None else []
    if not chips:
        return ""
    # the backgrounds go past their text on both sides: hence the spaces, at both ends and between them
    return (f"<div class='fq' style='margin-top:7px; margin-bottom:9px;'>&nbsp;&nbsp;"
            f"{'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; '.join(chips)}</div>")


def bar_image(level: int) -> str:
    """Bar of the rarity `level`: ten marks, all filled for the most common words, a single one for the rarest."""
    return (f"<img src='{ICON_SCHEME}{BAR}{RARITY_MAX + 1 - level}' alt='' width='{BAR_PX[0]}' height='{BAR_PX[1]}' "
            "style='vertical-align: middle;'>")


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
KANA_LINK = "anki:kana"   # word usually in kana: add a card with the word in kana
OPEN_LINK = "anki:open"
KANJI_LINK = "kanji:toggle"
EXPAND_LINK = "card:full"   # compact card: show the whole card
AUDIO_LINK = "audio:play"   # ▶: listen to the word's pronunciation (JapanesePod101)


# Card buttons: images, drawn by the card's window (overlay.card_icon) in the center of their
# frame. A font symbol (▶ ＋ ↗) does not fall in the middle of its frame, nor at the same place on Windows and
# on a Mac (different fonts).
ICON_SCHEME = "icon:"
ICON_NAMES = ("play", "add", "open", "more", "done", "again", "busy", "addkanji", "addkana", "kanadone")   # ▶ ＋ ↗ ⌄ ✓ are buttons; … only a mark;
# "addkanji" and "addkana", 漢 and あ with a small ＋ ("kanadone": a small ✓), for a word usually written in kana;
# "again", two ＋ one behind the other, takes the place of ✓ while the mouse is on it (overlay.CardPopup.point_at)
BAR = "bar"    # "bar7": how common the word is, seven marks out of ten filled (bar_image)
BAR_PX = (88, 8)
ICON_PX = 22   # side of a button at a text size of 100 %


def icon_size(scale: float = 1.0) -> int:
    """Side of a button, in whole pixels, at this text size (setting)."""
    return scaled(ICON_PX, scale)


def scaled(size: float, scale: float) -> int:
    """Size of an image of the card, in whole pixels, at this text size."""
    return max(1, round(size * scale))


def icon_image(name: str, alt: str) -> str:
    """Image `name` (ICON_NAMES), centered on the text line; `alt`: the symbol it draws."""
    return (f"<img src='{ICON_SCHEME}{name}' alt='{alt}' width='{ICON_PX}' height='{ICON_PX}' "
            "style='vertical-align: middle;'>")


def icon_button(link: str, name: str, alt: str) -> str:
    """Button `name` (ICON_NAMES) that opens the link `link`."""
    return f"<a href='{link}' style='text-decoration:none;'>{icon_image(name, alt)}</a>"


def audio_button() -> str:
    """▶ button left of ＋ / ✓: listen to the word's pronunciation."""
    return icon_button(AUDIO_LINK, "play", "▶")


FURIGANA = "furi:"   # name of an anchor of the word: "furi:2:ことし", the reading of two characters from here
FURIGANA_ROOM = 18   # kept above the word for them, in pixels at 100 %


def headword_html(term: str, links: bool, reading: str = "", kanji: Optional[dict[str, dict]] = None) -> str:
    """The word, each kanji being a link that opens / closes the readings section. `reading`: shown above its kanji.
    It is drawn by the card's window (overlay.CardPopup) from the names left here: in the text itself, it would
    cut the word into pieces, which could no longer be selected and copied whole."""
    names, at = {}, 0
    for text, kana in furigana(term, reading, kanji or {}):
        if kana:
            names[at] = f"{FURIGANA}{len(text)}:{kana}"
        at += len(text)
    out = []
    for i, c in enumerate(term):
        name = f" name='{html.escape(names[i], quote=True)}'" if i in names else ""
        link = f" href='{KANJI_LINK}'" if links and is_own_kanji(c) else ""
        out.append(f"<a{name}{link} style='text-decoration:none; color:#FFF4E6;'>{html.escape(c)}</a>"
                   if name or link else html.escape(c))
    return "".join(out)


OPENED = "<!--kanji-->"   # in a card whose kanji are explained (its word is opened, or they are under it)
GLYPH = "glyph:"   # name of each character of the opened word: "glyph:0:2:ことし", the first one, reading of two


def opened_characters(term: str, reading: str, kanji: dict[str, dict]) -> list[str]:
    """HTML of each character of the opened word; a click on a kanji closes it. The readings are drawn by the card's
    window, as for headword_html."""
    readings, at = {}, 0
    for text, kana in furigana(term, reading, kanji):
        readings[at] = f"{len(text)}:{kana}"
        at += len(text)
    out = []
    for i, c in enumerate(term):
        name = html.escape(f"{GLYPH}{i}:{readings.get(i, '1:')}", quote=True)
        link = f" href='{KANJI_LINK}'" if is_own_kanji(c) else ""
        out.append(f"<span class='{'hwo' if is_kanji(c) else 'hwk'}'><a name='{name}'{link} "
                   f"style='text-decoration:none; color:#FFF4E6;'>{html.escape(c)}</a></span>")
    return out


def open_button() -> str:
    """↗ button left of ＋ / ✓: opens in Anki the card that already contains the word."""
    return icon_button(OPEN_LINK, "open", "↗")


AGAIN_LINK = "anki:again"   # ✓: add the word once more
TIP = "tip:"   # `alt` of an image, "tip:1:text": the card's window shows it while the mouse is on the image


HINT = "hint:"   # the same, on a button that stays as it is


def kana_button(reading: str, done: bool = False) -> str:
    """あ left of ＋ / ✓, for a word usually written in kana: add a card with the word in kana. `done`: Anki has one."""
    text = tr("in Anki in kana") if done else tr("add in kana · {word}").format(word=reading)
    return icon_button(KANA_LINK, "kanadone" if done else "addkana", f"{HINT}1:{html.escape(text, quote=True)}")


def anki_button(status: Optional[str], forceable: bool = False, message: str = "", kanji: str = "") -> str:
    """Button at the top right of the card: ＋ (add), … (in progress) or ✓ (already in Anki). The mouse on ✓ shows
    where (`message`, the deck) and turns it into two ＋: a click adds the word anyway. `kanji`: the word, when あ is there too: 漢 instead of ＋."""
    if status in ("present", "added") or (status == "duplicate" and not forceable):
        known = status == "present" and message
        where = tr("in Anki · {deck}").format(deck=message) if known else tr("in Anki")
        return icon_button(AGAIN_LINK, "done", f"{TIP}1:{html.escape(where)}")
    if status == "adding":
        return icon_image("busy", "…")
    if kanji:
        text = tr("add in kanji · {word}").format(word=kanji)
        return icon_button(ADD_LINK, "addkanji", f"{HINT}1:{html.escape(text, quote=True)}")
    return icon_button(ADD_LINK, "add", "＋")


def anki_buttons(term: str, reading: str, senses: list[Sense], status: Optional[str], forceable: bool, message: str,
                 kana: Optional[bool]) -> list[str]:
    """＋ or ✓; for a word usually written in kana, あ and 漢 (`kana`: see card_html)."""
    if kana is None or not (reading and reading != term and senses and senses[0].usually_kana):
        return [anki_button(status, forceable, message)]
    return [kana_button(reading, kana), anki_button(status, forceable, message, term)]


def anki_line(status: Optional[str], message: str = "") -> str:
    """Status line at the bottom of the card, only when something went wrong: addition refused, or error."""
    if status == "error":
        return f"<div class='err' style='margin-top:6px;'>{html.escape(message)}</div>"
    if status == "duplicate":
        return (f"<div class='ankiwarn' style='margin-top:6px;'>"
                f"{html.escape(message or tr('already in Anki — not added again'))}</div>")
    return ""


def card_html(entries: list[dict], jlpt: Optional[JlptIndex] = None,
              anki_status: Optional[str] = None, anki_message: str = "", anki_button_shown: bool = False,
              anki_forceable: bool = False, anki_open_shown: bool = False,
              kanji_links: bool = False, kanji: Optional[dict[str, dict]] = None,
              dictionaries: tuple[str, str] = ("", ""), audio_link: bool = False,
              max_senses: int = MAX_SENSES, frequency_details: bool = False, compact: bool = False,
              readings: Optional[dict[str, dict]] = None, anki_kana: Optional[bool] = None) -> str:
    """`kanji_links`: the word's kanji are clickable (KANJI_LINK link); `kanji`: KANJIDIC entries
    per character, to show the readings section under the header (None: section folded);
    `dictionaries`: (main, backup) chosen in the settings (see split_dictionaries);
    `audio_link`: ▶ button (AUDIO_LINK) next to ＋ / ✓, to listen to the word; `frequency_details`: the JLPT
    level, newspaper tag and frequency rank themselves (advanced setting), under the word;
    `compact`: one line (setting, see compact_html); `readings`: KANJIDIC entries already known, to place the reading
    above each kanji (otherwise above the whole run of kanji); `anki_kana`: whether Anki has the word in kana, for the
    second button of a word usually written so (None: no such button)."""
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

    if compact:
        return compact_html(term, reading, main, anki_status, anki_message, anki_button_shown, anki_forceable, anki_kana)
    parts = [f"<style>{CSS}{KANJI_CSS}</style>" + (OPENED if kanji else "")]

    # 1. word, and its reading above it
    has_reading = bool(reading and reading != term)
    size = "hw" if len(term) <= 5 else "hwm" if len(term) <= 8 else "hwl"
    # a long word goes on several lines, each with room for its reading above it
    tall = " style='line-height:130%;'" if has_reading and size == "hwl" else ""
    head = (f"<div{tall}><span class='{size}'>"
            f"{headword_html(term, kanji_links, reading if has_reading else '', kanji or readings)}</span></div>")
    level = (jlpt or default_index()).entry_level(e)
    news = [t for t in word_tags(e) if t.lower().startswith("news")]
    rank, freq_dict = frequency_rank(e)
    rare = rarity(rank, level, bool(news))
    # right column: ▶ (listen), ↗ (open in Anki) if the word is already there, and ＋ / ✓. The last one keeps its
    # place when the word is added: a second click there must not fall on ↗
    side = [audio_button()] if audio_link else []
    if anki_button_shown:
        side += [open_button()] if anki_open_shown else []
        side += anki_buttons(term, reading, main, anki_status, anki_forceable, anki_message, anki_kana)
    right = f"<td><nobr>{'&nbsp;'.join(side)}</nobr></td>" if side else "<td></td>"
    room = FURIGANA_ROOM if FURIGANA in head else 3   # above the word only: the buttons stay at the top
    # "padding" of the buttons: as far from the top as from the right, at every text size ("padding-top" is scaled)
    buttons = ("<td align='right' valign='top' style='padding:3px 0 0 0;'><table cellspacing='0' cellpadding='0'><tr>"
               f"{right}</tr></table></td>")
    opened = bool(kanji) and can_open(term)
    if opened:   # after a click on a kanji, the word itself opens: each kanji above its meaning and readings
        shown = reading if has_reading else ""
        rows = opened_rows(term, reading, kanji, opened_characters(term, shown, kanji), buttons,
                           FURIGANA_ROOM if shown else 3)
    else:
        rows = f"<tr><td valign='top' style='padding-top:{room}px;'>{head}</td>{buttons}</tr>"
    below = f" style='margin-bottom:{9 if frequency_details else 5}px;'" if opened else ""
    parts.append(f"<table width='100%' cellspacing='0' cellpadding='0'{below}>{rows}</table>")
    if kanji and not opened:   # a word too long to be opened: its kanji go under it
        parts.append(section_html(term, reading, kanji))
    if frequency_details:
        parts.append(frequency_chips(level, news, freq_dict, rank))
    rules = inflection_rules(e)
    if original and original != term:
        chain = inflection_text(rules) if rules else ""
        parts.append(f"<div class='infl'>{html.escape(original)}"
                     f"{' ← ' + html.escape(chain) if chain else ''}</div>")
    if has_reading and main and main[0].usually_kana:   # main meaning usually written in kana (JMdict "uk")
        parts.append(f"<div class='uk'>{html.escape(tr('usually kana'))}</div>")

    # 2. English
    rows = []
    for i, s in enumerate(main[:max_senses]):
        num = f"<span class='num'>{i + 1}</span>&nbsp;&nbsp;" if len(main) > 1 else ""
        rows.append(f"<div class='sense' style='margin-top:{3 if i else 6}px;'>{num}{_gloss_line(s)}</div>")
    if len(main) > max_senses:
        rows.append(f"<div class='more'>{tr('+ {n} more').format(n=len(main) - max_senses)}</div>")
    parts.append("".join(rows))

    # 3. example
    ex = first_example(main)
    if ex:
        en = f"<div class='exen'>{html.escape(ex.en)}</div>" if ex.en else ""
        parts.append(f"<div class='exjp' style='margin-top:9px;'>{ex.jp_html}</div>{en}")

    # 4. second language on the left; how common the word is on the right
    fr = []
    for s in backup:
        for g in s.glosses:
            if g not in fr:
                fr.append(g)
    more = " …" if len(fr) > MAX_SECOND else ""
    second = (f"<div class='fr'><span class='lbl'>{html.escape(second_label)}&nbsp;&nbsp;</span>"
              f"{html.escape(' · '.join(fr[:MAX_SECOND]))}{more}</div>" if fr else "")
    common = ""
    if rare is not None:
        word = tr(COMMONNESS[commonness(rank, level, bool(news))][1])
        common = f"<span class='lbl'>{html.escape(word)}</span>&nbsp;&nbsp;{bar_image(rare)}"
    if second or common:
        parts.append("<table width='100%' cellspacing='0' cellpadding='0' style='margin-top:9px;'><tr>"
                     f"<td valign='middle'>{second}</td>"
                     f"<td align='right' valign='middle' style='padding-left:10px;'><nobr>{common}</nobr></td>"
                     "</tr></table>")

    parts.append(anki_line(anki_status, anki_message))
    return "".join(parts)


COMPACT = "<!--compact-->"   # start of a compact card: its window is as wide as its line (overlay.CardPopup)
SHORT_GLOSS = 28             # characters of a translation on the compact card


def short_gloss(sense: Sense) -> str:
    """One translation of a meaning, without its synonyms nor what is between brackets:
    "to live on (e.g. a salary); to subsist" -> "to live on"."""
    gloss = sense.glosses[0] if sense.glosses else ""
    gloss = re.sub(r"\s*[(\[（][^)\]）]*[)\]）]\s*", " ", gloss).strip() or gloss
    gloss = re.split(r"\s*[;；,、]\s*", gloss)[0] or gloss
    if len(gloss) > SHORT_GLOSS:
        gloss = gloss[:SHORT_GLOSS].rsplit(" ", 1)[0].rstrip(" ,;") + "…"
    return gloss


def compact_html(term: str, reading: str, senses: list[Sense], anki_status: Optional[str], anki_message: str,
                 anki_button_shown: bool, anki_forceable: bool, anki_kana: Optional[bool] = None) -> str:
    """The word, its reading and its two main meanings, one translation each, on one line. A click on the word or on
    ⌄ shows the whole card."""
    shown = list(dict.fromkeys(g for g in map(short_gloss, senses) if g))[:2]
    bar = "<span class='bar'>&nbsp;&nbsp;|&nbsp;&nbsp;</span>"
    kana = f"&nbsp;&nbsp;<span class='rd'>{html.escape(reading)}</span>" if reading and reading != term else ""
    side = [icon_button(EXPAND_LINK, "more", "⌄")]
    if anki_button_shown:
        side += anki_buttons(term, reading, senses, anki_status, anki_forceable, anki_message, anki_kana)
    line = anki_line(anki_status, anki_message)
    return (f"{COMPACT}<style>{CSS}</style><table cellspacing='0' cellpadding='0'><tr>"
            f"<td valign='middle'><a href='{EXPAND_LINK}' style='text-decoration:none; color:#FFF4E6;'>"
            f"<span class='hwc'>{html.escape(term)}</span></a>{kana}</td>"
            f"<td valign='middle' style='padding-left:14px;'><span class='sense'>"
            f"{bar.join(html.escape(g) for g in shown)}</span></td>"
            f"<td valign='middle' style='padding-left:12px;'><nobr>{'&nbsp;'.join(side)}</nobr></td>"
            f"</tr></table>{line}")


def message_html(text: str, error: bool = False) -> str:
    cls = "err" if error else "infl"
    return f"<style>{CSS}</style><div class='{cls}'>{html.escape(text)}</div>"
