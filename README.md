<p align="center">
  <img src="assets/uyomi_512.png" alt="Uyomi logo: the hiragana う on an orange tile" width="96">
</p>

<h1 align="center">Uyomi</h1>

<p align="center"><b>Yomitan for games, anime and manga.</b><br>
A Japanese screen OCR with an offline popup dictionary and one-key Anki sentence mining, for Windows and macOS.</p>

**You're playing a Japanese game, watching an anime or reading a scanned manga. A kanji you don't know appears.
Now what?**
Copy it? You can't, it's an image. Draw it in a handwriting app? Alt-tab out of fullscreen, lose your place, come
back, forget the sentence…

**With Uyomi:** press **Alt+S**, rest your mouse on the word, and its meaning appears right next to it. One more
key sends it to **Anki**, with the sentence you found it in.

Think of it as **Yomitan, but everywhere**: no longer stuck in a browser tab, waiting for text a computer can
select. If you can see it on your screen, you can look it up.

- 🏮 **Works anywhere**: games, visual novels, anime and films with Japanese subtitles, manga, scanned PDFs, any
  window, even text in images.
- 🔒 **100% local**: the screen is read on your PC and words are looked up in dictionaries stored on your PC. No
  account, no cloud, no internet needed once a dictionary is installed, nothing leaves your computer.
- ⚡ **Instant**: a fraction of a second from key press to card.

![Uyomi reading a visual-novel dialogue box: hovering words shows their dictionary cards](docs/demo.gif)

*Demo scene made for this README; text: Natsume Sōseki, "Botchan" (1906, public domain, Aozora Bunko).*

## Features

- **Reads any window, even games**: the screen is read on demand (no browser extension or text hooker needed),
  horizontal and vertical text, furigana ignored.
- **Dictionary cards, offline**: import Yomitan dictionaries (.zip) once, no browser needed: meanings, deinflection
  with the conjugation named (読んだ → 読む, past), reading, estimated JLPT level, frequency, an example sentence, kanji
  readings and other possible words. Shorten or lengthen the matched word with the mouse wheel. Already a Yomitan
  user? Uyomi can look words up through Yomitan in your browser instead.
- **Anki sentence mining in one key**: Alt+A (or ＋) adds a clean card (through AnkiConnect) with the word, its reading with furigana, the meanings,
  the sentence you read it in, its kanji and, if you turn it on, its pronunciation (JapanesePod101). Words
  already in your collection are marked ✓.
- **Made for games**: reading follows the dialogue (optional automatic re-read when the line changes, or a
  moment after the click that shows the next line); a fixed
  area can be read in a fraction of a second; optionally, the game underneath stops seeing the mouse while you
  read (*Mouse on the overlay*).
- **Works with video too**: any video player, in the browser or not (Netflix, YouTube, VLC, mpv…), and even
  subtitles burned into the image (hardsubs), as long as the Japanese text is on screen.
- **Copy text**: hold Alt and move over text to select and copy it.
- **Optional pronunciation**: a ▶ button on the card and an audio field on Anki cards (JapanesePod101, off by
  default).
- **Private**: everything runs on your PC. The internet is only used when you download a recommended dictionary,
  and for the pronunciation if you turn it on.
- English and French interface (**Settings › General**), more languages welcome (see
  [CONTRIBUTING.md](CONTRIBUTING.md)).

## Learn Japanese with games, anime and manga

Uyomi is made for immersion: learning Japanese from the things you already enjoy, and turning the words you meet
into Anki cards (sentence mining).

- **Video games and visual novels**: read the dialogue box as you play, without a texthooker (Textractor and the
  like) and without leaving fullscreen. Set a fixed area once and each new line is read in a fraction of a second.
- **Anime, dramas and films**: turn on Japanese subtitles, pause, press Alt+S and hover the words. Hardcoded
  subtitles work too, since Uyomi reads the image, not a subtitle file.
- **Manga and scanned books**: raw manga, scans and image-only PDFs, with vertical text and furigana handled.
- **A kanji you can't copy or type**: in a screenshot, a picture or a game menu, hover it and get its reading and
  meaning, no handwriting input needed.

