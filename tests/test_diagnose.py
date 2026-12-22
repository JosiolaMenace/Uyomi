"""Diagnostic for bug reports: complete, but with nothing of what is read nor the user name."""
import sys
from pathlib import Path

from uyomi import diagnose


def test_report_lists_the_installation_without_personal_data(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\Someone\AppData\Local")
    assert diagnose._short(r"C:\Users\Someone\AppData\Local\Uyomi\logs") == r"%LOCALAPPDATA%\Uyomi\logs"
    line = r"INFO Anki card added: 削除 (Japanese::Vocab) C:\Users\Someone\AppData\Local\x"
    assert diagnose._redact(line) == r"INFO Anki card added: … (Japanese::Vocab) %LOCALAPPDATA%\x"
    for word in ("𠮟る", "Ｔシャツ", "ｶﾞｽ", "佐々木", "ガス"):      # rare kanji, full-width letter, half-width kana…
        assert diagnose._redact(f"word audio of {word}: ok") == "word audio of …: ok"
    text = diagnose.report()
    ocr = "OCR: OneOCR" if sys.platform == "win32" else "OCR: Live Text"
    for needed in ("Uyomi ", "Interface language:", ocr, "Yomitan: API", "Anki: AnkiConnect"):
        assert needed in text
    assert str(Path.home()) not in text                                  # nor the user name
    out = tmp_path / "diagnostic.txt"
    assert diagnose.main(str(out)) == 0 and out.read_text(encoding="utf-8").startswith("Uyomi ")


def test_tray_menu_copies_the_diagnostic(monkeypatch):
    from uyomi.app import App
    app = App.__new__(App)
    copied, notes = [], []
    monkeypatch.setattr(App, "_set_clipboard", staticmethod(lambda text: copied.append(text)))
    app.notify = lambda text, error=False: notes.append(text)
    app.copy_diagnostic()
    assert copied[0].startswith("Uyomi ") and notes and "Diagnostic copié" in notes[0]
