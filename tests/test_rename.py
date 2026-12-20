"""Ukiyomi became Uyomi: what a former installation leaves behind is taken over, never lost."""
import json
import sys

import pytest

from uyomi import anki_model
from uyomi.config import OWN_FORMAT, Settings, migrate_renamed, move_folder


def test_the_former_folder_moves_whole_when_the_new_one_does_not_exist(tmp_path):
    old, new = tmp_path / "Ukiyomi", tmp_path / "Uyomi"
    (old / "logs").mkdir(parents=True)
    (old / "settings.json").write_text("{}", encoding="utf-8")
    (old / "dictionaries.sqlite").write_bytes(b"db")
    assert migrate_renamed(((old, new),))
    assert not old.exists()
    assert (new / "settings.json").exists() and (new / "dictionaries.sqlite").read_bytes() == b"db"
    assert not migrate_renamed(((old, new),))          # once only


def test_a_new_folder_already_made_by_the_log_keeps_its_files_and_gets_the_rest(tmp_path):
    old, new = tmp_path / "Ukiyomi", tmp_path / "Uyomi"
    (old / "logs").mkdir(parents=True)
    (old / "logs" / "app.log.1").write_text("old", encoding="utf-8")
    (old / "logs" / "app.log").write_text("old", encoding="utf-8")
    (old / "settings.json").write_text('{"a": 1}', encoding="utf-8")
    (new / "logs").mkdir(parents=True)
    (new / "logs" / "app.log").write_text("new", encoding="utf-8")
    assert move_folder(old, new)
    assert (new / "settings.json").read_text(encoding="utf-8") == '{"a": 1}'
    assert (new / "logs" / "app.log").read_text(encoding="utf-8") == "new"   # the one in use stays
    assert (new / "logs" / "app.log.1").exists()


def test_the_former_note_type_and_format_are_still_ours(tmp_path):
    assert "Ukiyomi" in anki_model.LEGACY_MODEL_NAMES
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"anki_format": "ukiyomi"}), encoding="utf-8")
    assert Settings.load(path).anki_format == OWN_FORMAT


@pytest.mark.skipif(sys.platform != "darwin", reason="Mac login item")
def test_mac_the_login_item_of_the_former_name_becomes_uyomis(tmp_path):
    from uyomi.native.macos import system
    path, legacy = tmp_path / "uyomi.plist", tmp_path / "ukiyomi.plist"
    legacy.write_text("old", encoding="utf-8")
    assert system.refresh_autostart(path, legacy)
    assert path.exists() and not legacy.exists()


@pytest.mark.skipif(sys.platform != "darwin", reason="Mac browsers")
def test_mac_a_bridge_registered_from_the_former_folder_is_registered_again(tmp_path):
    from uyomi.native.macos import browsers
    home, old, new = tmp_path / "home", tmp_path / "Ukiyomi" / "yomitan_bridge", tmp_path / "Uyomi" / "yomitan_bridge"
    browsers.install_bridge(("chrome",), folder=old, python=tmp_path / "python", home=home)
    browsers.install_bridge(("firefox",), folder=tmp_path / "elsewhere", python=tmp_path / "python", home=home)
    old.rename(tmp_path / "gone")                       # the folder moved with the settings
    from uyomi import bridge
    bridge_dir = bridge.host_dir
    bridge.host_dir = lambda: new
    try:
        assert browsers.relocate_bridge(old, home=home) == ["chrome"]   # another install is left alone
    finally:
        bridge.host_dir = bridge_dir
    chrome = json.loads((browsers.hosts_dir("chrome", home) / f"{browsers.HOST_NAME}.json").read_text())
    assert chrome["path"] == str(new / browsers.LAUNCHER)
