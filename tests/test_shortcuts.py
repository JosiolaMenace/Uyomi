"""Shortcuts: those of a settings file written by hand, those that would block typing, and a change while running."""
import json
import threading
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMessageBox

from uyomi.config import Settings
from uyomi.native.windows import input as windows_input


def load(tmp_path, **values):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(values), encoding="utf-8")
    return Settings.load(path)


@pytest.mark.parametrize("wrong", ["", "alt+", "alt+é", "hyper+s", "nothing", "+"])
def test_an_unknown_shortcut_in_the_file_gives_the_usual_one(tmp_path, wrong):
    """Uyomi no longer started (or had no shortcut at all) with such a file."""
    usual = Settings()
    s = load(tmp_path, hotkey=wrong, region_hotkey=wrong, anki_hotkey=wrong, close_key=wrong, anki_deck="Mine")
    assert (s.hotkey, s.region_hotkey, s.anki_hotkey, s.close_key) == (
        usual.hotkey, usual.region_hotkey, usual.anki_hotkey, usual.close_key)
    assert s.anki_deck == "Mine"                                  # the other settings are kept


def test_shortcuts_of_the_file_are_kept_when_they_exist(tmp_path):
    s = load(tmp_path, hotkey="ctrl+alt+f2", shorter_hotkey="", longer_hotkey="oops", lookup_key="shift")
    assert s.hotkey == "ctrl+alt+f2" and s.shorter_hotkey == ""   # empty: turned off by the user
    assert s.longer_hotkey == "shift+" + Settings().longer_hotkey


def test_other_wrong_values_of_the_file(tmp_path):
    s = load(tmp_path, scan_length=0, hover_delay_ms=-5, pending_dictionaries=["a.zip", 3, None])
    assert (s.scan_length, s.hover_delay_ms, s.pending_dictionaries) == (20, 200, ["a.zip"])
    assert load(tmp_path, scan_length=12).scan_length == 12


@pytest.mark.parametrize("url", ["", "yomitan", "127.0.0.1:19633", "http://", "http://127.0.0.1:port", "file:///etc"])
def test_an_address_that_is_not_one_gives_the_usual_one(tmp_path, url):
    """Every lookup failed with "unknown url type", an error that nothing caught."""
    assert load(tmp_path, yomitan_url=url).yomitan_url == Settings().yomitan_url
    assert load(tmp_path, yomitan_url="http://192.168.1.4:19633").yomitan_url == "http://192.168.1.4:19633"


def test_a_file_saved_by_notepad_is_read(tmp_path):
    """Its mark at the start of the file (BOM) made Uyomi forget all the settings."""
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"anki_deck": "日本語"}), encoding="utf-8-sig")
    assert Settings.load(path).anki_deck == "日本語"
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


@pytest.mark.parametrize("text", ['{"anki_deck": "Mine",}', "[]", ""])
def test_a_file_that_cannot_be_read_is_kept_before_being_replaced(tmp_path, text):
    path = tmp_path / "settings.json"
    path.write_text(text, encoding="utf-8")
    s = Settings.load(path)
    assert s == Settings()
    s.save(path)
    assert (tmp_path / "settings.json.damaged").read_text(encoding="utf-8") == text


def test_a_modifier_or_a_mouse_button_alone_is_not_a_shortcut_on_windows():
    """Ctrl++ typed in the settings became Ctrl alone: the screen would have been read at each press of the key."""
    for text in ("Ctrl++", "Ctrl+Shift++", "Ctrl", "Shift", "Alt+Alt"):
        assert windows_input.qt_to_spec(text) is None, text
    assert windows_input.qt_to_spec("Ctrl+Shift+F5") == "ctrl+shift+f5"


def test_a_key_used_for_typing_cannot_be_a_shortcut_active_all_the_time(monkeypatch):
    """S alone would no longer reach any program, as long as Uyomi runs."""
    from uyomi.settings_ui import SettingsDialog
    QApplication.instance() or QApplication([])
    told = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: told.append(a[2]))
    dlg = SettingsDialog(Settings(), autostart=False)
    for field in (dlg.read_key, dlg.region_key):
        before = field.keySequence()
        for keys in ("S", "Shift+S"):
            field.setKeySequence(QKeySequence(keys))
            assert not dlg._collect() and told
            told.clear()
        field.setKeySequence(QKeySequence("F8"))
        assert dlg._collect() and not told
        field.setKeySequence(before)
    dlg.anki_key.setKeySequence(QKeySequence("E"))                 # only while the overlay is shown: allowed
    assert dlg._collect() and not told
    dlg.deleteLater()
    from uyomi.config import typing_key
    assert [typing_key(k) for k in ("s", "shift+s", "space", "esc", "f8", "shift+f8", "alt+s", "ctrl+shift+s")] == [
        True, True, True, True, False, False, False, False]


def test_a_shortcut_changed_on_windows_replaces_the_former_one(monkeypatch):
    """Windows keeps both combinations when the same shortcut is registered twice (system calls replaced here)."""
    queue, there, active = [], threading.Condition(), set()

    class User32:
        def PeekMessageW(self, *a): return 0

        def PostThreadMessageW(self, _thread, message, wparam, lparam):
            with there:
                queue.append((message, wparam, lparam))
                there.notify()

        def GetMessageW(self, ref, *a):
            with there:
                there.wait_for(lambda: queue)
                msg = ref._obj
                msg.message, msg.wParam, msg.lParam = queue.pop(0)
            return int(msg.message != windows_input.WM_QUIT)

        def RegisterHotKey(self, _window, hid, mods, vk):
            active.add((hid, mods & ~windows_input.MOD_NOREPEAT, vk))
            return 1

        def UnregisterHotKey(self, _window, hid):
            active.difference_update({a for a in active if a[0] == hid})
            return 1
    monkeypatch.setattr(windows_input, "user32", User32(), raising=False)
    monkeypatch.setattr(windows_input, "kernel32", SimpleNamespace(GetCurrentThreadId=lambda: 1), raising=False)
    keys = windows_input.HotkeyThread(lambda hid: None)
    keys.start()
    assert keys.register(1, "alt+s") and keys.register(2, "alt+a") and keys.register(1, "ctrl+f2")
    assert active == {(1, windows_input.MOD_CONTROL, windows_input.VK["f2"]), (2, windows_input.MOD_ALT, ord("A"))}
    keys.stop()
    keys.join(2)
    assert not keys.is_alive() and not active
