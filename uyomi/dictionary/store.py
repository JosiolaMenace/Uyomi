"""SQLite database of the imported dictionaries (.zip files in Yomitan's format).

A Yomitan .zip contains index.json and JSON "banks": term_bank_*.json (words), term_meta_bank_*.json
(frequencies), kanji_bank_*.json, tag_bank_*.json. They are stored in a database of the settings folder, with
indexes on the written form and the reading. The definitions (often bulky "structured content") are
compressed there.

Nobody waits for an import: each bank is stored in a short transaction of its own, under a number that is not in
the list of dictionaries yet, so neither listed nor searched. The last transaction puts it in the list, in the place
of its older edition. `unfinished` keeps the numbers whose rows are to be deleted: an import under way (cancelled,
failed or killed, it leaves nothing), a dictionary removed or replaced.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import threading
import time
import zipfile
import zlib
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from ..i18n import tr

SCHEMA_VERSION = 2   # 2: table "unfinished" (Uyomi 1.2.0 and earlier can still use the database)
SCHEMA = """
CREATE TABLE IF NOT EXISTS dictionaries (
    id INTEGER PRIMARY KEY, title TEXT UNIQUE NOT NULL, revision TEXT, priority INTEGER NOT NULL,
    frequency_mode TEXT, terms INTEGER DEFAULT 0, meta INTEGER DEFAULT 0, kanji INTEGER DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY, dict INTEGER NOT NULL, expression TEXT NOT NULL, reading TEXT NOT NULL,
    definition_tags TEXT, rules TEXT, score INTEGER, glossary BLOB, sequence INTEGER, term_tags TEXT);
CREATE INDEX IF NOT EXISTS terms_expression ON terms(expression);
CREATE INDEX IF NOT EXISTS terms_reading ON terms(reading);
CREATE TABLE IF NOT EXISTS term_meta (
    dict INTEGER NOT NULL, expression TEXT NOT NULL, mode TEXT NOT NULL, data TEXT);
CREATE INDEX IF NOT EXISTS term_meta_expression ON term_meta(expression);
CREATE TABLE IF NOT EXISTS kanji (
    dict INTEGER NOT NULL, character TEXT NOT NULL, onyomi TEXT, kunyomi TEXT, tags TEXT, meanings TEXT,
    stats TEXT);
CREATE INDEX IF NOT EXISTS kanji_character ON kanji(character);
CREATE TABLE IF NOT EXISTS tags (
    dict INTEGER NOT NULL, name TEXT NOT NULL, category TEXT, sort INTEGER, notes TEXT, score INTEGER);
