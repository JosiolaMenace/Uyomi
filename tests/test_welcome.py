"""First start made simple: the basic dictionaries install by themselves, one question for a second language."""
import sys
import threading
from types import SimpleNamespace

import pytest

from uyomi import dictionary_ui
from uyomi.welcome import NO_SECOND, Installer, suggested_second_language


class FakeStore:
    def __init__(self, fail=()):
        self.imported, self.fail, self.closed = [], set(fail), 0

    def import_zip(self, path, progress=None):
        if path.name in self.fail:
            raise OSError("damaged")
        progress and progress(1, 1)
        self.imported.append(path.name)
        return SimpleNamespace(title={"JMdict_french.zip": "JMdict (French) [2025-03-17]"}.get(path.name, path.name))

    def close(self):
        self.closed += 1


@pytest.fixture
def no_network(monkeypatch):
    asked = []

    def download(name, folder, progress):
        asked.append(name)
        progress("", 5, 10)
        path = dictionary_ui.Path(folder) / name
        path.write_bytes(b"zip")
        return str(path)
    monkeypatch.setattr(dictionary_ui, "download_dictionary", download)
    return asked


def run(installer, names):
    done = threading.Event()
    result = {}
    installer.finished = lambda imported, errors: (result.update(imported=imported, errors=errors), done.set())
    installer.add(names)
    assert done.wait(10)
    return result


def test_the_basic_dictionaries_come_in_order_meanings_first(no_network):
    store = FakeStore()
    seen = []
    installer = Installer(SimpleNamespace(store=store), lambda label, i, n: seen.append(label), None)
    result = run(installer, dictionary_ui.BASE_DICTIONARIES)
    assert no_network == list(dictionary_ui.BASE_DICTIONARIES) == store.imported
    assert no_network[0] == dictionary_ui.JITENDEX              # the main dictionary of the meanings
    assert result == {"imported": list(dictionary_ui.BASE_DICTIONARIES), "errors": []}
    assert any("Jitendex" in s for s in seen) and store.closed   # progress in words; its connection closed


def test_a_file_that_fails_does_not_stop_the_others(no_network):
    store = FakeStore(fail={dictionary_ui.BCCWJ})
    result = run(Installer(SimpleNamespace(store=store), lambda *a: None, None), dictionary_ui.BASE_DICTIONARIES)
    assert store.imported == [dictionary_ui.JITENDEX, "KANJIDIC_english.zip"]
    assert len(result["errors"]) == 1 and "BCCWJ" in result["errors"][0]


def test_the_second_language_is_a_jmdict_from_jmdict_yomitan():
    assert dictionary_ui.second_language_dictionary("french") == "JMdict_french.zip"
    assert dictionary_ui.dictionary_url("JMdict_french.zip").endswith("jmdict-yomitan/releases/latest/download/"
                                                                       "JMdict_french.zip")
    assert "jitendex" in dictionary_ui.dictionary_url(dictionary_ui.JITENDEX)
    assert dictionary_ui.dictionary_label("JMdict_german.zip") == "Définitions en Deutsch (JMdict)"


def test_the_interface_language_is_offered_as_second_language():
    assert suggested_second_language("fr") == "french"
    assert suggested_second_language("en") == NO_SECOND
    assert suggested_second_language("ja") == NO_SECOND


def test_welcome_window_keeps_the_choice_shown():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from uyomi.welcome import WelcomeDialog
    dlg = WelcomeDialog(lambda: ("Téléchargement : Jitendex", 3, 10, True), "fr", "⌥S")
    assert dlg.language.currentData() == "french"
    dlg.done(0)                      # closed with the window's button: the choice shown still counts
    assert dlg.second_language == "french"


@pytest.mark.skipif(sys.platform != "darwin", reason="Mac Accessibility permission")
def test_mac_accessibility_is_asked_in_one_window_at_a_time(monkeypatch):
    from uyomi.native.macos import mouse_layer
    opened, prompts = [], []
    monkeypatch.setattr(mouse_layer, "trusted", lambda: False)
    monkeypatch.setattr(mouse_layer, "_asked_at", None)
    monkeypatch.setattr(mouse_layer, "_ax", lambda: SimpleNamespace(
        AXIsProcessTrustedWithOptions=lambda options: prompts.append(1) or False))
    import subprocess
    monkeypatch.setattr(subprocess, "Popen", lambda args: opened.append(args))
    ask = mouse_layer.MouseLayer.ask_permission
    assert ask(now=100.0) is False and prompts == [1] and opened == []    # macOS's own dialog, alone
    assert ask(now=101.0) is False and prompts == [1] and opened == []    # asked again at once: nothing more
    assert ask(now=200.0) is False and len(opened) == 1                    # later: the settings page
