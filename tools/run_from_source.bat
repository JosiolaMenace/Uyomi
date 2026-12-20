@echo off
rem Starts Uyomi from this folder's source code, to try a change without building the installer.
rem Quit the installed Uyomi first (right-click its う icon > Quit): only one copy can run at a time.
rem The installed Uyomi keeps its "start with Windows" entry and its Start menu shortcut.
rem Needs the .venv described in CONTRIBUTING.md.
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
    echo No .venv in this folder: see CONTRIBUTING.md, "Running from source".
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m uyomi run --dev
