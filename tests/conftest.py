"""The tests check the interface texts in French, whatever the PC's Windows language, and never touch the
user's own imported dictionaries."""
import pytest

from uyomi.i18n import set_language


@pytest.fixture(autouse=True)
def french_interface():
    set_language("fr")
    yield
    set_language("fr")


@pytest.fixture(autouse=True)
def temporary_dictionaries(tmp_path, monkeypatch):
    """The built-in dictionary opened without a path (settings window, app) lives in the test's own folder."""
    from uyomi import source
    from uyomi.dictionary import local
    monkeypatch.setattr(local, "default_path", lambda: tmp_path / "default_dictionaries.sqlite")
    monkeypatch.setattr(source, "_local", None)


@pytest.fixture(autouse=True)
def no_move_of_real_folders(monkeypatch):
    """Settings.load() and run() move the folders of the former name (Ukiyomi): never the user's own during a test
    (test_rename.py tests the move on temporary folders)."""
    from uyomi import app, config
    monkeypatch.setattr(config, "migrate_renamed", lambda *a, **k: False)
    monkeypatch.setattr(app, "migrate_renamed", lambda *a, **k: False)
