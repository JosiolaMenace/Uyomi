"""Uyomi from source or as an installed application (Uyomi.exe, Uyomi.app): files and launch commands."""
import json
import sys
from pathlib import Path

import pytest

from uyomi import runtime


def test_from_sources_python_of_the_project_is_used():
    windowed, console = ("pythonw.exe", "python.exe") if sys.platform == "win32" else ("python", "python")
    target, args = runtime.app_command("run")
    assert target.name == windowed and args == "-m uyomi run"
    target, args = runtime.bridge_command()
    assert target.name == console and args == "-u -m uyomi bridge"
    assert (runtime.resources() / "assets" / "uyomi.ico").exists()
    assert (runtime.resources() / "data" / "jlpt" / "n5.csv").exists()


def test_installed_app_runs_its_own_executables(tmp_path, monkeypatch):
    """Windows' installed app (the Mac app: test_macos.py)."""
    monkeypatch.setattr(runtime, "FROZEN", True)
    monkeypatch.setattr(runtime, "MAC", False)
    monkeypatch.setattr(runtime, "APP_EXE", "Uyomi.exe")
    monkeypatch.setattr(runtime, "BRIDGE_EXE", "uyomi-bridge.exe")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Uyomi.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
    assert runtime.app_command("run") == (tmp_path / "Uyomi.exe", "")
    assert runtime.command_line(*runtime.app_command("run")) == f'"{tmp_path / "Uyomi.exe"}"'
    assert runtime.bridge_command() == (tmp_path / "uyomi-bridge.exe", "")
    assert runtime.resources() == tmp_path / "_internal" and runtime.app_dir() == tmp_path
    pytest.importorskip("winreg")
    from uyomi.native.windows.system import autostart_command
    assert autostart_command() == f'"{tmp_path / "Uyomi.exe"}"'


def test_installed_bridge_manifest_points_to_the_bridge_executable(tmp_path, monkeypatch):
    pytest.importorskip("winreg")  # Windows only
    from uyomi import bridge
    from uyomi.native.windows import browsers
    monkeypatch.setattr(runtime, "FROZEN", True)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Uyomi.exe"))
    prefix = "Software\\uyomi_tests_runtime\\"
    try:
        browsers.install_bridge(("firefox",), folder=tmp_path / "host", key_prefix=prefix)
        manifest = json.loads((tmp_path / "host" / "yomitan_api_firefox.json").read_text(encoding="utf-8"))
        assert manifest["path"] == str(tmp_path / "uyomi-bridge.exe")
        assert not (tmp_path / "host" / "yomitan_bridge.bat").exists()        # no .bat or Python
    finally:
        import winreg as w
        for key in (prefix + browsers.BROWSERS["firefox"][0] + "\\" + bridge.HOST_NAME,):
            parts = key.split("\\")
            for i in range(len(parts), 1, -1):
                try:
                    w.DeleteKey(w.HKEY_CURRENT_USER, "\\".join(parts[:i]))
                except OSError:
                    pass


def test_packaging_recipe_lists_the_files_the_app_reads():
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "uyomi.spec").read_text(encoding="utf-8")
    for needed in ('"assets" / "uyomi.ico"', '"assets" / "ui"', '"data" / "jlpt"', '"uyomi" / "locale"', '"LICENSE"',
                   'name="Uyomi"', 'name="uyomi-bridge"', "console=True", "console=False"):
        assert needed in spec


def test_installer_recipe_keeps_the_app_identity_and_removes_only_its_bridge():
    iss = (Path(__file__).resolve().parent.parent / "packaging" / "uyomi.iss").read_text(encoding="utf-8-sig")
    assert 'AppUserModelID: "Uyomi"' in iss and "{userprograms}\\Uyomi" in iss    # notifications in its name
    assert "PrivilegesRequired=lowest" in iss                                        # without administrator rights
    assert 'Parameters: "--uninstall"' in iss and "uyomi-bridge.exe" in iss
    assert 'ValueName: "Uyomi"' in iss                                              # same key as the settings
    bridge_main = (Path(__file__).resolve().parent.parent / "packaging" / "bridge_main.py").read_text(encoding="utf-8")
    assert '"--uninstall"' in bridge_main and "uninstall_bridge()" in bridge_main
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "uyomi.spec").read_text(encoding="utf-8")
    # native/ is loaded on demand: PyInstaller does not see it by itself, in either program
    assert 'collect_submodules("uyomi.native.windows")' in spec and '"uyomi.native.windows.browsers"' in spec
    assert '"uyomi.native.windows.system"' in spec                                 # the bridge reads config.LOG_DIR
