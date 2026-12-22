"""Files that Uyomi writes for Windows (checked on any system, except running them)."""
import importlib
import subprocess
import sys
import types
from pathlib import Path

import pytest

from uyomi.native.windows import ocr


@pytest.fixture
def browsers(monkeypatch):
    if sys.platform != "win32":
        monkeypatch.setitem(sys.modules, "winreg", types.ModuleType("winreg"))
        monkeypatch.delitem(sys.modules, "uyomi.native.windows.browsers", raising=False)
    yield importlib.import_module("uyomi.native.windows.browsers")
    if sys.platform != "win32":
        sys.modules.pop("uyomi.native.windows.browsers", None)


def snipping_tool(folder: Path, monkeypatch) -> Path:
    tool = folder / "SnippingTool"
    tool.mkdir()
    for name in ocr.ONEOCR_FILES:
        (tool / name).write_bytes(name.encode() * 1000)
    monkeypatch.setattr(ocr, "ONEOCR_DIR", folder / "copy")
    monkeypatch.setattr(ocr, "snipping_tool_reads_text", lambda: True)
    monkeypatch.setattr(ocr.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=str(folder)))
    return tool


def test_a_copy_of_the_engine_cut_short_is_done_again(tmp_path, monkeypatch):
    """Full disk, PC turned off: the half-written file passed for the engine, which then never started again."""
    snipping_tool(tmp_path, monkeypatch)
    real = ocr.shutil.copy2

    def cut(src, dst):
        real(src, dst)
        Path(dst).write_bytes(b"half")
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(ocr.shutil, "copy2", cut)
    with pytest.raises(ocr.OcrError):
        ocr.ensure_oneocr_files()
    assert not ocr.oneocr_present() and not (ocr.ONEOCR_DIR / ocr.ONEOCR_FILES[0]).exists()
    monkeypatch.setattr(ocr.shutil, "copy2", real)
    ocr.ensure_oneocr_files()
    assert {p.name: p.stat().st_size for p in ocr.ONEOCR_DIR.iterdir()} == {
        name: 1000 * len(name) for name in ocr.ONEOCR_FILES}


def test_the_launcher_says_when_its_path_is_not_plain_english(browsers):
    plain = browsers.launcher_text(Path("C:/Uyomi/python.exe"))
    assert plain.splitlines()[1:] == ['"%s" -u -m uyomi bridge' % Path("C:/Uyomi/python.exe")]
    assert "chcp 65001" in browsers.launcher_text(Path("C:/Users/Élodie/python.exe")).splitlines()[1]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_launcher_runs_from_a_folder_with_an_accent(browsers, tmp_path):
    folder = tmp_path / "Élodie 日本"
    folder.mkdir()
    (folder / "python.cmd").write_text("@echo started\r\n", encoding="ascii")
    launcher = tmp_path / "yomitan_bridge.bat"
    launcher.write_text(browsers.launcher_text(folder / "python.cmd"), encoding="utf-8", newline="")
    out = subprocess.run(["cmd", "/c", str(launcher)], capture_output=True, timeout=30,
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
    assert out.strip() == b"started"                 # and nothing else: it is the channel to the browser
