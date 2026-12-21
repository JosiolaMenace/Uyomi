# Contributing to Uyomi

Thanks for your interest! Uyomi is a personal project maintained in spare time: bug reports, translations and
small, focused pull requests are the most welcome.

## Reporting a bug

Right-click the う icon next to the clock (on a Mac, click it in the menu bar) › **Help › Report a problem…**: the
diagnostic is copied and a new issue opens in the browser. Paste it there, with the steps that lead to the problem.
The diagnostic contains your Windows or macOS version, Uyomi's settings, the state of OCR / Yomitan / Anki and the
end of the log, without any text you read or your user name.

## Running from source

Windows 10 or 11, Python 3.11:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m uyomi run
```

Already using the installed Uyomi? Quit it, then double-click **`tools\run_from_source.bat`** to try your
changes: it starts `uyomi run --dev`, which leaves the installed app's "start with Windows" entry and Start
menu shortcut alone. Quit it and start the installed Uyomi again when you are done.

macOS 13 Ventura or later, Python 3.11 or later:

```
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m uyomi run
```

`sh packaging/install_mac.sh` does the same in one go (and makes the app below), checking the Mac first; it is
what the README gives to Intel Mac users, and running it again after `git pull` updates.

On a Mac, macOS asks once for **Screen Recording** (to read the screen) and may ask for **Input Monitoring**
(to know which keys are held), for the app that starts Uyomi. `sh packaging/make_mac_launcher.sh` makes
**Uyomi.app** in `~/Applications`: a small compiled program (`packaging/mac_launcher.c`) that runs this
folder's `.venv` Python inside the app, so the permissions are asked for "Uyomi" alone (started from the
Terminal, Homebrew's Python restarts as its own Python.app, which needs them too). macOS sees each rebuild as a
new app: allow it again after rebuilding (project moved, other Python version). Shortcuts use Qt's names: Alt is Option ⌥, Ctrl is Command ⌘.

Other commands, handy while developing (`python -m uyomi --help`):

```
.venv\Scripts\python -m uyomi ocr image.png --debug check.png      # OCR an image, draw the boxes
.venv\Scripts\python -m uyomi lookup image.png --at 910,1148       # OCR, then a Yomitan lookup at a point
.venv\Scripts\python -m uyomi demo image.png --at 910,1148 --out preview
.venv\Scripts\python -m uyomi diagnose
.venv\Scripts\python -m uyomi dict --import jitendex.zip --lookup 食べさせられなかった   # built-in dictionary
```

## Tests

```
.venv\Scripts\python -m pytest
```

Tests that need OneOCR (Snipping Tool) or Windows' Japanese OCR skip themselves when those are missing; on a Mac (`.venv/bin/python -m pytest`), `tests/test_macos.py` checks the macOS version, Windows-only
tests skip themselves. Please add a test with every fix or feature. `tools/make_demo.py` draws a scene with public-domain
Japanese text (`scene()`): use it for OCR tests instead of screenshots of copyrighted games or books.

## Code map

| Module | Role |
|---|---|
| `app.py` | the application (`App`): start, shortcuts, notifications; it is made of the parts below, and `app_base.py` holds what they share (worker threads, signals) |
| `app_reading.py`, `app_mouse.py`, `app_card.py` | reading the screen and re-reading; hover, selection, wheel, mouse on the overlay; the card: lookup, kanji, audio, Anki |
| `app_tray.py`, `app_dialogs.py`, `app_demo.py` | the icon and its menus; opening the windows, applying the settings, background installs; the automatic test |
| `capture.py`, `change.py` | screen capture; detecting that the text on screen changed |
| `engines.py`, `pipeline.py` | OCR engine protocol, choice and fallback; OCR of a capture |
| `layout.py`, `model.py` | characters, furigana, blocks, reading order; what is under a point |
| `overlay.py`, `card.py`, `kanji.py` | the overlay, the dictionary card, the kanji readings |
| `selection.py`, `picker.py` | selecting text to copy; drawing the fixed area |
| `yomitan.py`, `bridge.py` | Yomitan API client; Uyomi's own bridge to the browser extension |
| `frequency.py` | what the numbers of a frequency dictionary are: ranks, numbers of occurrences or levels |
| `dictionary/`, `dictionary_ui.py`, `source.py` | built-in dictionary (offline mode): Yomitan .zip import, deinflection, lookup; import window; choice between Yomitan and the built-in dictionary (see `docs/offline.md`) |
| `anki.py`, `anki_model.py` | AnkiConnect client, card fields, sentence, words already known; the note type |
| `audio.py` | word pronunciation from JapanesePod101: ▶ on the card, Audio field of Anki cards |
| `config.py`, `settings_ui.py` | settings (`Settings`, saved as JSON), settings window (six tabs) |
| `welcome.py`, `setup_check.py` | first start (base dictionaries installed in the background, one question); setup check (✓ / ! / ✗ and a fix button per piece) |
| `dialogs.py` | what these windows share: gray help texts, pages that scroll, windows that fit their content and the screen |
| `i18n.py`, `locale/`, `platform_ui.py` | interface translations; key names and texts that differ on a Mac |
| `icon.py`, `runtime.py`, `diagnose.py`, `web.py` | icon, source vs. installed app, diagnostic, HTTPS with the system's certificates |
| `native/` | everything tied to the operating system, see below |

### Code tied to the operating system

Everything that calls the system (keys, mouse, global shortcuts, notifications, OCR engines, registering the
bridge with browsers, folders, autostart) lives in `uyomi/native/<platform>/`: `windows/` and `macos/`. The rest of
the code imports these names from `uyomi.native` only; `native/__init__.py` lists them all with one line each.
A test fails if a shared module imports `ctypes`, `winreg`, `winrt` or the like.

To port Uyomi to another system, add `native/<platform>/` with the same module names (`input.py`,
`mouse_layer.py`, `notify.py`, `system.py`, `ocr.py`, `browsers.py`) and give each name the behaviour described in
the Windows version. `MouseLayer` is optional; its pointer logic is shared (`uyomi/pointer.py`), and the Mac version holds the
mouse with a Quartz event tap (Accessibility permission, off by default). On a Mac, text is read by Live Text
(VisionKit, vertical text included), with the Vision framework as a fallback; `tests/test_macos.py` covers that
folder.

Code, comments, log messages and the command line are in English; only the interface is translated (see below).

### Adding a setting

1. `config.py`: a field of `Settings` with its default and a comment; if only some values are valid, check it in
   `Settings.load()` (a hand-edited or old file must never crash Uyomi).
2. `settings_ui.py`: its widget in the tab where a newcomer would look for it, a tooltip saying what it does, its
   name in `SettingsDialog.FIELDS`, and its value read back in `_collect()`. "Restore defaults" then handles it.
3. The part of `App` concerned (`app_*.py`): use it, and in `_apply_settings()` (`app_dialogs.py`) if it must take
   effect without a restart.
4. New texts: `tools/update_po.py`, then the French in `uyomi/locale/fr.po`.
5. A test, and the README's [Settings](README.md#settings) table if a newcomer needs to know it.

## Translations

Interface texts are written in English in the code, wrapped in `tr("…")` (or `N_("…")` for constants, translated
where they are displayed). Translations live in `uyomi/locale/<language>.po`, a standard gettext file that
[Poedit](https://poedit.net/) or any text editor can open.

- **New language**: copy `uyomi/locale/fr.po` to `de.po` (for example), translate every `msgstr`, and add the
  language's own name to `LANGUAGE_NAMES` in `uyomi/i18n.py`. No other code change is needed.
- **After changing texts in the code**: run `.venv\Scripts\python tools/update_po.py`, then fill in the new empty
  `msgstr`. A test fails while a text has no translation, or when its `{fields}` differ from the English.

On the dictionary card, the names of the conjugations (past, negative…) and the messages are translated too; the
meanings stay in the language of the dictionaries.

## Building the installer and the Mac app

```
.venv\Scripts\python -m pip install -e ".[build]" -c packaging\constraints.txt
winget install JRSoftware.InnoSetup
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

