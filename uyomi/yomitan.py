"""Minimal client of Yomitan's local API (yomitan-api component, port 19633)."""
from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

from .frequency import COMMON, RANKS, UNCOMMON, guess_mode
from .i18n import tr

DEFAULT_URL = "http://127.0.0.1:19633"
MODE_WORDS, MODE_S = 4, 1.0   # words of each list asked to tell ranks from counts, and time allowed for it (s)


class YomitanError(RuntimeError):
    pass


def listening(url: str, timeout: float = 0.15) -> bool:
    """True if a program is listening at this address (Anki, Yomitan's API…). The answer is fast in both
    cases, whereas a request to a closed program waits ~2 s on Windows, which retries
    before giving up. An open local port answers in ~1 ms."""
    try:
        parts = urllib.parse.urlsplit(url)
        if not parts.hostname:                   # not an address: above all not port 80 of this PC by default
            return False
        socket.create_connection((parts.hostname, parts.port or 80), timeout=timeout).close()
        return True
    except (OSError, ValueError):
        return False


def busy(e: BaseException, url: str) -> bool:
    """True if the program is open but too slow to answer; false if it is closed. (On Windows, a closed port
    is only refused after ~2 s: the wait can expire before that, hence the port check.)"""
    expired = isinstance(e, (TimeoutError, socket.timeout)) or isinstance(getattr(e, "reason", None),
                                                                           (TimeoutError, socket.timeout))
    return expired and listening(url)


def connection_message(e: BaseException, url: str) -> str:
    if busy(e, url):
        return tr("Yomitan does not answer in time: the browser may be busy. Try again.")
    return tr("The browser is closed, or Yomitan's API is off: open the browser (in Yomitan's settings, "
              "“Enable Yomitan API” must be checked).")


