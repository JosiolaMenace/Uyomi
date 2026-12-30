"""Automatic mode: finding the window read, its place and the window in front, with real windows (Windows)."""
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows' windows")

# a small window of another program, shown without taking the keyboard; it moves, then closes, when told to
OTHER = """
import ctypes, tkinter as tk
ctypes.windll.shcore.SetProcessDpiAwareness(2)
w = tk.Tk(); w.overrideredirect(True); w.attributes("-topmost", True); w.geometry("160x90+40+50"); w.update()
print(ctypes.windll.user32.GetAncestor(w.winfo_id(), 2), flush=True)
input(); w.geometry("160x90+240+150"); w.update(); print("moved", flush=True)
input(); w.destroy(); print("closed", flush=True); input()
"""


def test_a_window_is_found_followed_and_seen_closed():
    from uyomi.native import make_dpi_aware
    from uyomi.native.windows import input as win
    make_dpi_aware()
    other = subprocess.Popen([sys.executable, "-c", OTHER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        first = other.stdout.readline()
        if not first.strip():
            pytest.skip("no window can be opened here")
        number = int(first)

        def tell():
            other.stdin.write("\n")
            other.stdin.flush()
            return other.stdout.readline().strip()
        assert win.window_frame(number) == (40, 50, 160, 90)
        assert win.window_at(100, 90) == number and win.window_rect_at(100, 90) == (40, 50, 160, 90)
        assert win.same_window(number, number)
        assert tell() == "moved" and win.window_frame(number) == (240, 150, 160, 90)
        assert tell() == "closed" and win.window_frame(number) is None
    finally:
        other.kill()
        other.wait()


def test_the_window_in_front():
    from uyomi.native.windows import input as win
    front = win.front_window()
    assert front is None or (win.same_window(front, front) and len(win.window_frame(front)) == 4)