CREATE TABLE IF NOT EXISTS unfinished (dict INTEGER PRIMARY KEY, seen REAL NOT NULL);
"""
CONTENT = ("terms", "term_meta", "kanji", "tags")   # tables with the rows of the dictionaries (column "dict")
BANK = re.compile(r"^(term_bank|term_meta_bank|kanji_bank|tag_bank)_\d+\.json$")
# half of a character written on two codes (𠮟 is \\ud842\\udf9f): left by a tool that cut a text, and refused by SQLite
HALF = re.compile(r"\\u[dD][89abAB][0-9a-fA-F]{2}(?!\\u[dD][c-fC-F][0-9a-fA-F]{2})"
                  r"|(?<!\\u[dD][89abAB][0-9a-fA-F]{2})\\u[dD][c-fC-F][0-9a-fA-F]{2}")
DATED = re.compile(r"\s*\[v?\d[\d.\-/_]*\]\s*$")   # date or version at the end of a title
PURGE_ROWS = 60_000                  # rows deleted per transaction (0.2 s)
MAX_BANK_BYTES = 256 * 1024 * 1024   # largest uncompressed size of a file of the .zip (Jitendex: a few MB)
STALE_S = 600.0          # an import that has stored nothing for this long was killed: its rows can be deleted
MIN_FREE_BYTES, MIN_FREE_SHARE = 1_000_000, 0.1   # unused space of the file from which it is worth rewriting it

log = logging.getLogger(__name__)


class DictionaryImportError(ValueError):
    """The file is not a readable Yomitan dictionary; the message, for the user, says why ("words.zip: not imported
    (…)")."""


@dataclass
class DictionaryInfo:
    id: int
    title: str
    revision: str
    priority: int
    terms: int
    meta: int
    kanji: int
    enabled: bool
    frequency_mode: str = ""

    @property
    def kind(self) -> str:
        """"terms", "frequency", "kanji" (or "tags"): main content of the dictionary."""
        if self.terms:
            return "terms"
        if self.meta:
            return "frequency"
        return "kanji" if self.kanji else "tags"


def pack(value) -> bytes:
    return zlib.compress(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6)


def unpack(blob: Optional[bytes]):
    return json.loads(zlib.decompress(blob).decode("utf-8")) if blob else []


class Store:
    """Database access: one connection per thread (the card and Anki look up in parallel)."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._local = threading.local()
        self._write_lock = threading.Lock()
        self._opening = threading.Lock()

    def connect(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._opening:   # new database: one thread creates the tables, the others find them
                conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)   # explicit transactions
                try:
                    conn.execute("PRAGMA journal_mode = WAL")   # lookups go on during an import
                    conn.execute("PRAGMA synchronous = NORMAL")
                    # only when needed: writing waits for the import another program may be doing
                    if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                        conn.executescript(SCHEMA)
                        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                except BaseException:
                    conn.close()
                    raise
            self._local.conn = conn
        return conn

    def _write_a_lot(self) -> None:
        """This thread is about to store or delete a whole dictionary: more memory, and the log copied into the
        database less often (importing over an older edition takes 40 % less time)."""
        conn = self.connect()
        conn.execute("PRAGMA cache_size = -65536")          # 64 MB, given back when the connection closes
        conn.execute("PRAGMA wal_autocheckpoint = 16000")   # pages: 64 MB, see compact()

    def exists(self) -> bool:
        return self.path.is_file()

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # ------------------------------------------------------------ list of dictionaries
    def dictionaries(self, enabled_only: bool = False) -> list[DictionaryInfo]:
        if not self.exists():
            return []
        rows = self.connect().execute(
            "SELECT id, title, revision, priority, terms, meta, kanji, enabled, frequency_mode FROM dictionaries"
            + (" WHERE enabled = 1" if enabled_only else "") + " ORDER BY priority, id").fetchall()
        return [DictionaryInfo(r[0], r[1], r[2] or "", r[3], r[4], r[5], r[6], bool(r[7]), r[8] or "")
                for r in rows]

    @contextmanager
    def _transaction(self):
        with self._write_lock:
            conn = self.connect()
            conn.execute("BEGIN IMMEDIATE")   # the right to write asked at once, not in the middle
            try:
                yield conn
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:   # (full disk: SQLite has already undone it)
                    conn.execute("ROLLBACK")
                raise

    def remove(self, title: str) -> bool:
        """Takes a dictionary out of the list, then gives its disk space back: a few seconds for a large one, not
        for the interface's thread (see dictionary_ui.remove_dialog)."""
        if not self.exists():
            return False
        with self._transaction() as conn:
            row = conn.execute("SELECT id FROM dictionaries WHERE title = ?", (title,)).fetchone()
            if row:
                _unlist(conn, row[0])
        if row:
            self._write_a_lot()
            self._purge(row[0])
            self.compact()
        return bool(row)

    def set_enabled(self, title: str, enabled: bool) -> None:
        with self._transaction() as conn:
            conn.execute("UPDATE dictionaries SET enabled = ? WHERE title = ?", (int(enabled), title))

    def reorder(self, titles: list[str]) -> None:
        """New priority order (the first: meanings shown first, like Yomitan's order of
        dictionaries)."""
        with self._transaction() as conn:
            for i, title in enumerate(titles):
                conn.execute("UPDATE dictionaries SET priority = ? WHERE title = ?", (i, title))

    # ------------------------------------------------------------ disk space
    def _purge(self, did: int) -> None:
        """Deletes the rows of a dictionary that is not in the list (any more), a few at a time: whoever wants to
        write meanwhile (a box checked in the settings) waits for a moment, not for the whole deletion."""
        for table in CONTENT:
            low, high = self.connect().execute(
                f"SELECT MIN(rowid), MAX(rowid) FROM {table} WHERE dict = ?", (did,)).fetchone()
            while low is not None and low <= high:
                with self._transaction() as conn:
                    conn.execute(f"DELETE FROM {table} WHERE rowid BETWEEN ? AND ? AND dict = ?",
                                 (low, low + PURGE_ROWS - 1, did))
                low += PURGE_ROWS
        with self._transaction() as conn:
            conn.execute("DELETE FROM unfinished WHERE dict = ?", (did,))

    def _purge_stale(self) -> None:
        """Rows left by a program that was killed during an import or a removal."""
        for (did,) in self.connect().execute("SELECT dict FROM unfinished WHERE seen < ?",
                                             (time.time() - STALE_S,)).fetchall():
            log.info("dictionaries: rows of an unfinished import deleted")
            self._purge(did)

    def compact(self) -> None:
        """Gives the disk space back: that of the deleted rows, when there are enough of them, and the write-ahead
        log, which SQLite otherwise leaves as large as the largest import."""
        with self._write_lock:
            conn = self.connect()
            free, pages, size = (conn.execute(f"PRAGMA {name}").fetchone()[0]
                                 for name in ("freelist_count", "page_count", "page_size"))
            if free * size >= MIN_FREE_BYTES and free >= pages * MIN_FREE_SHARE:
                conn.execute("VACUUM")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()

    def tidy(self) -> None:
        """At startup, in the background (never an error: it is only about disk space)."""
        if not self.exists():
            return
        try:
            self._purge_stale()
            self.compact()
        except (OSError, sqlite3.Error) as e:
            log.warning("dictionaries: disk space not given back: %s", e)

    # ------------------------------------------------------------ import
    def import_zip(self, path: Path, progress: Optional[Callable[[int, int], None]] = None) -> DictionaryInfo:
        """Imports a Yomitan .zip; an already imported dictionary with the same title, the date aside
        ("JMdict [2026-12-09]" and "JMdict [2027-01-15]"), is replaced (and keeps its place in the order).
        `progress(done, total)`: progress, in files of the .zip."""
        try:
            zf = zipfile.ZipFile(path)
        except zipfile.BadZipFile as e:
            raise DictionaryImportError(tr("this is not a .zip file, or it is incomplete")) from e
        except OSError as e:
            raise DictionaryImportError(tr("the file cannot be opened: {error}").format(error=e.strerror or e)) from e
        with zf:
            index = _read_index(zf)
            title = str(index.get("title") or "").strip()
            if not title:
                raise DictionaryImportError(tr("this dictionary has no title"))
            banks = sorted((n for n in zf.namelist() if BANK.match(n.rsplit("/", 1)[-1])), key=_bank_order)
            if not banks:
                raise DictionaryImportError(tr("it contains no words, frequencies or kanji"))
            too_big = next((n for n in banks if zf.getinfo(n).file_size > MAX_BANK_BYTES), None)
            if too_big:   # a Yomitan bank is a few MB: beyond that, a booby-trapped or damaged file (memory)
                raise DictionaryImportError(tr("{file} is too large for a dictionary").format(file=too_big))
            self._set_aside_if_damaged()
            self._write_a_lot()
            self._purge_stale()
            did = self._reserve()
            try:
                counts = self._store_banks(zf, banks, did, progress)
                replaced = self._list(did, title, index, counts)
            except BaseException:   # damaged file, full disk, Cancel…
                self._purge(did)
                raise
        for old in replaced:
            self._purge(old)
        self.compact()
        return next(d for d in self.dictionaries() if d.title == title)

    def _set_aside_if_damaged(self) -> None:
        """A file that is no longer a database (power cut, disk error) is renamed, and a new one takes its place:
        otherwise nothing could ever be imported again."""
        try:
            self.dictionaries()
        except sqlite3.OperationalError:   # locked, read-only…: not damaged
            raise
        except sqlite3.DatabaseError as e:
            aside = self.path.with_name(self.path.name + ".damaged")
            log.warning("dictionaries: %s: set aside as %s, new database", e, aside.name)
            self.close()
            os.replace(self.path, aside)
            for suffix in ("-wal", "-shm"):
                self.path.with_name(self.path.name + suffix).unlink(missing_ok=True)

    def _reserve(self) -> int:
        """Number of the dictionary about to be imported (see `unfinished` at the top)."""
        with self._transaction() as conn:
            did = conn.execute("SELECT MAX(id) + 1 FROM (SELECT 0 AS id UNION ALL SELECT id FROM dictionaries "
                               "UNION ALL SELECT dict FROM unfinished)").fetchone()[0]
            conn.execute("INSERT INTO unfinished (dict, seen) VALUES (?, ?)", (did, time.time()))
        return did

    def _store_banks(self, zf: zipfile.ZipFile, banks: list[str], did: int, progress) -> dict[str, int]:
        counts = {"term_bank": 0, "term_meta_bank": 0, "kanji_bank": 0, "tag_bank": 0}
        for i, name in enumerate(banks):
            rows = _read_json(zf, name)
            if not isinstance(rows, list):
                raise DictionaryImportError(tr("{file} is not in Yomitan's format").format(file=name))
            kind = BANK.match(name.rsplit("/", 1)[-1]).group(1)
            sql, data = _prepare(did, kind, rows)   # the long part, outside the transaction
            with self._transaction() as conn:
                conn.executemany(sql, data)
                conn.execute("UPDATE unfinished SET seen = ? WHERE dict = ?", (time.time(), did))
            counts[kind] += len(data)
            if progress:
                progress(i + 1, len(banks))
        return counts

    def _list(self, did: int, title: str, index: dict, counts: dict[str, int]) -> list[int]:
        """The dictionary is complete: in the list from now on. Returns the numbers of its older editions, which
        are no longer there."""
        with self._transaction() as conn:
            all_ = conn.execute("SELECT id, title, priority FROM dictionaries").fetchall()
            old = [(i, p) for i, t, p in all_ if undated(t) == undated(title)]
            for i, _ in old:
                _unlist(conn, i)
            priority = min(p for _, p in old) if old else max((p for _, _, p in all_), default=-1) + 1
            conn.execute("INSERT INTO dictionaries (id, title, revision, priority, frequency_mode, terms, meta, "
                         "kanji) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (did, title, str(index.get("revision") or ""), priority,
                          str(index.get("frequencyMode") or ""), counts["term_bank"], counts["term_meta_bank"],
                          counts["kanji_bank"]))
            conn.execute("DELETE FROM unfinished WHERE dict = ?", (did,))
        return [i for i, _ in old]

    # ------------------------------------------------------------ lookup
    def find_terms(self, texts: Iterable[str]) -> list[tuple]:
        """Entries whose written form or reading equals one of the texts (enabled dictionaries only):
        (id, dict, expression, reading, definition_tags, rules, score, glossary, sequence, term_tags)."""
        texts = list(dict.fromkeys(t for t in texts if t))
        if not texts or not self.exists():
            return []
        conn, out, seen = self.connect(), [], set()
        for k in range(0, len(texts), 400):
            chunk = texts[k:k + 400]
            marks = ",".join("?" * len(chunk))
            for column in ("expression", "reading"):
                for row in conn.execute(
                        "SELECT t.id, t.dict, t.expression, t.reading, t.definition_tags, t.rules, t.score, "
                        f"t.glossary, t.sequence, t.term_tags FROM terms t JOIN dictionaries d ON d.id = t.dict "
                        f"WHERE d.enabled = 1 AND t.{column} IN ({marks})", chunk):
                    if row[0] not in seen:
                        seen.add(row[0])
                        out.append(row)
        return out

    def find_meta(self, expressions: Iterable[str]) -> list[tuple]:
        """(dict, expression, mode, data) of the enabled frequency dictionaries."""
        exprs = list(dict.fromkeys(e for e in expressions if e))
        if not exprs or not self.exists():
            return []
        marks = ",".join("?" * len(exprs))
        return self.connect().execute(
            "SELECT m.dict, m.expression, m.mode, m.data FROM term_meta m JOIN dictionaries d ON d.id = m.dict "
            f"WHERE d.enabled = 1 AND m.expression IN ({marks}) ORDER BY d.priority, d.id", exprs).fetchall()

    def frequencies(self, did: int) -> Iterable[str]:
        """The data of all the frequency rows of a dictionary (JSON)."""
        return (data for (data,) in self.connect().execute(
            "SELECT data FROM term_meta WHERE dict = ? AND mode = 'freq'", (did,)))

    def find_kanji(self, character: str) -> list[tuple]:
        if not self.exists():
            return []
        return self.connect().execute(
            "SELECT k.character, k.onyomi, k.kunyomi, k.tags, k.meanings, k.stats, d.title FROM kanji k "
            "JOIN dictionaries d ON d.id = k.dict WHERE d.enabled = 1 AND k.character = ? "
            "ORDER BY d.priority, d.id", (character,)).fetchall()


