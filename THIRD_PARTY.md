# Third-party components and credits

Uyomi is free software, licensed under the **GNU General Public License v3.0 or later** (see `LICENSE`).

The installed app carries the full license texts of everything it bundles, with a list of each component and its
version, in a `licenses` folder: `_internal\licenses` in the Uyomi folder on Windows,
`Uyomi.app/Contents/Resources/licenses` on a Mac (built by `packaging/bundle_licenses.py`).

## Inside the installer and the Mac app

| Component | Role | License |
|---|---|---|
| [Python](https://www.python.org/) | Runs Uyomi; embeds OpenSSL, libffi, zlib, SQLite… (and, on Windows, Microsoft's C++ runtime) | PSF License; the embedded libraries' licenses follow it in `licenses/Python/LICENSE.txt` |
| [Qt](https://www.qt.io/) and [PySide6](https://pypi.org/project/PySide6-Essentials/) (Qt for Python, with shiboken6) | Interface: overlay, card, settings, icon | LGPL-3.0 (`licenses/LGPL-3.0.txt`, with the GNU GPL in `LICENSE`). Qt's libraries are separate files that can be replaced. Source code: [download.qt.io](https://download.qt.io/official_releases/QtForPython/pyside6/) (`PySide6-<version>-src`) |
| [Pillow](https://pypi.org/project/pillow/) | Images; embeds libjpeg-turbo, libpng, libwebp, FreeType, HarfBuzz, LittleCMS, OpenJPEG, zlib… | MIT-CMU; the embedded libraries' licenses are in Pillow's license file |
| [NumPy](https://pypi.org/project/numpy/) | Image computations; embeds OpenBLAS | BSD-3-Clause and others (in its license files) |
| [truststore](https://pypi.org/project/truststore/) | Secure connections checked with the certificates of Windows or macOS | MIT |
| [oneocr](https://pypi.org/project/oneocr/) | Calls the Snipping Tool's text recognition (Windows) | MIT |
| [mss](https://pypi.org/project/mss/) | Screen capture (Windows) | MIT |
| [winrt](https://pypi.org/project/winrt-runtime/) | Windows notifications and Windows' own text recognition | MIT |
| [PyObjC](https://pypi.org/project/pyobjc/) | macOS frameworks: Vision, Quartz, Cocoa | MIT |
| [PyInstaller](https://pyinstaller.org/) | Starts the bundled Python (its bootloader is inside `Uyomi.exe` and the Mac app) | GPL-2.0-or-later with an exception that allows any license for the bundled program |
| [Inno Setup](https://jrsoftware.org/isinfo.php) | The Windows installer (`setup.exe`) | Inno Setup License |

## Programs Uyomi works with (not included)

Uyomi talks to these programs through their local APIs. They are installed separately by the user and are
not part of Uyomi.

| Program | Role | License |
|---|---|---|
| [Yomitan](https://github.com/yomidevs/yomitan) | Dictionary lookups, in the browser | GPL-3.0 |
| [Anki](https://apps.ankiweb.net/) and [AnkiConnect](https://ankiweb.net/shared/info/2055492159) | Flashcards | AGPL-3.0 / GPL-3.0 |
| OneOCR, the text recognition of Windows' Snipping Tool | Reading the screen | Microsoft; copied from the user's own Snipping Tool, never distributed with Uyomi |
| Windows' own text recognition (Windows.Media.Ocr) | Reading the screen when the Snipping Tool is missing (Windows 10) | Microsoft; part of Windows |
| Live Text and Vision, the text recognition of macOS | Reading the screen on a Mac | Apple; part of macOS, called through the system's frameworks |

Uyomi's Yomitan API bridge (`uyomi/bridge.py`) speaks the same protocol as
[yomitan-api](https://github.com/yomidevs/yomitan-api) (GPL-3.0). It is a separate implementation written for
Uyomi.

## Online services

| Service | Role |
|---|---|
| [JapanesePod101](https://www.japanesepod101.com/) | Recordings of words (the ▶ button and, if turned on, the Audio field of Anki cards), the same source Yomitan uses by default. Fetched only when asked; the recordings are not distributed with Uyomi. |
| [jmdict-yomitan](https://github.com/yomidevs/jmdict-yomitan) | The **Recommended dictionaries**, downloaded from its GitHub releases (KANJIDIC at the first start, the others when asked) and not distributed with Uyomi: JMdict, JMnedict and KANJIDIC, the property of the [Electronic Dictionary Research and Development Group](https://www.edrdg.org/), used under its [licence](https://www.edrdg.org/edrdg/licence.html) (CC BY-SA 4.0). |
| [Jitendex](https://jitendex.org/) | English meanings, downloaded at the first start from its GitHub releases and not distributed with Uyomi. Based on JMdict; CC BY-SA 4.0. |
| [BCCWJ frequency dictionary](https://github.com/Kuuuube/yomitan-dictionaries) (toasted-nutbread, Kuuube) | How common words are, downloaded at the first start and not distributed with Uyomi. Word frequencies of the Balanced Corpus of Contemporary Written Japanese, © [National Institute for Japanese Language and Linguistics](https://pj.ninjal.ac.jp/corpus_center/bccwj/en/freq-list.html). |

## Code adapted from other projects

- **Japanese deinflection** of the built-in dictionary (offline mode, `uyomi/dictionary/`): the rules in
  `uyomi/dictionary/ja_transforms.json` are converted by `tools/yomitan_transforms.py` from
  `ext/js/language/ja/japanese-transforms.js` of [Yomitan](https://github.com/yomidevs/yomitan), and
  `deinflect.py` follows Yomitan's `language-transformer.js`; the lookup order follows Yomitan's `translator.js`.
  Copyright © Yomitan Authors, GPL-3.0-or-later (same license as Uyomi).

## Data

- **JLPT vocabulary lists** (`data/jlpt/`): original lists by Jonathan Waller, <http://www.tanos.co.uk/jlpt/>
  (Creative Commons BY); formatting and JMdict numbers from
  [yomitan-jlpt-vocab](https://github.com/stephenmk/yomitan-jlpt-vocab) by stephenmk (CC BY-SA 4.0).
  These files keep their own license. There is no official JLPT list: the level shown is an estimate.
- **Dictionaries** (JMdict, Jitendex, KANJIDIC, frequency lists…) are not included: they come from the user's
  own Yomitan installation, from the .zip files the user imports into the built-in dictionary, or are downloaded
  from jmdict-yomitan, Jitendex and the BCCWJ list (see Online services), under their own licenses.

## Images

- **Icon** (`assets/`): the hiragana う on an orange tile, drawn for Uyomi (two strokes, no font).
- **Demo** (`docs/demo.gif`, `docs/screenshot.png`, drawn by `tools/make_demo.py`): a scene made for Uyomi, with a
  public-domain text (Natsume Sōseki, "Botchan", 1906) written in BIZ UDGothic (SIL Open Font License 1.1); the
  cards show [Jitendex](https://jitendex.org/) (CC BY-SA 4.0) and a BCCWJ frequency list.
