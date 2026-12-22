"""Dictionary database: nobody waits for an import, the disk space comes back, a killed import leaves nothing."""
from __future__ import annotations

import sqlite3
import threading
import time
import zipfile

import pytest
from test_dictionary import KANJI, TERMS, make_zip

from uyomi.dictionary import LocalDictionary, LocalDictionaryError
from uyomi.dictionary import store as store_mod


def banks_zip(path, title, banks=3, rows=40, size=0):
    import json
    import random
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("index.json", json.dumps({"title": title, "revision": "1", "format": 3}))
        for b in range(banks):
            z.writestr(f"term_bank_{b + 1}.json", json.dumps(
                [[f"語{b}-{i}", "", "", "", 0, [f"{b}-{i} " + random.Random(b * rows + i).randbytes(size).hex()],
                  i, ""] for i in range(rows)]))
    return path


@pytest.fixture
def local(tmp_path):
    d = LocalDictionary(tmp_path / "db" / "dict.sqlite")
    d.store.import_zip(make_zip(tmp_path / "a.zip", "A", TERMS))
    yield d
    d.store.close()


def elsewhere(work):
    """`work()` in a new thread (its own connection): (what it returned, seconds)."""
    out = {}

    def run():
        t = time.perf_counter()
        try:
            out["value"] = work()
        except Exception as e:  # noqa: BLE001 — shown by the assertion
            out["value"] = e
        out["seconds"] = time.perf_counter() - t
    thread = threading.Thread(target=run)
    thread.start()
    thread.join(20)
    assert not thread.is_alive(), "still waiting for the import"
    return out["value"], out["seconds"]


def test_lookups_and_settings_do_not_wait_for_an_import(local, tmp_path):
    """The import is stopped in its middle: reading, turning off, reordering… from other threads answer meanwhile."""
    middle, go_on = threading.Event(), threading.Event()

    def progress(i, n):
        if i == 2:
            middle.set()
            assert go_on.wait(20)
    path = banks_zip(tmp_path / "big.zip", "Big")
    importing = threading.Thread(target=lambda: local.store.import_zip(path, progress=progress))
    importing.start()
    try:
        assert middle.wait(10)
        titles, listed = elsewhere(lambda: [d.title for d in local.dictionaries()])
        found, looked = elsewhere(lambda: local.term_entries("食べる"))
        _, turned_off = elsewhere(lambda: local.store.set_enabled("A", False))
        _, reordered = elsewhere(lambda: local.store.reorder(["A"]))
        assert titles == ["A"] and found                    # half imported: neither listed nor searched
        assert max(listed, looked, turned_off, reordered) < 1.0
        assert local.store.find_terms(["語0-1"]) == []
    finally:
        go_on.set()
        importing.join(20)
    assert [(d.title, d.enabled) for d in local.dictionaries()] == [("A", False), ("Big", True)]
    assert local.store.find_terms(["語0-1"])


def rows_of(store, table="terms"):
    return store.connect().execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_an_import_that_fails_or_is_cancelled_leaves_nothing(local, tmp_path):
    before = rows_of(local.store)

    def cancel(i, n):
        if i == 2:
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        local.store.import_zip(banks_zip(tmp_path / "b.zip", "A"), progress=cancel)
    assert [d.title for d in local.dictionaries()] == ["A"] and rows_of(local.store) == before
    assert local.term_entries("食べる")                      # the edition it would have replaced is still there
    assert rows_of(local.store, "unfinished") == 0


def test_what_a_killed_import_left_goes_away_at_the_next_start(local, tmp_path, monkeypatch):
    store = local.store
    before = rows_of(store)
    monkeypatch.setattr(store, "_purge", lambda did: None)          # killed: nothing is undone
    with pytest.raises(ZeroDivisionError):
        store.import_zip(banks_zip(tmp_path / "b.zip", "B"), progress=lambda i, n: 1 / 0)
    monkeypatch.undo()
    assert rows_of(store) > before and [d.title for d in store.dictionaries()] == ["A"]
    store.tidy()                                                     # perhaps still running, in another program
    assert rows_of(store) > before
    now = time.time()
    monkeypatch.setattr(store_mod.time, "time", lambda: now + 3600)
    store.tidy()
    assert rows_of(store) == before and rows_of(store, "unfinished") == 0


def test_a_new_dictionary_never_takes_the_rows_of_a_killed_import(local, tmp_path, monkeypatch):
    monkeypatch.setattr(local.store, "_purge", lambda did: None)
    with pytest.raises(ZeroDivisionError):
        local.store.import_zip(banks_zip(tmp_path / "b.zip", "B"), progress=lambda i, n: 1 / 0)
    monkeypatch.undo()
    local.store.import_zip(make_zip(tmp_path / "k.zip", "K", kanji=KANJI))
    assert local.store.find_terms(["語0-1"]) == []


def files(store):
    return sum(p.stat().st_size for p in store.path.parent.iterdir())


def test_the_disk_space_comes_back(local, tmp_path):
    small = files(local.store)
    local.store.import_zip(banks_zip(tmp_path / "big.zip", "Big [2026-01-01]", banks=6, rows=3000, size=150))
    wal = local.store.path.with_name("dict.sqlite-wal")
    big = files(local.store)
    assert big > small + 3_000_000 and wal.stat().st_size == 0       # the log does not keep the import a second time
    local.store.import_zip(banks_zip(tmp_path / "big2.zip", "Big [2026-02-01]", banks=6, rows=3000, size=150))
    assert files(local.store) < big * 1.2                            # the older edition no longer takes any room
    assert local.store.remove("Big [2026-02-01]")
    assert files(local.store) < small + 200_000


def test_connecting_writes_nothing_once_the_database_is_ready(local):
    """A new thread's first lookup must not need the write lock (held by an import of an earlier version, or by the
    `dict --import` command)."""
    other = sqlite3.connect(local.store.path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        found, seconds = elsewhere(lambda: local.term_entries("食べる"))
        assert found and not isinstance(found, Exception) and seconds < 1.0
    finally:
        other.execute("ROLLBACK")
        other.close()


def test_a_database_of_version_1_2_0_is_taken_over(tmp_path):
    path = tmp_path / "dict.sqlite"
    d = LocalDictionary(path)
    d.store.import_zip(make_zip(tmp_path / "a.zip", "A", TERMS))
    conn = d.store.connect()
    conn.execute("DROP TABLE unfinished")
    conn.execute("PRAGMA user_version = 1")
    d.store.close()
    d = LocalDictionary(path)
    assert d.term_entries("食べる")
    d.store.tidy()
    d.store.import_zip(make_zip(tmp_path / "k.zip", "K", kanji=KANJI))
    assert [x.title for x in d.dictionaries()] == ["A", "K"]
    d.store.close()


def test_a_damaged_database_is_set_aside_by_the_next_import(tmp_path):
    path = tmp_path / "dict.sqlite"
    path.write_bytes(b"not a database at all" * 100)
    d = LocalDictionary(path)
    assert not d.listening()
    with pytest.raises(LocalDictionaryError):
        d.term_entries("食べる")
    d.store.import_zip(make_zip(tmp_path / "a.zip", "A", TERMS))
    assert d.term_entries("食べる") and path.with_name("dict.sqlite.damaged").is_file()
    d.store.close()


def test_words_looked_up_during_the_first_install_are_told_so(tmp_path):
    d = LocalDictionary(tmp_path / "dict.sqlite")
    with pytest.raises(LocalDictionaryError, match="importez-en un"):
        d.term_entries("食べる")
    d.installing = True
    with pytest.raises(LocalDictionaryError, match="en cours d'installation"):
        d.term_entries("食べる")