This builds `dist\app\Uyomi\` (`Uyomi.exe`, and `uyomi-bridge.exe` started by the browser), a portable
`.zip` and `Uyomi-<version>-setup.exe`. The recipes are `packaging/uyomi.spec` (PyInstaller) and
`packaging/uyomi.iss` (Inno Setup). Keep the version in `pyproject.toml`, `uyomi/__init__.py` and
`packaging/version_info.txt` in sync.

`packaging/constraints.txt` holds the exact library versions of the released builds, so that a build can be made
again identically; update it on purpose, and try the new build, before tagging a version. The license texts of
everything bundled are gathered at build time by `packaging/bundle_licenses.py` into the app's `licenses` folder;
`THIRD_PARTY.md` describes them.

On a version tag (`v1.0.0`…), `.github/workflows/release.yml` runs the tests, builds the installer and the
portable `.zip` on GitHub's Windows runner and attaches them to a draft release, to check and publish by hand.

**Releasing a version**, step by step:

1. The version in `pyproject.toml`, `uyomi/__init__.py` and `packaging/version_info.txt`; the date in
   `CHANGELOG.md` (its *Unreleased* section becomes the version).
2. Tests green on GitHub (Windows and macOS) for that commit on `main`.
3. `git tag v1.2.0 && git push origin v1.2.0`: the draft release gets the installer, the portable `.zip` and the
   `.dmg`.
4. Try them (Windows Sandbox below; on a Mac, a fresh user account), paste the CHANGELOG lines in the draft,
   publish.
5. winget: update the version, URL and installer hash in `packaging/winget/` and submit them (see its README).

To try a build as on a new PC, `powershell -ExecutionPolicy Bypass -File packaging\sandbox.ps1` opens Windows
Sandbox (Windows Pro, feature to turn on once) with `dist\` on its desktop, read-only. The sandbox has no Snipping
Tool, so it also tests the Windows OCR fallback.

### The Mac app

```
.venv/bin/python -m pip install -e ".[build]" -c packaging/constraints.txt
sh packaging/make_mac_app.sh
```

This builds `dist/app/Uyomi.app` (Python, Qt and Uyomi inside; one program, also the Yomitan bridge when the
browser starts it with `bridge`) and `dist/Uyomi-<version>-macOS-apple-silicon.dmg` (`-intel` when built on an
Intel Mac). The recipe is `packaging/uyomi_mac.spec`. The app is signed ad hoc, not with an Apple Developer ID:
on another Mac, Gatekeeper asks once to confirm the opening (**Open Anyway**), and each build is a new app for the
permissions. On a version tag, `.github/workflows/release.yml` builds the `.dmg` on GitHub's Apple silicon runner
and adds it to the draft release.

## License

By contributing, you agree that your contribution is licensed under the GNU General Public License v3.0 or later,
like the rest of Uyomi.