class YomitanClient:
    def __init__(self, url: str = DEFAULT_URL, timeout: float = 3.0) -> None:
        self.url = url.rstrip("/")
        self.timeout = timeout
        self._modes: dict[str, str] = {}   # frequency dictionary -> what its numbers are (see _keep_ranks)

    def _post(self, path: str, body: dict | None = None) -> Any:
        data = json.dumps(body or {}, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(f"{self.url}/{path}", data=data, method="POST")
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise YomitanError(tr("Yomitan's API answered with an error ({error}).").format(error=e.code)) from e
        except OSError as e:
            raise YomitanError(connection_message(e, self.url)) from e
        except (ValueError, http.client.HTTPException) as e:   # truncated response, or not JSON
            raise YomitanError(tr("Yomitan's API sent an unreadable answer: {error}").format(error=e)) from e

    def listening(self) -> bool:
        """True if Yomitan's API is listening (browser open), without waiting if it is closed."""
        return listening(self.url)

    def available(self) -> bool:
        try:
            self._post("serverVersion")
            return True
        except YomitanError:
            return False

    def term_entries(self, text: str) -> list[dict]:
        entries = self._term_entries(text)
        self._keep_ranks(entries)
        return entries

    def _term_entries(self, text: str) -> list[dict]:
        res = self._post("termEntries", {"term": text})
        return res.get("dictionaryEntries") or [] if isinstance(res, dict) else []

    def _keep_ranks(self, entries: list[dict]) -> None:
        """Leaves out the numbers that are not ranks (numbers of occurrences, levels), which the card would take for
        some. Yomitan does not say what they are: each new frequency dictionary is told once, by a few words."""
        shown = {f.get("dictionary", "") for e in entries for f in e.get("frequencies") or []}
        if shown - self._modes.keys():
            numbers = self._mode_numbers()
            for name in shown - self._modes.keys():
                self._modes[name] = guess_mode(numbers.get(name, {}))
        for e in entries:
            if e.get("frequencies"):
                e["frequencies"] = [f for f in e["frequencies"] if self._modes[f.get("dictionary", "")] == RANKS]

    def _mode_numbers(self) -> dict[str, dict[str, list[float]]]:
        """Dictionary -> word -> its numbers, for a few very common and uncommon words (as many as fit in MODE_S)."""
        out: dict[str, dict[str, list[float]]] = {}
        end = time.monotonic() + MODE_S
        for word in (w for pair in zip(COMMON[:MODE_WORDS], UNCOMMON) for w in pair):
            try:
                entries = self._term_entries(word) if time.monotonic() < end else []
            except YomitanError:
                break
            for e in entries:
                heads = e.get("headwords") or []
                for f in e.get("frequencies") or []:
                    i, n = f.get("headwordIndex", 0), f.get("frequency")
                    if i < len(heads) and heads[i].get("term") == word and isinstance(n, (int, float)):
                        out.setdefault(f.get("dictionary", ""), {}).setdefault(word, []).append(n)
        return out

    def kanji_entries(self, character: str) -> list[dict]:
        """Entries of Yomitan's kanji dictionary (KANJIDIC: meanings, on'yomi, kun'yomi…)."""
        res = self._post("kanjiEntries", {"character": character})
        return res if isinstance(res, list) else []

    def anki_card_formats(self) -> list[dict]:
        """Anki card templates configured in Yomitan (deck, note type, fields with markers)."""
        res = self._post("ankiCardFormats")
        return res if isinstance(res, list) else []

    def anki_fields(self, text: str, markers: list[str], kind: str = "term", max_entries: int = 1,
                    include_media: bool = False) -> dict:
        """Values of the markers ({expression}, {glossary}…) computed by Yomitan for the given text."""
        res = self._post("ankiFields", {"text": text, "type": kind, "markers": markers,
                                        "maxEntries": max_entries, "includeMedia": include_media})
        return res if isinstance(res, dict) else {}


def flatten(node: Any) -> str:
    """Plain text of a Yomitan structured content (without the furigana readings of the examples)."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(flatten(n) for n in node)
    if isinstance(node, dict):
        kind = node.get("type")
        if kind == "structured-content":
            return flatten(node.get("content"))
        if kind == "text":
            return node.get("text", "")
        if kind == "image":
            return ""
        tag = node.get("tag")
        if tag in ("rt", "rp"):
            return ""
        inner = flatten(node.get("content"))
        if tag in ("li", "div", "tr"):
            return inner + "; "
        if tag == "br":
            return "; "
        return inner
    return str(node)


@dataclass
class Example:
    jp_html: str   # Japanese sentence (escaped HTML), keyword wrapped in <span class='kw'>
    en: str        # translation


@dataclass
class Sense:
    tags: list[str] = field(default_factory=list)      # e.g. "1-dan", "transitive"
    glosses: list[str] = field(default_factory=list)   # translations
    examples: list[Example] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)     # JMdict codes of the tags (e.g. "v1", "uk")

    @property
    def usually_kana(self) -> bool:
        """JMdict "uk": word usually written in kana alone."""
        return "uk" in self.codes


def _data(node: Any) -> dict:
    """What a dictionary says of a part of its definition ({} when it says nothing, or in a form of its own)."""
    data = node.get("data") if isinstance(node, dict) else None
    return data if isinstance(data, dict) else {}


def _kind(node: Any) -> str:
    """Role of a part of a definition ("glossary", "example-sentence"…), "" without one."""
    kind = _data(node).get("content")
    return kind if isinstance(kind, str) else ""


def _example_jp_html(node: Any) -> str:
    """Example sentence in HTML: without furigana, keyword highlighted."""
    import html as _html
    if node is None:
        return ""
    if isinstance(node, str):
        return _html.escape(node)
    if isinstance(node, list):
        return "".join(_example_jp_html(n) for n in node)
    if isinstance(node, dict):
        if node.get("tag") in ("rt", "rp"):
            return ""
        inner = _example_jp_html(node.get("content"))
        if _kind(node) == "example-keyword":
            return f"<span class='kw'>{inner}</span>"
        return inner
    return ""


def _find_examples(node: Any, out: list[Example]) -> None:
    if isinstance(node, list):
        for n in node:
            _find_examples(n, out)
        return
    if not isinstance(node, dict):
        return
    if _kind(node) == "example-sentence":
        jp, en = "", ""
        parts = node.get("content")
        for part in parts if isinstance(parts, list) else [parts]:
            kind = _kind(part)
            if kind == "example-sentence-a":
                jp = _example_jp_html(part.get("content"))
            elif kind == "example-sentence-b":
                content = part.get("content")
                items = content if isinstance(content, list) else [content]
                en = "".join(flatten(c) for c in items if _kind(c) != "attribution-footnote")
        if jp:
            out.append(Example(jp, en.strip()))
        return
    _find_examples(node.get("content"), out)


# parts of the structured content useless for a short card (examples, cross-references, sources…)
_SKIP = {"extra-info", "example-sentence", "attribution", "attribution-footnote", "forms",
         "xref", "xref-content", "xref-glossary", "references", "antonyms", "notes", "info-gloss"}


class _Ctx:
    def __init__(self) -> None:
        self.out: list[Sense] = []
        self.sense: Sense | None = None
        self.entry_tags: list[str] = []
        self.entry_codes: list[str] = []
        self.tags_closed = False

    def new_sense(self) -> Sense:
        self.sense = Sense(list(self.entry_tags), [], codes=list(self.entry_codes))
        self.out.append(self.sense)
        self.tags_closed = True
        return self.sense


def _list_items(node: Any) -> list[str]:
    """Texts of the <li> of a list of translations (or the whole text if there is no list)."""
    items: list[str] = []

    def walk(n: Any) -> None:
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict) and n.get("tag") == "li":
            t = flatten(n.get("content")).strip(" ;")
            if t:
                items.append(t)
        elif isinstance(n, dict):
            walk(n.get("content"))
    walk(node.get("content"))
    return items or [t for t in [flatten(node.get("content")).strip(" ;")] if t]


def _walk(node: Any, ctx: _Ctx) -> None:
    if isinstance(node, list):
        for n in node:
            _walk(n, ctx)
        return
    if not isinstance(node, dict):
        return
    if node.get("type") == "structured-content":
        _walk(node.get("content"), ctx)
        return
    data, kind = _data(node), _kind(node)
    if kind == "glossary":
        (ctx.sense or ctx.new_sense()).glosses.extend(_list_items(node))
        return
    if kind in ("extra-info", "example-sentence"):  # only the example sentences are kept there
        found: list[Example] = []
        _find_examples(node, found)
        if found and ctx.sense is not None:
            ctx.sense.examples.extend(found)
        elif found and ctx.out:
            ctx.out[-1].examples.extend(found)
        return
    if kind in _SKIP or node.get("tag") in ("rt", "rp", "img"):
        return
    # Jitendex: "sense-number" in older versions, only "sense" since (all the meanings of a word made a single one)
    if node.get("tag") == "li" and ("sense-number" in data or kind == "sense"):
        ctx.new_sense()
        _walk(node.get("content"), ctx)
        ctx.sense = None
        return
    if node.get("tag") == "span" and node.get("title"):
        label = flatten(node.get("content")).strip()
        code = str(data.get("code") or "")
        if ctx.sense is not None:
            ctx.sense.tags.append(label)
            ctx.sense.codes.append(code)
        else:
            if ctx.tags_closed:  # new group of tags (another part of speech)
                ctx.entry_tags, ctx.entry_codes, ctx.tags_closed = [], [], False
            ctx.entry_tags.append(label)
            ctx.entry_codes.append(code)
        return
    _walk(node.get("content"), ctx)


def extract_senses(entries: list[Any]) -> list[Sense]:
    """Meanings of a Yomitan definition: tags + translations, without the examples."""
    senses: list[Sense] = []
    for e in entries:
        if isinstance(e, str):
            if e.strip():
                senses.append(Sense([], [e.strip()]))
            continue
        ctx = _Ctx()
        _walk(e, ctx)
        found = [s for s in ctx.out if s.glosses]
        if found:
            senses.extend(found)
        else:
            text = flatten(e).strip(" ;")
            if text:
                senses.append(Sense([], [text]))
    return senses


def frequency_rank(entry: dict) -> tuple[Optional[int], str]:
    """Best frequency rank (the smallest) and name of the frequency dictionary (e.g. BCCWJ)."""
    best: tuple[Optional[int], str] = (None, "")
    for f in entry.get("frequencies") or []:
        if f.get("headwordIndex", 0) != 0:
            continue
        v = f.get("frequency")
        if isinstance(v, (int, float)) and v > 0 and (best[0] is None or v < best[0]):
            best = (int(v), f.get("dictionaryAlias") or f.get("dictionary", ""))
    return best


def word_tags(entry: dict) -> list[str]:
    """Tags of the word itself (e.g. "news3k", "ichi")."""
    hw = (entry.get("headwords") or [{}])[0]
    return [t.get("name", "") for t in hw.get("tags", []) if t.get("name")]


def inflection_rules(entry: dict) -> list[str]:
    """Transformations applied to find the dictionary form (e.g. causative, passive, past)."""
    for cand in entry.get("inflectionRuleChainCandidates") or []:
        rules = [r.get("name", "") for r in cand.get("inflectionRules", []) if r.get("name")]
        if rules:
            return rules
    return []


def summarize(entry: dict, max_glosses: int = 3) -> dict:
    hw = (entry.get("headwords") or [{}])[0]
    defs = entry.get("definitions") or [{}]
    first = defs[0]
    senses = extract_senses(first.get("entries", []))
    return {
        "term": hw.get("term", ""),
        "reading": hw.get("reading", ""),
        "length": entry.get("maxOriginalTextLength", 0),
        "dictionary": first.get("dictionary", ""),
        "senses": senses,
        "glosses": ["; ".join(s.glosses) for s in senses][:max_glosses],
        "deinflected_from": ((hw.get("sources") or [{}])[0]).get("originalText", ""),
    }
