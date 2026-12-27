"""Windows' built-in OCR: automatic fallback when OneOCR (Snipping Tool) is missing."""
import subprocess
import sys
import types

import pytest
from PIL import Image, ImageDraw, ImageFont

pytest.importorskip("winreg")                                              # Windows only
from uyomi.engines import OcrError, open_engine                          # noqa: E402
from uyomi.native.windows import ocr as engines                          # noqa: E402
from uyomi.native.windows.ocr import windows_ocr_available                # noqa: E402
from uyomi.layout import build_page                                         # noqa: E402

FONT = "C:/Windows/Fonts/YuGothM.ttc"


@pytest.mark.skipif(not windows_ocr_available(), reason="Windows' Japanese OCR missing")
def test_windows_ocr_reads_japanese_with_character_boxes():
    img = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(img).text((40, 60), "日本語の勉強は楽しいです。", fill="black", font=ImageFont.truetype(FONT, 48))
    raw = engines.WindowsOcrEngine().recognize(img)
    page = build_page(raw, img.width, img.height)
    text = "".join(b.text for b in page.blocks)
    assert "日本語の勉強は楽しい" in text and " " not in text          # no spaces between Japanese words
    first = page.blocks[0].chars[0]
    assert 30 < first.box.cx < 110 and 60 < first.box.cy < 140          # boxes in the image's frame


def test_latin_words_keep_their_spaces_japanese_ones_do_not():
    assert engines._joins_with_space("Hello", "world") and not engines._joins_with_space("日本", "語")
    assert not engines._joins_with_space("", "x")


def test_missing_oneocr_falls_back_to_windows_then_reports_both_reasons(monkeypatch):
    def no_oneocr():
        raise OcrError("Outil Capture introuvable.")

    class FakeWindows:
        name = "windows"

    monkeypatch.setitem(engines.ENGINES, "oneocr", no_oneocr)
    monkeypatch.setitem(engines.ENGINES, "windows", FakeWindows)
    engine, why = open_engine("oneocr")
    assert isinstance(engine, FakeWindows) and why == "Outil Capture introuvable."

    def no_windows():
        raise OcrError("Japonais absent.")
    monkeypatch.setitem(engines.ENGINES, "windows", no_windows)
    with pytest.raises(OcrError, match="Outil Capture introuvable. Japonais absent."):
        open_engine("oneocr")
    with pytest.raises(OcrError):
        open_engine("windows")                                              # explicitly requested: no fallback


def test_an_engine_this_system_does_not_have_gives_its_best_one_silently(monkeypatch):
    class FakeBest:
        name = "oneocr"

    monkeypatch.setitem(engines.ENGINES, "oneocr", FakeBest)
    engine, why = open_engine("vision")                                     # setting coming from another system
    assert isinstance(engine, FakeBest) and why is None


def test_an_old_snipping_tool_without_ocr_gets_a_clear_message(tmp_path, monkeypatch):
    import subprocess

    (tmp_path / "SnippingTool").mkdir()                                      # installed, but without oneocr.dll
    monkeypatch.setattr(engines, "ONEOCR_DIR", tmp_path / "copy")
    monkeypatch.setattr(engines.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=str(tmp_path)))
    with pytest.raises(engines.OcrError, match="Microsoft Store"):
        engines.ensure_oneocr_files()
    assert not (tmp_path / "copy").exists()


def test_an_engine_that_crashes_while_starting_is_tried_once_more(monkeypatch):
    starts = []

    class Flaky:
        name = "oneocr"

        def __init__(self):
            starts.append(1)
            if len(starts) == 1:
                raise engines.EngineStartError("OneOCR could not start: access violation")

    class FakeWindows:
        name = "windows"

    import uyomi.engines as core
    monkeypatch.setattr(core, "START_RETRY_DELAY", 0)
    monkeypatch.setitem(engines.ENGINES, "oneocr", Flaky)
    monkeypatch.setitem(engines.ENGINES, "windows", FakeWindows)
    engine, why = open_engine("oneocr")
    assert isinstance(engine, Flaky) and why is None and len(starts) == 2   # second try: no fallback

    def crashes():
        raise engines.EngineStartError("access violation")
    monkeypatch.setitem(engines.ENGINES, "oneocr", crashes)
    engine, why = open_engine("oneocr")
    assert isinstance(engine, FakeWindows) and "access violation" in why    # crashes twice: the fallback reads


def run_preferring_system32(code: str) -> int:
    """Exit code of a Python started as the installer starts Uyomi: libraries looked for in System32 first (the
    rule must be there from the start: set by the program itself, it changes nothing)."""
    import ctypes
    from ctypes import wintypes as w

    class StartupInfoEx(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("names", w.LPWSTR * 3), ("numbers", w.DWORD * 8), ("words", w.WORD * 2),
                    ("reserved", ctypes.c_void_p), ("std", w.HANDLE * 3), ("attributes", ctypes.c_void_p)]

    class ProcessInfo(ctypes.Structure):
        _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    size = ctypes.c_size_t()
    k.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))
    attributes = ctypes.create_string_buffer(size.value)
    policy = ctypes.c_uint64(1 << 60)   # PROCESS_CREATION_MITIGATION_POLICY_IMAGE_LOAD_PREFER_SYSTEM32_ALWAYS_ON
    assert k.InitializeProcThreadAttributeList(attributes, 1, 0, ctypes.byref(size))
    assert k.UpdateProcThreadAttribute(attributes, 0, ctypes.c_size_t(0x20007), ctypes.byref(policy),
                                       ctypes.c_size_t(8), None, None)
    start, info = StartupInfoEx(), ProcessInfo()
    start.cb, start.attributes = ctypes.sizeof(start), ctypes.addressof(attributes)
    command = ctypes.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-c", code]))
    extended, no_window = 0x80000, 0x08000000
    if not k.CreateProcessW(None, command, None, None, False, extended | no_window, None, None,
                            ctypes.byref(start), ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    process = w.HANDLE(info.process)
    try:
        if k.WaitForSingleObject(process, 60000) != 0:
            k.TerminateProcess(process, 1)
            pytest.fail("no answer after 60 s")
        result = w.DWORD()
        k.GetExitCodeProcess(process, ctypes.byref(result))
        return result.value
    finally:
        k.CloseHandle(process)
        k.CloseHandle(w.HANDLE(info.thread))


@pytest.mark.skipif(not engines.oneocr_present(), reason="Snipping Tool's files missing")
def test_oneocr_starts_when_the_installer_starts_uyomi():
    code = "import os; from uyomi.native.windows.ocr import OneOcrEngine; OneOcrEngine(); os._exit(42)"
    assert run_preferring_system32(code) == 42


def test_snipping_tool_onnxruntime_is_loaded_before_oneocr(monkeypatch, tmp_path):
    order = []
    monkeypatch.setattr(engines, "ONEOCR_DIR", tmp_path)
    monkeypatch.setattr(engines, "ensure_oneocr_files", lambda: None)
    monkeypatch.setattr(engines.ctypes, "WinDLL", lambda path: order.append(path))
    fake = types.SimpleNamespace(OcrEngine=lambda: order.append("oneocr"))
    monkeypatch.setitem(sys.modules, "oneocr", fake)
    engines.OneOcrEngine()
    assert order == [str(tmp_path / "onnxruntime.dll"), "oneocr"]
