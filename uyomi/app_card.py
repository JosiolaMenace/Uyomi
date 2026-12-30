"""The card: looking the hovered text up, another match of it, the kanji, the pronunciation and Anki."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

from .anki import SENTENCE_REACH, AnkiAdder, AnkiResult
from .card import (ADD_LINK, AGAIN_LINK, AUDIO_LINK, EXPAND_LINK, KANA_LINK, KANJI_LINK, OPEN_LINK, card_html,
                   dictionary_names, message_html)
from .i18n import tr
from .kanji import kanji_chars
from .layout import sentence_context
from .model import Hit
from .native import allow_foreground, play_audio
from .overlay import Overlay
from .platform_ui import key_label
from .yomitan import YomitanError

log = logging.getLogger("uyomi")
ANKI_RETRY_S = 30.0   # Anki unreachable: delay before asking it again "already in Anki?"


def deck_names(decks: list[str]) -> str:
    """"Japanese::Vocab::Yomitan" -> "Yomitan"; at most two decks, then "…"."""
    names = list(dict.fromkeys(d.rsplit("::", 1)[-1] for d in decks))
    return ", ".join(names[:2]) + (", …" if len(names) > 2 else "")


def match_length(entries: list[dict]) -> int:
    return entry_length(entries[0]) if entries else 1


def entry_length(entry: dict) -> int:
    """Number of characters of the text read that this entry covers (食べ物: 3, 食べ(る): 2…)."""
    return max(int(entry.get("maxOriginalTextLength") or 1), 1)


# readings of a typical kanji (2 on, 2 kun, 3 meanings), to measure the unfolded card before knowing the real ones
KANJI_PLACEHOLDER = {"onyomi": ["ショク", "ジキ"], "kunyomi": ["く.う", "た.べる"],
                     "definitions": ["eat", "food", "meal"]}


def apply_lookup(overlay: Overlay, hit: Hit, result, anki: Optional[AnkiResult] = None,
                 kanji: Optional[dict[str, dict]] = None, dictionaries: tuple[str, str] = ("", ""),
                 audio: bool = False, kanji_measure: Optional[dict[str, dict]] = None,
                 max_senses: int = 3, frequency_details: bool = False,
                 compact: bool = False, kana_cards: bool = False) -> None:
    """Updates the overlay with a lookup result (list of entries) or an error.
    `kanji`: readings of the word's kanji to show (section opened by a click on a kanji);
    `dictionaries`: main and backup dictionaries chosen in the settings; `audio`: ▶ button;
    `kanji_measure`: the real readings of the word's kanji when already known (section still folded), to measure
    the room the unfolded card will take; otherwise typical readings are used; `compact`: card on one line;
    `kana_cards`: a word usually written in kana has a second button, to add it in kana."""
    if isinstance(result, Exception):
        overlay.set_hover(hit.char, [], message_html(str(result), error=True), hit.block.vertical)
    elif not result:
        overlay.set_hover(hit.char, [], None, hit.block.vertical)
    else:
        def card(kanji_section: Optional[dict[str, dict]], compact: bool = False) -> str:
            return card_html(result, anki_status=anki.status if anki else None,
                             anki_message=anki.message if anki else "", anki_button_shown=True,
                             anki_forceable=bool(anki and anki.forceable),
                             anki_open_shown=bool(anki and anki.note_ids
                                                  and anki.status in ("present", "added", "duplicate")),
                             kanji_links=True, kanji=kanji_section, dictionaries=dictionaries,
                             audio_link=audio, max_senses=max_senses, frequency_details=frequency_details,
                             compact=compact, readings=kanji or kanji_measure,
                             anki_kana=bool(anki and anki.kana) if kana_cards else None)
        # kanji section folded: the unfolded card (placeholder readings, same number of lines) tells how much room
        # it will take after a click on a kanji
        term = ((result[0].get("headwords") or [{}])[0]).get("term", "")
        measure = kanji_measure or {c: KANJI_PLACEHOLDER for c in kanji_chars(term)}
        unfolded = card(measure) if not kanji and kanji_chars(term) else None
        if compact:   # a click shows the whole card: the room it needs is kept in the same way
            unfolded = card(kanji)
        overlay.set_hover(hit.char, hit.block.span(hit.offset, match_length(result)), card(kanji, compact),
                          hit.block.vertical, unfolded=unfolded)


# Placeholder word laid out once, hidden, at startup: the first layout of a card loads the Japanese
# fonts (0.2 to 2 s); this way the first real card shows at once.
WARM_UP_ENTRY = {
    "headwords": [{"term": "読む", "reading": "よむ", "sources": [{"originalText": "読んだ"}]}],
    "definitions": [{"dictionary": "Jitendex", "entries": ["to read"]},
                    {"dictionary": "JMdict (French)", "entries": ["lire"]}],
    "inflectionRuleChainCandidates": [{"inflectionRules": [{"name": "past"}]}],
}


class Shown:
    """Card currently shown (for adding to Anki)."""

    def __init__(self, key, hit: Hit, text: str, entries: list[dict]) -> None:
        self.key, self.hit, self.text, self.entries = key, hit, text, entries
        self.all_entries = list(entries)                 # Yomitan's order; entries[0] = match shown
        self.anki: Optional[AnkiResult] = None
        self.full = False                                # compact card opened by a click
        self.kanji_open = False                          # kanji readings section unfolded
        self.kanji: Optional[dict[str, dict]] = None     # readings loaded (None: not yet)

    @property
    def word(self) -> tuple[str, str]:
        hw = (self.entries[0].get("headwords") or [{}])[0]
        return hw.get("term", ""), hw.get("reading", "")


class CardPart:
    """Part of App: the card of the hovered word and its buttons."""
    req = 0                        # number of the current lookup: the answer to an older one is ignored
    _source, _source_req = 0, 0    # number of the dictionary source, and last lookup made before it
    _anki_down_until = 0.0         # Anki unreachable: no "already in Anki" check before this time

    def _warm_up_card(self) -> None:
        """Lays out a placeholder card without showing it: the first real card no longer waits for the
        Japanese fonts to load."""
        if self.overlay.has_popup:
            return
        t = time.perf_counter()
        self.overlay.popup.set_card(card_html([WARM_UP_ENTRY], anki_button_shown=True, anki_status="present",
                                              anki_message="Uyomi", anki_open_shown=True, kanji_links=True))
        self.overlay.popup.set_card(None)
        log.info("card prepared (fonts loaded): %.0f ms", (time.perf_counter() - t) * 1000)

    # ------------------------------------------------------------ lookup
    def _lookup(self, hit: Hit) -> None:
        text = hit.text(self.s.scan_length)
        self.req += 1
        req = self.req
        if text in self.cache:
            self.cache.move_to_end(text)
            self._show(hit, text, self.cache[text])
            return
        if time.monotonic() < self._yomitan_down_until:
            self._show(hit, text, self._yomitan_error)
            return

        def task() -> None:
            if req != self.req:  # the mouse is already elsewhere
                return
            try:
                res = self.yomitan.term_entries(text)
            except YomitanError as e:
                res = e
            except Exception as e:  # noqa: BLE001 — unexpected answer: shown, never cached
                log.exception("Yomitan lookup")
                res = e
            self.bridge.lookup_done.emit(req, (hit, text, self._kanji_for_room(res)), res)

        self.lookup_pool.submit(task)

    def _kanji_for_room(self, res) -> dict[str, Optional[dict]]:
        """Lookup thread, built-in dictionary: readings of the found word's kanji, read at once (a few ms from the
        local dictionary) so that the card is placed where it still fits once a click on a kanji unfolds them.
        With Yomitan (the browser), typical readings are used instead: no extra requests at each hover."""
        if not (isinstance(res, list) and res and getattr(self.yomitan, "builtin", False)):
            return {}
        term = ((res[0].get("headwords") or [{}])[0]).get("term", "")
        found: dict[str, Optional[dict]] = {}
        for c in kanji_chars(term):
            if c in self.kanji_cache:
                continue
            try:
                entries = self.yomitan.kanji_entries(c)
            except Exception:  # noqa: BLE001 — no kanji dictionary, unreadable…: typical readings instead
                return {}
            found[c] = entries[0] if entries else None
        return found

    def _on_lookup_done(self, req: int, payload, res) -> None:
        hit, text, kanji = payload
        if req <= self._source_req:   # asked before the source changed (dictionaries just installed…)
            if req == self.req:
                self.cur_key = None   # still under the mouse: looked up again
            return
        self.kanji_cache.update(kanji)
        if isinstance(res, YomitanError):
            self._yomitan_down_until = time.monotonic() + 3.0
            self._yomitan_error = res
        elif isinstance(res, Exception):
            pass   # unexpected error: shown on the card, tried again at the next hover
        else:
            self.cache[text] = res
            for name in dictionary_names(res):
                if name not in self.seen_dictionaries:
                    self.seen_dictionaries.append(name)
            while len(self.cache) > 300:
                self.cache.popitem(last=False)
        if req == self.req and self.active:
            self._show(hit, text, res)

    def _show(self, hit: Hit, text: str, res) -> None:
        """Shows the card and, if needed, checks in the background whether the word is already in Anki."""
        if isinstance(res, list) and res:
            shown = self.shown = Shown(self.cur_key, hit, text, res)
            shown.anki = self.anki_known.get(shown.word)
            if self.s.kanji_always:
                shown.kanji_open = True
                shown.kanji = self._cached_kanji(shown)
            self._render(shown)
            if shown.anki is None and self.s.anki_check_duplicates:
                self.anki_pool.submit(self._probe_task, shown)
            if shown.kanji_open and shown.kanji is None:
                self._load_kanji(shown)
            self._set_adjust_keys(True)
        else:
            self.shown = None
            apply_lookup(self.overlay, hit, res)
            self._set_adjust_keys(False)

    def _render(self, shown: Shown) -> None:
        """Redraws the card shown (Anki state, kanji section)."""
        apply_lookup(self.overlay, shown.hit, shown.entries, shown.anki,
                     kanji=shown.kanji if shown.kanji_open else None, dictionaries=self._dictionaries(),
                     audio=self.s.card_audio, kanji_measure=None if shown.kanji_open else self._cached_kanji(shown),
                     max_senses=self.s.card_senses, frequency_details=self.s.frequency_details,
                     compact=self.s.card_compact and not shown.full,
                     kana_cards=bool(getattr(getattr(self, "adder", None), "own_model", False)))

    def _on_card_link(self, link: str) -> None:
        if link == ADD_LINK:
            self.add_to_anki()
        elif link == AGAIN_LINK:
            self.add_to_anki(again=True)
        elif link == KANA_LINK:
            self.add_to_anki(kana=True)
        elif link == EXPAND_LINK and self.shown is not None:
            self.shown.full = True
            self._render(self.shown)
        elif link == KANJI_LINK:
            self.toggle_kanji()
        elif link == OPEN_LINK:
            self.open_in_anki()
        elif link == AUDIO_LINK:
            self.play_word_audio()

    # ------------------------------------------------------------ another match of the hovered text
    def adjust_match(self, step: int) -> None:
        """Shortens (step < 0) or lengthens (step > 0) the word: moves to the neighbouring match found by Yomitan
        (食べ物 → 食べ(る) → 食). It never goes past the longest word, which is the default choice."""
        shown = self.shown
        if shown is None or not self.active:
            return
        lengths = sorted({entry_length(e) for e in shown.all_entries}, reverse=True)
        i = lengths.index(entry_length(shown.entries[0])) + (1 if step < 0 else -1)
        if not 0 <= i < len(lengths):
            self.overlay.show_banner(tr("No shorter word") if step < 0 else tr("No longer word"), 1200)
            return
        self._select_entry(shown, next(e for e in shown.all_entries if entry_length(e) == lengths[i]))

    def _select_entry(self, shown: Shown, entry: dict) -> None:
        """Shows another entry (another match or another word) for the same place in the text."""
        if entry is shown.entries[0]:
            return
        shown.entries = [entry] + [e for e in shown.all_entries if e is not entry]
        shown.anki = self.anki_known.get(shown.word)
        shown.kanji = self._cached_kanji(shown) if shown.kanji_open else None
        self._render(shown)
        if shown.anki is None and self.s.anki_check_duplicates:
            self.anki_pool.submit(self._probe_task, shown)
        if shown.kanji_open and shown.kanji is None:
            self._load_kanji(shown)

    # ------------------------------------------------------------ readings of the word's kanji
    def toggle_kanji(self) -> None:
        """Click on a kanji of the word: unfolds or folds the readings of all its kanji."""
        shown = self.shown
        if shown is None or not self.active:
            return
        if shown.kanji_open and shown.kanji:
            shown.kanji_open = False
            self._render(shown)
            return
        shown.kanji_open = True
        shown.kanji = self._cached_kanji(shown)
        if shown.kanji is None:
            self._load_kanji(shown)   # the section will show when the readings arrive (a few milliseconds)
        elif shown.kanji:
            self._render(shown)
        else:
            self._no_kanji_readings(shown)

    def _no_kanji_readings(self, shown: Shown) -> None:
        """Click on a kanji, and no dictionary knows any of the word's kanji: said, rather than nothing at all."""
        shown.kanji_open = False
        self.overlay.show_banner(tr("No reading of these kanji found. They come from a kanji dictionary "
                                    "(KANJIDIC): Settings › Dictionaries."), 4000)

    def _cached_kanji(self, shown: Shown) -> Optional[dict[str, dict]]:
        chars = kanji_chars(shown.word[0])
        if any(c not in self.kanji_cache for c in chars):
            return None
        return {c: self.kanji_cache[c] for c in chars if self.kanji_cache[c]}

    def _load_kanji(self, shown: Shown) -> None:
        chars = [c for c in kanji_chars(shown.word[0]) if c not in self.kanji_cache]
        source = self._source

        def task() -> None:
            found: dict[str, Optional[dict]] = {}
            for c in chars:
                try:
                    entries = self.yomitan.kanji_entries(c)
                except Exception:  # noqa: BLE001 — Yomitan unreachable: retried at the next click
                    continue
                found[c] = entries[0] if entries else None
            self.bridge.kanji_done.emit(shown, found, source)
        self.lookup_pool.submit(task)

    def _on_kanji_done(self, shown: Shown, found: dict, source: Optional[int] = None) -> None:
        if source in (None, self._source):   # otherwise: readings of the dictionaries used before
            self.kanji_cache.update(found)
        shown.kanji = self._cached_kanji(shown)
        if shown.kanji is None:
            # some are missing: Yomitan dropped out on the way (asked again at the next click), or the wheel has
            # changed the word meanwhile (its own readings are on their way: those of another word are not for it)
            shown.kanji = {c: found[c] for c in kanji_chars(shown.word[0]) if found.get(c)} or None
        if self.shown is not shown or not self.active or not shown.kanji_open:
            return
        if shown.kanji:
            self._render(shown)
        elif shown.kanji is not None and not self.s.kanji_always:
            self._no_kanji_readings(shown)

    # ------------------------------------------------------------ pronunciation
    def play_word_audio(self) -> None:
        """▶ button: pronunciation of the word (JapanesePod101), downloaded in a thread, then played by the system."""
        shown = self.shown
        if shown is None or not self.active:
            return
        term, reading, _ = AnkiAdder.word_of(shown.entries)

        def task() -> None:
            from .audio import audio_file, word_audio
            try:
                status, data = word_audio(term, reading)
                path = str(audio_file(term, reading, data)) if data else ""
            except Exception as e:  # noqa: BLE001 — temporary folder not writable…
                log.warning("word audio: %s", e)
                status, path = "error", ""
            self.bridge.audio_ready.emit(shown, status, path)
        self.audio_pool.submit(task)

    def _on_audio_ready(self, shown: Shown, status: str, path: str) -> None:
        from .audio import MISSING, UNREACHABLE
        if path and play_audio(Path(path)):
            return
        if status == MISSING:
            text = tr("No recording of this word on JapanesePod101.")
        elif status == UNREACHABLE:
            text = tr("JapanesePod101 does not answer: check the Internet connection.")
        else:
            text = tr("The pronunciation could not be played.")
        log.info("word audio of %s: %s", shown.word[0], status)
        if self.active and self.shown is shown:
            self.overlay.show_banner(text, 3000)

    # ------------------------------------------------------------ Anki
    def _refresh_known(self, force: bool = True, partial: bool = False) -> None:
        """(Re)reads the Anki collection to know which words are already there (worker thread); `partial`: only
        the notes added since the last read."""
        n = self.adder.refresh_known(force, partial)
        if n is not None:
            self.anki_known.clear()   # words checked one by one: against the new index at the next hover
            log.info("words already in Anki: %d spellings (%d notes)", n, self.adder.known.notes)

    def _probe_task(self, shown: Shown) -> None:
        if shown is not self.shown:  # the mouse is already on another word
            return
        if time.monotonic() < self._anki_down_until:  # Anki closed a moment ago: no new attempt at each word
            return
        term, reading, usually_kana = AnkiAdder.word_of(shown.entries)
        result = self.adder.probe(term, reading, usually_kana)
        if result.status == "error":  # Anki closed, for example: don't clutter the card
            self._anki_down_until = time.monotonic() + ANKI_RETRY_S
            result = AnkiResult("absent")
        self.bridge.anki_done.emit(shown, result, (term, reading))

    def _dup_message(self, decks: list[str]) -> str:
        key = key_label(self.s.anki_hotkey)
        if not decks:
            return tr("already in Anki — {key} or ＋ again to add anyway").format(key=key)
        return tr("already in Anki ({deck}) — {key} or ＋ again to add anyway").format(deck=deck_names(decks), key=key)

    def add_to_anki(self, again: bool = False, kana: bool = False) -> None:
        """`again`: a word already there, asked for by a click on ✓ (which shows two ＋ by then): no warning first.
        `kana`: click on あ, a card with the word in kana; the word being there in kanji does not matter then."""
        shown = self.shown
        if shown is None or not self.active:
            return
        prev = shown.anki
        if prev and (prev.status == "adding" or (prev.status == "added" and not again and (prev.kana or not kana))):
            return   # (a double click on あ comes here too)
        if prev and prev.status == "present" and prev.source and not again and not kana:
            # already in the collection: first press = warning, the next one adds it anyway
            shown.anki = AnkiResult("duplicate", source=prev.source, forceable=True,
                                    message=self._dup_message(prev.decks), note_ids=prev.note_ids, decks=prev.decks, kana=prev.kana)
            self._render(shown)
            return
        force = again or bool(prev and (kana or (prev.status == "duplicate" and prev.forceable)))
        earlier = list(prev.note_ids) if prev else []
        shown.anki = AnkiResult("adding", note_ids=earlier, kana=bool(prev and prev.kana))
        self._render(shown)
        # the word of the card now: the wheel may change it before Anki answers
        entries, word, length = shown.entries, shown.word, match_length(shown.entries)

        # another match chosen (Shift+Q / Shift+D): Yomitan must look up exactly that text
        lookup = shown.text if shown.entries[0] is shown.all_entries[0] else shown.text[:length]
        # sentence the OCR cut into two paragraphs (slightly wide line spacing): glued back together
        block, offset = shown.hit.block, shown.hit.offset
        if self.page is not None and block in self.page.blocks:
            block, offset = sentence_context(self.page.blocks, block, offset, SENTENCE_REACH)

        def task() -> None:
            try:
                result = self.adder.add(lookup, block, offset, length, entries, force=force, kana=kana)
            except Exception as e:  # noqa: BLE001 — unexpected: the card says so instead of staying on "…"
                log.exception("adding to Anki")
                result = AnkiResult("error", str(e))
            if result.status == "added":
                # forced addition of a word already there: ↗ will show the new note and the old ones
                result.note_ids += [i for i in earlier if i not in result.note_ids]
            self.bridge.anki_done.emit(shown, result, word)
        self.anki_pool.submit(task)

    def _on_anki_done(self, shown: Shown, result: AnkiResult, word: Optional[tuple[str, str]] = None) -> None:
        """`word`: the one asked about. The card may show another one by now (wheel): ✓ is not for it."""
        word = word or shown.word
        current = word == shown.word
        if result.status == "duplicate" and result.forceable:
            result.message = self._dup_message(result.decks)
        elif result.status == "present":
            result.message = deck_names(result.decks)
        if result.status in ("added", "present") or (result.status == "duplicate" and not result.forceable):
            self.anki_known[word] = AnkiResult(
                "present", source=result.source, message=deck_names(result.decks),
                note_ids=list(result.note_ids), decks=list(result.decks), kana=result.kana)
        if result.status == "added":
            log.info("Anki card added: %s (%s)", word[0], result.deck)
        elif result.status == "error":
            log.warning("Anki: %s", result.message)
            if not (current and self.shown is shown and self.active):   # the card that would say so is gone
                self.notify(tr("“{word}” was not added to Anki: {error}").format(
                    word=word[0], error=result.message), error=True)
        if not current:
            return
        if result.status == "absent":
            result = None
        if shown.anki is not None and shown.anki.status == "adding" and (
                result is None or result.status == "present"):
            return   # the earlier check answers while the word is being added: the addition has the last word
        shown.anki = result
        if self.shown is shown and self.active:
            self._render(shown)

    def open_in_anki(self) -> None:
        """↗ button: shows in Anki's browser the note(s) that already contain the word."""
        shown = self.shown
        if shown is None or not self.active or not (shown.anki and shown.anki.note_ids):
            return
        note_ids = list(shown.anki.note_ids)
        allow_foreground()  # the card was just clicked: it can let Anki come to the front

        def task() -> None:
            try:
                self.bridge.anki_opened.emit(shown, self.adder.open_in_anki(note_ids), "")
            except Exception as e:  # noqa: BLE001 — Anki closed…
                self.bridge.anki_opened.emit(shown, 0, str(e))
        self.anki_pool.submit(task)

    def _on_anki_opened(self, shown: Shown, cards: int, error: str) -> None:
        if error:
            log.warning("opening in Anki: %s", error)
            if self.active:
                self.overlay.show_banner(error, 5000)
            return
        if not cards:  # note deleted since: read the collection again, then check the word again
            log.info("note not found in Anki: %s", shown.word[0])
            self.anki_known.pop(shown.word, None)
            self.anki_pool.submit(self._refresh_known, True)
            if self.active and self.shown is shown:
                self.overlay.show_banner(tr("This note is no longer in Anki."), 4000)
                shown.anki = None
                self._render(shown)
                self.anki_pool.submit(self._probe_task, shown)
            return
        log.info("opened in Anki: %s (%d card(s))", shown.word[0], cards)
        if self.active:
            self._close_but_stay_linked()  # Anki comes to the front: the overlay, always on top, would be in the way
