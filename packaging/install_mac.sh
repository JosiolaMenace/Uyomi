#!/bin/sh
# macOS: installs Uyomi from its source code in one command (Macs with an Intel processor, or to follow the
# development). Run it again after `git pull` to update: it does only what is needed.
#
#   sh packaging/install_mac.sh                  install or update
#   sh packaging/install_mac.sh --rebuild-app    also make Uyomi.app again (after moving the folder by hand…)
#
# What it does:
#   1. checks macOS 13 or later, Apple's command line tools and a Python 3.11 or later;
#   2. creates Uyomi's private Python (the .venv folder) if needed, and installs Uyomi and its libraries in it;
#   3. makes Uyomi.app in ~/Applications (packaging/make_mac_launcher.sh) if it is missing or starts another
#      folder. Otherwise the app is kept as it is, so that macOS keeps its permissions (each new app must be
#      allowed again).
# UYOMI_APP_DIR=/some/folder puts the app elsewhere (tests).
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DEST=${UYOMI_APP_DIR:-"$HOME/Applications"}
APP="$DEST/Uyomi.app"
REBUILD=0
[ "${1:-}" = "--rebuild-app" ] && REBUILD=1

step() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nProblem: %s\n' "$1" >&2; exit 1; }

[ "$(uname)" = Darwin ] || fail "this script is for macOS. On Windows, use the installer (see README.md)."
version=$(sw_vers -productVersion)
[ "${version%%.*}" -ge 13 ] || fail "Uyomi needs macOS 13 Ventura or later; this Mac has macOS $version."
command -v clang >/dev/null 2>&1 || fail "Apple's command line tools are missing. Run
    xcode-select --install
click Install, wait until it is done, then run this script again."

# Python 3.11 or later: the .venv's if it is good, otherwise the newest one found on this Mac
good_python() { "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; }
VENV_PY="$ROOT/.venv/bin/python"
if [ -x "$VENV_PY" ] && good_python "$VENV_PY"; then
  step "Uyomi's private Python is there ($("$VENV_PY" --version))"
else
  PY=""
  for candidate in python3.14 python3.13 python3.12 python3.11 python3 \
      /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 \
      /usr/local/bin/python3; do
    if command -v "$candidate" >/dev/null 2>&1 && good_python "$candidate"; then
      PY=$(command -v "$candidate")
      break
    fi
  done
  [ -n "$PY" ] || fail "no Python 3.11 or later on this Mac (the python3 that comes with macOS is too old).
Install the latest Python from https://www.python.org/downloads/ (the macOS installer), quit the Terminal
(Cmd Q), open it again, then run this script again."
  step "Creating Uyomi's private Python (.venv) with $("$PY" --version)"
  rm -rf "$ROOT/.venv"        # missing, broken or too old: made again (it holds nothing of yours)
  "$PY" -m venv "$ROOT/.venv"
  [ -d "$APP" ] && REBUILD=1   # the app runs this Python: it must be made again for the new one
fi

step "Installing Uyomi and its libraries (a few minutes the first time, about 400 MB)"
"$VENV_PY" -m pip install --disable-pip-version-check -e "$ROOT"

FOLDER_FILE="$APP/Contents/Resources/project_folder.txt"
started=""
[ -f "$FOLDER_FILE" ] && started=$(cat "$FOLDER_FILE")
REPLACED=0
if [ "$REBUILD" = 1 ] || [ ! -d "$APP" ] || [ "$started" != "$ROOT" ]; then
  [ -d "$APP" ] && REPLACED=1
  step "Making Uyomi.app in $DEST"
  sh "$ROOT/packaging/make_mac_launcher.sh" "$DEST" >/dev/null
else
  step "Uyomi.app is already there (kept, so macOS keeps its permissions)"
fi

cat <<EOF

Done. Uyomi is installed.

  Open it: Spotlight (Cmd Space, type Uyomi), or the Applications folder of your home folder.
  Its icon, an orange う, appears in the menu bar at the top of the screen.
  If Uyomi was already running, quit it (う icon › Quit) and open it again.

  First time: macOS must let Uyomi see the screen. Click "Allow screen access" in the window that opens,
  turn Uyomi on in System Settings › Privacy & Security › Screen & System Audio Recording, then restart Uyomi.
EOF
if [ "$REPLACED" = 1 ]; then
  cat <<EOF

  Uyomi.app was made again: macOS sees a new app. In System Settings › Privacy & Security, select Uyomi in
  Screen & System Audio Recording (and in Accessibility if it is there), remove it with −, then allow it again.
EOF
fi
cat <<EOF

  To update later:  cd "$ROOT" && git pull && sh packaging/install_mac.sh
EOF