def _read_json(zf: zipfile.ZipFile, name: str):
    try:
        text = zf.read(name).decode("utf-8-sig")
        if "\\ud" in text or "\\uD" in text:
            text = HALF.sub(r"\\ufffd", text)
        return json.loads(text)
    # not JSON; damaged or cut short; protected by a password, compressed in a way Python cannot read
    except (ValueError, zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as e:
        raise DictionaryImportError(tr("{file} cannot be read: {error}").format(file=name, error=e)) from e


def _read_index(zf: zipfile.ZipFile) -> dict:
    name = next((n for n in zf.namelist() if n.rsplit("/", 1)[-1] == "index.json"), None)
    if name is None:
        raise DictionaryImportError(tr("this is not a Yomitan dictionary (no index.json)"))
    if zf.getinfo(name).file_size > MAX_BANK_BYTES:
        raise DictionaryImportError(tr("{file} is too large for a dictionary").format(file=name))
    index = _read_json(zf, name)
    if not isinstance(index, dict):
        raise DictionaryImportError(tr("{file} is not in Yomitan's format").format(file=name))
    version = index.get("format") or index.get("version") or 0
    if version not in (1, 2, 3, "1", "2", "3"):
        raise DictionaryImportError(tr("this version of Yomitan's format is not supported"))
    return index


def undated(title: str) -> str:
    """Title without the date or version number at its end: "JMdict [2026-12-09]" → "JMdict". Other brackets
    are part of the name ("Names [English]")."""
    return DATED.sub("", title) or title


def _bank_order(name: str) -> tuple[str, int]:
    base = name.rsplit("/", 1)[-1]
    kind, _, num = base[:-5].rpartition("_")
    return kind, int(num) if num.isdigit() else 0


def _unlist(conn: sqlite3.Connection, did: int) -> None:
    """Out of the list; its rows are still to be deleted (at any time: 0)."""
    conn.execute("DELETE FROM dictionaries WHERE id = ?", (did,))
    conn.execute("INSERT OR REPLACE INTO unfinished (dict, seen) VALUES (?, 0)", (did,))


def _text(value) -> str:
    return value if isinstance(value, str) else ("" if value is None else str(value))


def _prepare(did: int, kind: str, rows: list) -> tuple[str, list[tuple]]:
    """Rows of a bank, ready to be stored: (INSERT statement, values)."""
    if kind == "term_bank":
        data = []
        for r in rows:
            if not isinstance(r, list) or len(r) < 6:
                continue
            if len(r) >= 8:     # format 3: [written form, reading, tags, rules, score, meanings, sequence, term tags]
                expr, reading, dtags, rules, score, gloss, seq, ttags = r[:8]
            else:               # format 1: [written form, reading, tags, rules, score, meanings…]
                expr, reading, dtags, rules, score, gloss, seq, ttags = r[0], r[1], r[2], r[3], r[4], r[5:], None, ""
            expr = _text(expr)
            data.append((did, expr, _text(reading) or expr, _text(dtags), _text(rules), _whole(score),
                         pack(gloss if isinstance(gloss, list) else [gloss]),
                         _whole(seq, None), _text(ttags)))
        return ("INSERT INTO terms (dict, expression, reading, definition_tags, rules, score, glossary, sequence, "
                "term_tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"), data
    if kind == "term_meta_bank":
        return ("INSERT INTO term_meta (dict, expression, mode, data) VALUES (?, ?, ?, ?)",
                [(did, _text(r[0]), _text(r[1]), json.dumps(r[2], ensure_ascii=False))
                 for r in rows if isinstance(r, list) and len(r) >= 3])
    if kind == "kanji_bank":
        data = []
        for r in rows:
            if not isinstance(r, list) or len(r) < 5:
                continue
            meanings = r[4] if isinstance(r[4], list) else r[4:]
            stats = r[5] if len(r) > 5 and isinstance(r[5], dict) else {}
            data.append((did, _text(r[0]), _text(r[1]), _text(r[2]), _text(r[3]),
                         json.dumps([_text(m) for m in meanings], ensure_ascii=False),
                         json.dumps(stats, ensure_ascii=False)))
        return ("INSERT INTO kanji (dict, character, onyomi, kunyomi, tags, meanings, stats) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)"), data
    return ("INSERT INTO tags (dict, name, category, sort, notes, score) VALUES (?, ?, ?, ?, ?, ?)",
            [(did, _text(r[0]), _text(r[1]), _whole(r[2]), _text(r[3]), _whole(r[4]))
             for r in rows if isinstance(r, list) and len(r) >= 5])


def _whole(value, default: Optional[int] = 0) -> Optional[int]:
    """A number of the file as an integer SQLite can hold (JSON also allows NaN, Infinity, huge numbers)."""
    try:
        n = int(value) if isinstance(value, (int, float)) else default
    except (ValueError, OverflowError):
        return default
    return n if n is None or abs(n) < 2 ** 63 else default