## How Uyomi compares

Many learners combine several of these tools. Here is where each one shines.

| Tool | How it gets the text | Best for |
|---|---|---|
| **Uyomi** | Reads the screen on demand (system OCR), built-in offline dictionary, no browser needed | Anything visible on screen: games, video, manga, images |
| [Yomitan](https://github.com/yomidevs/yomitan) / [10ten](https://github.com/birchill/10ten-ja-reader) | Popup dictionary in the browser, on selectable text | Web pages and text-based subtitles in the browser |
| [YomiNinja](https://github.com/matt-m-o/YomiNinja) | Screen OCR with an overlay, looked up through a browser popup dictionary | Users who want to keep their browser setup; it inspired Uyomi |
| [Textractor](https://github.com/Artikash/Textractor) and other texthookers | Reads the text from the game's memory | Visual novels it supports, with the exact text |
| [Game Sentence Miner](https://github.com/bpwhelan/GameSentenceMiner) | Sits between the game and Anki, records audio and screenshots | Rich Anki cards with audio from games |
| [Mokuro](https://github.com/kha-white/mokuro) | Runs OCR on whole manga volumes ahead of time | Reading full manga volumes in a browser reader |
| [Language Reactor](https://www.languagereactor.com/) | Browser extension on streaming subtitles | Dual subtitles on supported streaming sites |

Looking for a **YomiNinja alternative**, a **Textractor alternative** for games it can't hook, or a popup
dictionary that works outside the browser? That's what Uyomi is for.

## En français

Uyomi existe en français (**Settings › General**). C'est un dictionnaire japonais hors ligne qui lit l'écran :
pour apprendre le japonais avec les jeux vidéo, les animes, les mangas ou les films, il suffit de survoler un mot
pour voir sa lecture et son sens, puis de l'envoyer dans Anki en une touche. Des dictionnaires japonais-français
(JMdict) sont proposés dans **Recommended dictionaries**.

## What you need

- **A computer with one of these systems:**
  - **Windows 10 or 11** (64-bit): ready-made installer, nothing else to install (on Windows 10, add the
    Japanese language to Windows, see *Text recognition* below).
  - **macOS 13 Ventura or later**, on a Mac with an Apple chip (M1 or later): ready-made app, nothing else to
    install. On a Mac with an Intel processor, Uyomi is installed from its source code in a few Terminal
    commands (step by step below, no programming knowledge needed).
- **At least one dictionary** in Yomitan's format (a `.zip` file), for example [Jitendex](https://jitendex.org/)
  (Japanese → English). You download it during the installation, see [First steps](#first-steps). Free
  dictionaries are listed on [Yomitan's dictionary page](https://yomitan.wiki/dictionaries/): also KANJIDIC (kanji
  readings and meanings), frequency lists, JMdict in other languages.
- Optional: **[Anki](https://apps.ankiweb.net/)** with the **[AnkiConnect](https://ankiweb.net/shared/info/2055492159)**
  add-on, to make flashcards.
- Optional: **a browser with [Yomitan](https://yomitan.wiki/)** (Firefox and forks such as Zen, Chrome, Edge, Brave),
  only if you prefer looking words up through it (see [below](#using-yomitan-in-your-browser-instead)).

**Text recognition** comes with your system, nothing to download: on Windows 11, the one of the **Snipping Tool**
(fast and very accurate; without it, Uyomi falls back to Windows' own text recognition, which makes more
mistakes); on a Mac, **Live Text**. **On Windows 10**, the Snipping Tool cannot read text: Uyomi uses Windows'
own text recognition, which needs its Japanese part. The setup check tells you when it is missing and installs it
with its **Install Japanese OCR** button (Windows asks for administrator permission). You can also do it yourself:
in Windows **Settings › Time & Language › Language**, click **Add a language**, choose **Japanese** and keep its
**Optical character recognition** feature.

## Installation on Windows

1. Open the [latest release](../../releases/latest). Under **Assets**, click
   **`Uyomi-<version>-setup.exe`** to download it. (The **`-portable.zip`** is the same program without an
   installer: unzip it anywhere and double-click `Uyomi.exe`. The **`.dmg`** is the Mac app; the **Source code**
   files are for developers: you don't need them.)
2. Double-click the downloaded file. If Windows shows **"Windows protected your PC"**, click **More info**, then
   **Run anyway**: Uyomi is not code-signed yet (see the [FAQ](#faq)). No administrator rights are needed.
3. Follow the installer. Keep **Start Uyomi when signing in to Windows** checked if you want it ready every time,
   and leave **Start Uyomi now** checked at the end.
4. Uyomi's **う icon** appears next to the clock (if you don't see it, click the small **^** arrow next to
   the clock). The first time, the **Welcome** window opens by itself, and the dictionaries start downloading.
5. If the welcome window has a **Text recognition** section, Windows still lacks something to read the screen:
   click its button (**Get Snipping Tool**, or on Windows 10 **Install Japanese OCR**, see
   [What you need](#what-you-need)). The **Setup check** (う menu › **Setup check…**) tests it again by reading a
   sample text.
6. Continue with **[First steps](#first-steps)** below.

To uninstall: Windows **Settings › Apps**, find **Uyomi** in the list, then **Uninstall**. Your settings and
imported dictionaries are kept for a later reinstall; to remove them too, delete the folders `%APPDATA%\Uyomi`
and `%LOCALAPPDATA%\Uyomi` (paste each path into File Explorer's address bar), and `%USERPROFILE%\.config\oneocr`
(the copy of the Snipping Tool's text recognition).

## Installation on macOS

For a Mac with an **Apple chip** (M1 or later: Apple menu › **About This Mac** shows *Chip Apple M…*) and **macOS 13
Ventura** or later. With an Intel processor, see [from the source code](#installing-from-the-source-code) below.

1. Open the [latest release](../../releases/latest). Under **Assets**, click
   **`Uyomi-<version>-macOS-apple-silicon.dmg`** to download it.
2. Double-click the downloaded `.dmg`: a window opens with **Uyomi** and the **Applications** folder. Drag
   **Uyomi** onto **Applications**, then close the window (and eject the *Uyomi* disk in Finder's sidebar).
3. Open **Uyomi** from your **Applications** folder (or with Spotlight: ⌘ Space, type `Uyomi`). The first
   time, macOS refuses: Uyomi is not signed by an Apple developer yet. Click **Done** (or **OK**), then open
   **System Settings › Privacy & Security**, scroll down to **Security**, and next to *"Uyomi" was blocked…*
   click **Open Anyway**, then confirm (with your password or Touch ID). This is needed once only.
4. Uyomi has no Dock icon: its **う icon** appears in the **menu bar** at the top of the screen, and the
   **Welcome** window opens (the dictionaries start downloading). macOS lets an app see the content of other
   windows only with the **Screen Recording** permission:
   1. In the welcome's **Text recognition** section, click **Allow screen access**.
   2. In **System Settings › Privacy & Security › Screen & System Audio Recording**, turn on **Uyomi** (if it
      is not in the list, click **+** and choose **Uyomi** in **Applications**).
   3. Restart Uyomi: click the う icon › **Quit**, then open Uyomi again (if macOS offers **Quit &
      Reopen**, that does it too).

   If macOS asks for **Input Monitoring** (to know which keys are held), allow it the same way.
5. Continue with **[First steps](#first-steps)** below. On a Mac, **Alt is the ⌥ Option key**: **⌥S** reads
   the screen, **⌥⇧S** draws a fixed area, **⌥A** adds a card to Anki.

**Mac differences.** Scrolling the page (trackpad or wheel) closes the overlay. Two options use macOS's
**Accessibility** permission, asked when you turn them on (allow **Uyomi** in **System Settings › Privacy &
Security › Accessibility**, then restart it): **On a highlighted word, the wheel changes its length**, and **Mouse
on the overlay** (for games), both in **Settings › Mouse**. Uyomi's messages appear briefly under the menu bar.

**Updating.** Your settings and dictionaries are kept, but **macOS sees each new version as a new app**: the
switches of the old one stay on in System Settings, yet they no longer count, and Uyomi then cannot read the
screen (or hold the wheel on a word). Each time:

1. Quit Uyomi (う icon › **Quit**), download the new `.dmg` and drag **Uyomi** onto **Applications** again
   (choose **Replace**).
2. In **System Settings › Privacy & Security › Screen & System Audio Recording**, select **Uyomi** and click
   **−** to remove it. Do the same in **Accessibility** if Uyomi is there.
3. Open Uyomi: confirm the opening again (step 3 above), then give the permissions again as for a new app:
   **Allow screen access** in the setup check (or **+** › **Applications** › **Uyomi**), and **Accessibility**
   when macOS asks for it. Restart Uyomi once they are on.

**Uninstalling:** quit Uyomi; in **Settings › General**, turn off opening at login first if you had turned it
on. Then move to the Trash **Uyomi** from **Applications**, and `~/Library/Application Support/Uyomi`
(settings and imported dictionaries: in Finder, **Go › Go to Folder…** and paste that path). Remove **Uyomi**
from **Screen & System Audio Recording** and **Accessibility** in **System Settings › Privacy & Security** with
**−**. (Installed from the source code: also move the **Uyomi** folder of your home folder to the Trash, and
the app is in your home folder's **Applications** folder.)

### Installing from the source code

For a Mac with an Intel processor (or to follow Uyomi's development): you install Uyomi from its source code. It
takes about ten minutes, most of it waiting for downloads. You will type a few commands in the **Terminal** app:
open it with **Spotlight** (⌘ Space, type `Terminal`, press Return). For each command below, copy the line, paste it
in the Terminal (⌘V) and press **Return**, then wait until the Terminal shows its prompt again before the next one.

**Step 1: check your macOS version.** **Apple menu** (top left of the screen) › **About This Mac**: you need
**macOS 13 Ventura** or later.

**Step 2: install Apple's command line tools** (they bring `git`, used to download Uyomi, and the compiler that
builds the Uyomi app):

```
xcode-select --install
```

A window asks to install the *command line developer tools*: click **Install** and wait until it is done (a few
minutes). If the Terminal answers that they are *already installed*, go on.

**Step 3: install Python 3.11 or later.** The `python3` that comes with macOS is too old (3.9). Download the
**macOS installer** of the latest Python from [python.org/downloads](https://www.python.org/downloads/), open the
`.pkg` file and follow its steps. Then **quit the Terminal (⌘Q) and open it again**, and check:

```
python3 --version
```

It must answer **Python 3.11** or a higher number (3.12, 3.13…). If you use [Homebrew](https://brew.sh/),
`brew install python` works too.

**Step 4: download Uyomi** into your home folder (this creates a folder named **Uyomi** there):

```
cd ~ && git clone https://github.com/JosiolaMenace/Uyomi.git
```

Leave this folder where it is: the Uyomi app made at step 6 runs Uyomi from it. (Without git, you can also
download **Source code (zip)** from the [latest release](../../releases/latest), unzip it, rename the folder to
`Uyomi` and move it to your home folder; updating is easier with git.)

**Step 5: install what Uyomi needs** (a private copy of Python for Uyomi, in the `.venv` folder, with the
libraries it uses; a few minutes, about 400 MB on disk):

```
cd ~/Uyomi && python3 -m venv .venv && .venv/bin/python -m pip install -e .
```

Near the end it says *Successfully installed … uyomi-…* (a notice about a newer pip can be ignored).

**Step 6: make the Uyomi app:**

```
cd ~/Uyomi && sh packaging/make_mac_launcher.sh
```

This creates **Uyomi.app** in the **Applications** folder of your home folder (`~/Applications`), and prints its
path. From now on, you start Uyomi like any app: Spotlight (⌘ Space, `Uyomi`), Launchpad, or drag it to the
Dock. You can quit the Terminal.

**Step 7: start Uyomi and allow it to read the screen.** Open **Uyomi**: it has no Dock icon,
its **う icon** appears in the **menu bar** at the top of the screen, and the **Setup check** window opens.
macOS lets an app see the content of other windows only with the **Screen Recording** permission:

1. On the **Text recognition** line, click **Allow screen access**.
2. In **System Settings › Privacy & Security › Screen & System Audio Recording**, turn on **Uyomi** (if it is
   not in the list, click **+** and choose **Uyomi** in your home folder's **Applications** folder).
3. Restart Uyomi: click the う icon › **Quit**, then open Uyomi again (if macOS offers **Quit & Reopen**, that
   does it too).

If macOS asks for **Input Monitoring** (to know which keys are held), allow it the same way.

**Step 8:** continue with **[First steps](#first-steps)** below.

**Updating** an installation from the source code (when a new version is out): quit Uyomi (う icon › **Quit**),
then in the Terminal:

```
cd ~/Uyomi && git pull && .venv/bin/python -m pip install -e .
```

and open Uyomi again. No need to make the app again (step 6), unless you moved the Uyomi folder or installed
another Python version. If you do, macOS sees a new app: allow **Screen Recording** (and **Accessibility**)
again, first removing the old **Uyomi** entry with **−**.

## First steps

The same on Windows and Mac, once Uyomi runs (its う icon is next to the clock on Windows, in the menu bar on a
Mac).

1. **Dictionaries: nothing to do.** At the first start Uyomi downloads by itself the English meanings
   ([Jitendex](https://jitendex.org/)), how common each word is (the BCCWJ list) and the kanji (KANJIDIC), in
   about a minute. The **Welcome** window asks one question: meanings in a second language too (French, German,
   Spanish…)? Choose one and Uyomi adds that language's JMdict, shown under the English meanings. On each card, one
   badge says how common the word is: **very common**, **common**, **uncommon** or **rare** (the JLPT level and
   the exact rank: **Settings › Card › Frequency details**). Other dictionaries, or your own Yomitan `.zip` files:
   **Setup check › Recommended dictionaries** or **Import a ZIP file…** (**do not unzip them**).
2. **Try it.** Open some Japanese text (a web page, a game, an image), press **Alt+S** (**⌥S** on a Mac), then
   rest the mouse on a word: its card appears after 0.2 s. Press **Esc** or click outside the card to close it.
3. **Optional: Anki.** Install [Anki](https://apps.ankiweb.net/) and its
   [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on (in Anki: **Tools › Add-ons › Get Add-ons…**,
   code `2055492159`, then restart Anki). Keep Anki open while you read: **Alt+A** (or **＋** on the card) adds
   the word. The *Uyomi* note type and deck are created at your first card.

The setup check shows a ✓ / ! / ✗ for each piece, with a button to fix it. More dictionaries can be imported,
ordered or removed in **Settings › Dictionary** (う menu › **Settings…**).

### Using Yomitan in your browser instead

If you already use Yomitan with your own dictionaries and settings, Uyomi can ask it instead (the browser must
then be open while you read):

1. In **Settings › Dictionary**, choose **Yomitan (browser)**.
2. In your browser, open **Yomitan's settings** and turn on **Enable Yomitan API** (if you do not see it, enable
   *Advanced* at the bottom left of the settings page).
3. Open **Setup check…**, click **Install the bridge** (the small program that lets Uyomi talk to Yomitan),
   then restart your browser.

## Usage

On a Mac, **Alt** is the **⌥ Option** key (⌥S, ⌥⇧S, ⌥A).

| Keys | Action |
|---|---|
| **Alt+S** | Read the screen (again) |
| Rest the mouse on a word | Look up the word (after 0.2 s; or hold a key instead, such as Shift: **Settings › Reading**) |
| **Alt** + move | Select text and copy it |
| **Alt+A** or **＋** | Add the word to Anki (✓: already there; **↗** shows it in Anki) |
| Mouse wheel up / down, **D / A** | Lengthen / shorten the matched word, while a card is shown (D / Q on AZERTY keyboards) |
| **Esc**, or a click outside the card | Close |
| **Alt+Shift+S** | Draw a fixed area to read (for example a game's dialogue box) |

All keys can be changed in **Settings**. The **left click** on the icon opens a quick menu (lookup key, mouse on
the overlay, area to read, connection status); the **right click** opens the full menu. On a Mac, a click on the
う icon in the menu bar opens one menu with everything.

**Areas to read**: the window under the mouse (default), around the mouse, the whole screen, or a fixed area.

**Settings** (right-click menu), in tabs: **Reading** (area, lookup key, delay before the card, what happens when
the text changes), **Mouse** (click and wheel, mouse on the overlay for games), **Dictionary** (built-in or
Yomitan, imported dictionaries), **Card** (dictionaries, an optional line in a second language, text size, dark
or light theme, ▶ button), **Shortcuts**, **Anki** (card model, deck, which decks count as "already known",
pronunciation), **General** (language, start with Windows or open at login on a Mac, silent start).

## FAQ

**Does Uyomi work on Netflix, YouTube or anime streaming sites?** Yes, with Japanese subtitles turned on: pause,
press Alt+S and hover any word. It also works in desktop players such as VLC or mpv, and on hardcoded subtitles.

**How do I look up a kanji I can't copy or type?** Press Alt+S and rest the mouse on it: Uyomi reads it from the
screen, so it works in games, images, screenshots and scans, with no handwriting input.

**Is Uyomi a YomiNinja alternative?** Yes: like YomiNinja, it reads any window with OCR. The main difference: Uyomi
comes with its own offline dictionary, so no browser is needed, and Anki cards are one key away. See
[How Uyomi compares](#how-uyomi-compares).

**Does it work on Mac?** Yes, on macOS 13 Ventura or later, using the Mac's own Live Text recognition (see
[Installation on macOS](#installation-on-macos)).

**Mac: after an update, Uyomi no longer reads the screen** (or scrolling on a word closes the overlay), although
Uyomi is still turned on in System Settings. macOS treats each new version as a new app, and the old switch no
longer counts. In **System Settings › Privacy & Security**, remove **Uyomi** with **−** from **Screen & System
Audio Recording** and from **Accessibility**, then open Uyomi and allow it again as a new app (see
[Updating](#installation-on-macos) in the Mac installation).

**The card does not appear over my game.** Games in *exclusive fullscreen* do not let any window draw over
them: switch the game to *windowed* or *borderless fullscreen*.

**Nothing happens in a game started as administrator.** Windows does not let a normal program see the mouse and
keys of an administrator one: start Uyomi as administrator too.

**Alt+S already does something else** (YomiNinja uses it by default). Uyomi tells you at startup when a
shortcut is taken; change it in **Settings › Shortcuts**.

**The game reacts to the mouse while I read** (hovering a word moves the game's cursor or camera). Turn on
**Mouse on the overlay** (**Settings › Mouse**, or the icon's quick menu): while the overlay is shown, the game
no longer sees the mouse. A click outside the card, or the wheel outside the highlighted word, then closes the
overlay and goes straight to the game, where Uyomi's pointer was (two options turn this off). Games that read
raw mouse movements (*Raw Input*) may still receive them.

**Which dictionaries should I import?** [Jitendex](https://jitendex.org/) for meanings and example sentences,
KANJIDIC for the kanji readings, and a frequency list (shown as a colored badge). Other languages: JMdict exists
in French, German, Spanish, Russian… (listed on [Yomitan's dictionary page](https://yomitan.wiki/dictionaries/));
choose which one fills the card, and an optional second-language line, in **Settings › Card**.

**Windows SmartScreen or my antivirus warns about Uyomi.** Uyomi is not code-signed yet, and it uses global
shortcuts and a mouse hook, which some antivirus programs flag as suspicious. The source code is here; on
SmartScreen, click *More info › Run anyway*.

**"Yomitan does not answer"** (only when Uyomi looks words up through Yomitan). The browser must be open, with
*Enable Yomitan API* turned on in Yomitan. The icon's quick menu shows the connection state; **Setup check…** can
reinstall the bridge.

**Reading is slow.** Reading the whole screen takes about half a second to a second; the window under the mouse
or a fixed area is faster.

## Privacy

Everything happens on your computer: the screen is read by the system's own text recognition, words are looked up in
Uyomi's built-in dictionary (or your local Yomitan), cards go to your local Anki. Uyomi collects no statistics
and never checks anything online by itself. It downloads a dictionary from GitHub (the
[jmdict-yomitan](https://github.com/yomidevs/jmdict-yomitan) project) only when you ask for one with **Recommended
dictionaries**; nothing you read is sent. The only thing you read that can be sent over the internet is a word's
writing and reading, to JapanesePod101, to fetch its pronunciation, and only if you turn it on: the ▶ button
(**Settings › Card**) sends the word when you click it, the Anki pronunciation (**Settings › Anki**) when you add a
card. Both are off by default. Uyomi's bridge to Yomitan only answers programs of your own computer, never web
pages. Settings are in `%APPDATA%\Uyomi`, imported dictionaries and the log in `%LOCALAPPDATA%\Uyomi` (on a Mac,
everything is in `~/Library/Application Support/Uyomi`).

## Reporting a problem

Right-click the う icon (on a Mac, click it) › **Copy the diagnostic (for a bug report)**, then paste it into a
[new issue](../../issues/new/choose). The diagnostic lists your Windows or macOS version, Uyomi's settings and the
state of each piece; it contains no text you read and no user name.

## Support Uyomi

Uyomi is free and open source, and it will stay that way: no paid version, no account, no ads. It is built by one
learner of Japanese, in spare time, for everyone who got tired of alt-tabbing to a dictionary every time a game
threw a kanji at them.

If it helps you read, you can buy me a coffee on **[Ko-fi](https://ko-fi.com/josiolamenace)** ☕

Not in a tipping mood? A ⭐ on this page, a bug report, or a word to a fellow learner helps just as much.
頑張りましょう！

[![Support Uyomi on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/josiolamenace)

## Building from source

See [CONTRIBUTING.md](CONTRIBUTING.md): running from source, tests, translations, building the installer and the Mac app.

## License and credits

Copyright © 2026 JosiolaMenace. Uyomi is free software under the **GNU General Public License v3.0 or later**
([LICENSE](LICENSE)).
It is a personal project, maintained in spare time.

Uyomi would not exist without the people who built the tools it learned from. Thank you to the
[Yomitan](https://github.com/yomidevs/yomitan) developers, who keep alive the popup dictionary that so many of us
read Japanese with, and whose dictionary format and deinflection rules Uyomi follows; to
[YomiNinja](https://github.com/matt-m-o/YomiNinja), which showed that reading games and any window on screen with
OCR and a hover dictionary could be simple, and inspired this project; and to the whole immersion-learning
community: the people who compile and share free dictionaries like Jitendex, JMdict and KANJIDIC, frequency lists
and JLPT lists, who write tools like owocr and AnkiConnect, and who answer questions for newcomers. Uyomi is
our small way of giving back.

- [Yomitan](https://github.com/yomidevs/yomitan): its dictionary format, its deinflection rules (used by the
  built-in dictionary) and, in browser mode, its lookups. Uyomi's bridge speaks the protocol of
  [yomitan-api](https://github.com/yomidevs/yomitan-api).
- Text recognition: OneOCR from Windows' Snipping Tool, through the [`oneocr`](https://pypi.org/project/oneocr/)
  library, and Live Text on macOS; the idea and the benchmarks owe a lot to
  [owocr](https://github.com/AuroraWright/owocr).
- JLPT levels: lists by Jonathan Waller ([tanos.co.uk](http://www.tanos.co.uk/jlpt/)), formatted by
  [stephenmk/yomitan-jlpt-vocab](https://github.com/stephenmk/yomitan-jlpt-vocab) (CC BY-SA 4.0).
- The demo above shows [Jitendex](https://jitendex.org/) (CC BY-SA 4.0) and a BCCWJ frequency list, imported in
  the built-in dictionary, and is written in BIZ UDGothic (SIL Open Font License).

All third-party components and their licenses: [THIRD_PARTY.md](THIRD_PARTY.md).

> *How it started: "Claude: recode YomiNinja from scratch and make it better. Make no mistake."*
