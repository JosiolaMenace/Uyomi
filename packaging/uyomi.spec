# PyInstaller recipe: builds dist/Uyomi/ (Uyomi.exe, uyomi-bridge.exe and their libraries).
#
#     .venv\Scripts\python -m PyInstaller packaging\uyomi.spec --noconfirm
#
# A folder rather than a single file: fast startup, and Qt's files (LGPL) stay replaceable.
# OneOCR's files are not included: each user copies them from their own Snipping Tool.
# The license texts of everything inside go to _internal\licenses (packaging/bundle_licenses.py).
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules
from PySide6.QtCore import qVersion

sys.path.insert(0, SPECPATH)
from bundle_licenses import collect as collect_licenses  # noqa: E402

ROOT = Path(SPECPATH).parent
VERSION = re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
ICON = str(ROOT / "assets" / "uyomi.ico")

datas = [
    (str(ROOT / "assets" / "uyomi.ico"), "assets"),
    (str(ROOT / "assets" / "ui"), "assets/ui"),
    (str(ROOT / "data" / "jlpt"), "data/jlpt"),
    (str(ROOT / "uyomi" / "locale"), "uyomi/locale"),
    (str(ROOT / "uyomi" / "dictionary" / "ja_transforms.json"), "uyomi/dictionary"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY.md"), "."),
]
hidden = collect_submodules("winrt") + ["oneocr"] + collect_submodules("uyomi.native.windows")   # loaded on demand (native/__init__.py)
excludes = ["tkinter", "owocr", "torch", "matplotlib", "pytest", "PyInstaller",
            "PySide6.QtNetwork"]   # Uyomi talks to Yomitan and Anki with Python, not with Qt


def useless(dest: str) -> bool:
    """Files Uyomi never uses (about 35 MB): software OpenGL (the interface does not use
    OpenGL), Pillow's AVIF decoder, Qt's network and TLS, Qt translations other than the buttons' ones.
    Python's own OpenSSL (libssl, libcrypto) stays: the pronunciation is downloaded over HTTPS."""
    d = dest.replace("\\", "/").lower()
    name = d.rsplit("/", 1)[-1]
    if name in ("opengl32sw.dll", "qt6network.dll") or name.startswith("_avif."):
        return True
    if "/plugins/tls/" in d or "/plugins/networkinformation/" in d:
        return True
    return "pyside6/translations/" in d and not name.startswith("qtbase_")


app = Analysis([str(ROOT / "packaging" / "app_main.py")], pathex=[str(ROOT)], datas=datas, hiddenimports=hidden,
               excludes=excludes)
app.binaries = [entry for entry in app.binaries if not useless(entry[0])]
app.datas = [entry for entry in app.datas if not useless(entry[0])]
bridge = Analysis([str(ROOT / "packaging" / "bridge_main.py")], pathex=[str(ROOT)], excludes=excludes + ["PySide6"],
                  hiddenimports=["uyomi.native.windows.browsers",    # --uninstall
                                  "uyomi.native.windows.system"])     # folders (bridge log)
app.datas += collect_licenses((app, bridge), ROOT / "build" / "licenses-windows", VERSION, qVersion())
MERGE((app, "app_main", "Uyomi"), (bridge, "bridge_main", "uyomi-bridge"))

app_exe = EXE(PYZ(app.pure), app.scripts, [], exclude_binaries=True, name="Uyomi", icon=ICON, console=False,
              version=str(ROOT / "packaging" / "version_info.txt"))
bridge_exe = EXE(PYZ(bridge.pure), bridge.scripts, [], exclude_binaries=True, name="uyomi-bridge", icon=ICON,
                 console=True)
COLLECT(app_exe, app.binaries, app.datas, bridge_exe, bridge.binaries, bridge.datas, name="Uyomi")
