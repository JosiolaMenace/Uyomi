<p align="center">
  <img src="assets/uyomi_512.png" alt="Uyomi logo: the hiragana う on an orange tile" width="96">
</p>

<h1 align="center">Uyomi</h1>

<p align="center"><b>Yomitan for games, anime and manga.</b><br>
Rest your mouse on any Japanese word on your screen, and read on.<br>
<sub>Japanese screen OCR · offline popup dictionary · one-key Anki sentence mining · Windows and macOS · free and open source</sub></p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ Download Uyomi</b></a> &nbsp;·&nbsp;
  <a href="#quick-start">Quick start</a> &nbsp;·&nbsp;
  <a href="#features">Features</a> &nbsp;·&nbsp;
  <a href="#faq">FAQ</a>
</p>

![Uyomi reading a visual novel's dialogue box: the mouse moves over Japanese words and a dictionary card opens beside each one](docs/demo.gif)

*Demo scene made for this README; text: Natsume Sōseki, "Botchan" (1906, public domain, Aozora Bunko).*

It's late, the game is good, and the heroine has just said something that matters. You understood every word but
one. Press **Alt+S**, rest the mouse on it: there it is, with its reading, its meaning and an example. One more key
and it waits for you in **Anki**, with the very sentence you met it in. Then you go back to the story.

That is all Uyomi does, on **anything your screen can show**: games, visual novels, anime, manga, PDFs, pictures. It
works offline, costs nothing, and asks for no account.

## Quick start

1. **Download Uyomi** from the [latest release](../../releases/latest), under **Assets**:
   - **Windows 10 or 11**: `Uyomi-<version>-setup.exe`. Double-click it and follow the installer
     ([details](#installation-on-windows)).
   - **Mac with an Apple chip** (M1 or later): `Uyomi-<version>-macOS-apple-silicon.dmg`. Drag Uyomi to
     Applications ([details](#installation-on-macos): macOS asks you to confirm the first opening).
   - **Mac with an Intel processor**: [one Terminal command](#installing-from-the-source-code-intel-macs).
2. **Open Uyomi.** Its **う icon** appears next to the clock (Windows) or in the menu bar (Mac), and a
   **Welcome** window opens: the dictionaries install by themselves in about a minute. On a Mac, click **Allow
   screen access** there and follow it.
3. **Press Alt+S** (**⌥S** on a Mac), then **rest the mouse on a Japanese word**: its meaning appears. **Esc**
   closes.

That's all you need. Everything else is optional: [Anki cards in one key](#optional-anki-cards), a
[fixed area for a game's dialogue box](#everyday-use), [other dictionaries](#first-steps). Stuck? See
[Troubleshooting](#troubleshooting), or the う icon › **Setup check…**, which tests every piece and fixes it in one
click.

## Contents

1. **[Overview](#overview)**: [Why Uyomi](#why-uyomi) · [Features](#features) ·
   [Learn Japanese with games, anime and manga](#learn-japanese-with-games-anime-and-manga) · [Languages](#languages)
   · [How Uyomi compares](#how-uyomi-compares)
2. **[Installation](#installation)**: [What you need](#what-you-need) · [Windows](#installation-on-windows) ·
   [macOS](#installation-on-macos) · [From the source code (Intel Macs)](#installing-from-the-source-code-intel-macs)
3. **[Using Uyomi](#using-uyomi)**: [First steps](#first-steps) · [Everyday use](#everyday-use) ·
   [Anki cards](#optional-anki-cards) · [Yomitan in the browser](#using-yomitan-in-your-browser-instead) ·
   [Settings](#settings)
4. **[Help](#help)**: [Troubleshooting](#troubleshooting) · [FAQ](#faq) · [Reporting a problem](#reporting-a-problem)
5. **[About the project](#about-the-project)**: [Privacy](#privacy) · [Support Uyomi](#support-uyomi) ·
   [Building from source](#building-from-source) · [License and credits](#license-and-credits)

## Overview

### Why Uyomi

Every learner knows this moment. A kanji you have never seen, in the middle of a scene you love. You can't copy it:
it's an image. So you try to draw it in a handwriting app, miss a stroke, alt-tab out of fullscreen, lose your place,
come back… and the sentence is gone. So is a little of the joy.

Uyomi was made so that you never have to leave the story. Think of it as **Yomitan, but everywhere**: no longer stuck
in a browser tab, waiting for text a computer can select. **If you can see it on your screen, you can look it up.**

- 🏮 **Works anywhere**: games, visual novels, anime and films with Japanese subtitles, manga, scanned PDFs, any
  window, even text in images.
- 🔒 **100% local**: the screen is read on your PC and words are looked up in dictionaries stored on your PC. No
  account, no cloud, no internet needed once the dictionaries are installed, nothing leaves your computer.
- ⚡ **Quick**: a fraction of a second from key press to card, so you stay in the scene.
- 🧡 **Easy on the eyes**: a calm card that says what you need, then gets out of the way.

### Features

#### A dictionary card you'll enjoy reading

![Uyomi's Japanese dictionary cards, dark and light: furigana above the kanji, numbered meanings, an example sentence, a bar that shows how common the word is, and the compact one-line card](docs/cards.png)

- **Furigana where it belongs**: the reading sits above its kanji, as in a book.
- **Is it worth learning?** A small bar answers at a glance: full for the words you will meet every day, nearly empty
  for the rare ones. If you love numbers, one setting adds the JLPT level and the exact frequency rank.
- **Dark, light or tiny**: choose the theme, the size and the width, or the **compact card**, a single line with the
  word, its reading and two meanings.
- **Curious about a kanji? Click it**: the word opens, and each kanji shows its meaning and its readings, with the one
  used in this word in orange. Click again to close it.

![A click on a kanji opens the word on Uyomi's card: each kanji of 図書館 (library) above its meaning and its readings, the reading used in the word in orange](docs/kanji.png)

#### Everything around it

- **Reads any window, even games**: the screen is read on demand (no browser extension or text hooker needed),
  horizontal and vertical text, furigana ignored.
- **Offline dictionary built in**: meanings, conjugated forms traced back and named (読んだ → 読む, past), example
  sentences and kanji readings. Lengthen or shorten the matched word with one key. Add any Yomitan dictionary (.zip).
  Already a Yomitan user? Uyomi can look words up through Yomitan in your browser instead.
- **Anki sentence mining in one key**: Alt+A (or ＋) adds a clean card (through AnkiConnect) with the word, its
  reading with furigana, the meanings, the sentence you read it in, its kanji and, if you turn it on, its
  pronunciation (JapanesePod101). Words already in your collection are marked ✓: old friends, met again.
- **Made for games**: in **automatic mode**, reading follows the dialogue by itself, when the line changes or
  after the click that shows the next one, as quickly as you choose; a fixed area can be read in a fraction of a second;
  optionally, the game underneath stops seeing the mouse while you read (*Mouse on the overlay*).
- **Works with video too**: any video player, in the browser or not (Netflix, YouTube, VLC, mpv…), and even
  subtitles burned into the image (hardsubs), as long as the Japanese text is on screen.
- **Copy text**: hold Alt and move over text to select and copy it.
- **Optional pronunciation**: a ▶ button on the card and an audio field on Anki cards (JapanesePod101, off by
  default).
- **Private**: everything runs on your PC. The internet is only used to download dictionaries, and for the
  pronunciation if you turn it on.
- **English and French interface**: see [Languages](#languages).

### Learn Japanese with games, anime and manga

The best textbook is the story you can't put down. Uyomi is made for **immersion**: learning Japanese from the things
you already love, and turning the words you meet there into Anki cards (sentence mining). A word met in a scene that
moved you tends to stay with you longer than one from a list.

- **Video games and visual novels**: read the dialogue box as you play, without a texthooker (Textractor and the
  like) and without leaving fullscreen. Set a fixed area once and each new line is read in a fraction of a second.
- **Anime, dramas and films**: turn on Japanese subtitles, pause, press Alt+S and hover the words. Hardcoded
  subtitles work too, since Uyomi reads the image, not a subtitle file.
- **Manga and scanned books**: raw manga, scans and image-only PDFs, with vertical text and furigana handled.
- **A kanji you can't copy or type**: in a screenshot, a picture or a game menu, hover it and get its reading and
  meaning, no handwriting input needed.

### Languages

- **Interface**: English and French. Uyomi follows your system's language; change it in **Settings › General ›
  Language**. Other languages are welcome: a translation is one text file (see [CONTRIBUTING.md](CONTRIBUTING.md)).
- **Meanings**: in English by default (Jitendex). At the first start, the welcome window offers a second language
  (French, German, Spanish, Dutch, Hungarian, Russian, Slovenian, Swedish): its JMdict is shown under the English
  meanings, which stay as a backup since other languages know fewer words. Change it later in **Settings ›
  Dictionaries**.

### How Uyomi compares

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

## Installation

### What you need

- **Windows 10 or 11** (64-bit), or **macOS 13 Ventura or later**. Nothing else to install: the dictionaries
  download by themselves at the first start (about a minute, then everything works offline).
- Optional: **[Anki](https://apps.ankiweb.net/)** with the **[AnkiConnect](https://ankiweb.net/shared/info/2055492159)**
  add-on, to make flashcards.
- Optional: **a browser with [Yomitan](https://yomitan.wiki/)** (Firefox and forks such as Zen, Chrome, Edge,
  Brave), only if you prefer looking words up through it (see [below](#using-yomitan-in-your-browser-instead)).

**Text recognition** comes with your system, nothing to download: on Windows 11, the one of the **Snipping Tool**
(fast and very accurate; without it, Uyomi falls back to Windows' own text recognition, which makes more
mistakes); on a Mac, **Live Text**. **On Windows 10**, the Snipping Tool cannot read text: Uyomi uses Windows'
own text recognition, which needs its Japanese part. The welcome window and the setup check tell you when it is
missing and install it with their **Install Japanese OCR** button (Windows asks for administrator permission).
You can also do it yourself: in Windows **Settings › Time & Language › Language**, click **Add a language**,
choose **Japanese** and keep its **Optical character recognition** feature.

### Installation on Windows

1. Open the [latest release](../../releases/latest). Under **Assets**, click
   **`Uyomi-<version>-setup.exe`** to download it. (The **`-portable.zip`** is the same program without an
   installer: unzip it anywhere and double-click `Uyomi.exe`. The **`.dmg`** is the Mac app; the **Source code**
   files are for developers: you don't need them.)
2. Double-click the downloaded file. If Windows shows **"Windows protected your PC"**, click **More info**, then
   **Run anyway**: Uyomi is not code-signed yet (see [Troubleshooting](#windows)). No administrator rights are needed.
3. Follow the installer. Keep **Start Uyomi when signing in to Windows** checked if you want it ready every time,
   and leave **Start Uyomi now** checked at the end.
4. Uyomi's **う icon** appears next to the clock (if you don't see it, click the small **^** arrow next to
   the clock). The first time, the **Welcome** window opens by itself, and the dictionaries start downloading.
5. If the welcome window has a **Text recognition** section, Windows still lacks something to read the screen:
   click its button (**Get Snipping Tool**, or on Windows 10 **Install Japanese OCR**, see
   [What you need](#what-you-need)).
6. Continue with **[First steps](#first-steps)** below.

#### Updating

Download and run the new `setup.exe` over the old one: your settings and dictionaries are kept.

#### Uninstalling

In Windows **Settings › Apps**, find **Uyomi** in the list, then click **Uninstall**. Your settings and imported
dictionaries are kept for a later reinstall. To remove them too, delete these folders (paste each path into File
Explorer's address bar):

- `%APPDATA%\Uyomi` (settings)
- `%LOCALAPPDATA%\Uyomi` (imported dictionaries and the log)
- `%USERPROFILE%\.config\oneocr` (the copy of the Snipping Tool's text recognition)

### Installation on macOS

For a Mac with an **Apple chip** (M1 or later: Apple menu › **About This Mac** shows *Chip Apple M…*) and **macOS 13
Ventura** or later. With an Intel processor, see [from the source code](#installing-from-the-source-code-intel-macs)
below.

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

#### Mac differences

- Scrolling the page (trackpad or wheel) closes the overlay.
- Two options need macOS's **Accessibility** permission, asked when you turn them on: **On a highlighted word,
  the wheel changes its length**, and **Mouse on the overlay** (for games), both in **Settings › Keys and mouse**.
  Allow **Uyomi** in **System Settings › Privacy & Security › Accessibility**, then restart it.
- Uyomi's messages appear briefly under the menu bar.

#### Updating

Your settings and dictionaries are kept, but **macOS sees each new version as a new app**: the switches of the old
one stay on in System Settings, yet they no longer count, and Uyomi then cannot read the screen (or hold the wheel
on a word). Each time:

1. Quit Uyomi (う icon › **Quit**), download the new `.dmg` and drag **Uyomi** onto **Applications** again
   (choose **Replace**).
2. In **System Settings › Privacy & Security › Screen & System Audio Recording**, select **Uyomi** and click
   **−** to remove it. Do the same in **Accessibility** if Uyomi is there.
3. Open Uyomi: confirm the opening again (step 3 above), then give the permissions again as for a new app:
   **Allow screen access** in the setup check (or **+** › **Applications** › **Uyomi**), and **Accessibility**
   when macOS asks for it. Restart Uyomi once they are on.

#### Uninstalling

1. If you turned on opening at login, turn it off in **Settings › General**. Then quit Uyomi.
2. Move **Uyomi** from **Applications** to the Trash.
3. Move `~/Library/Application Support/Uyomi` (settings and imported dictionaries) to the Trash: in Finder,
   **Go › Go to Folder…** and paste that path.
4. In **System Settings › Privacy & Security**, remove **Uyomi** with **−** from **Screen & System Audio
   Recording** and **Accessibility**.

Installed from the source code: also move the **Uyomi** folder of your home folder to the Trash; the app is in
your home folder's **Applications** folder.

### Installing from the source code (Intel Macs)

For a Mac with an Intel processor (or to follow Uyomi's development). It takes about ten minutes, most of it
waiting for downloads, and no programming knowledge. You will type a few commands in the **Terminal** app: open
it with **Spotlight** (⌘ Space, type `Terminal`, press Return). For each command below, copy the line, paste it
in the Terminal (⌘V) and press **Return**, then wait until the Terminal shows its prompt again before the next one.

**Step 1: check your macOS version.** **Apple menu** (top left of the screen) › **About This Mac**: you need
**macOS 13 Ventura** or later.

**Step 2: install Apple's command line tools** (they bring `git`, used to download Uyomi, and the compiler that
builds the Uyomi app):

```bash
xcode-select --install
```

A window asks to install the *command line developer tools*: click **Install** and wait until it is done (a few
minutes). If the Terminal answers that they are *already installed*, go on.

**Step 3: install Python 3.11 or later.** The `python3` that comes with macOS is too old. Download the **macOS
installer** of the latest Python from [python.org/downloads](https://www.python.org/downloads/), open the `.pkg`
file and follow its steps. Then **quit the Terminal (⌘Q) and open it again**. (With
[Homebrew](https://brew.sh/), `brew install python` works too.)

**Step 4: download Uyomi** into your home folder (this creates a folder named **Uyomi** there; leave it where it
is, the app runs Uyomi from it):

```bash
cd ~ && git clone https://github.com/JosiolaMenace/Uyomi.git
```

**Step 5: install it.** One command does the rest: it checks your Mac, gives Uyomi its own copy of Python (in the
`.venv` folder, about 400 MB) with the libraries it needs, and makes **Uyomi.app** in your home folder's
**Applications** folder. It explains what is missing, if anything.

```bash
sh ~/Uyomi/packaging/install_mac.sh
```

It ends with *Done. Uyomi is installed.* You can quit the Terminal: from now on, you start Uyomi like any app
(Spotlight: ⌘ Space, `Uyomi`; Launchpad; or drag it to the Dock).

**Step 6: open Uyomi and allow it to read the screen**, as for the ready-made app: its **う icon** appears in the
menu bar and the **Welcome** window opens. In its **Text recognition** section, click **Allow screen access**,
turn on **Uyomi** in **System Settings › Privacy & Security › Screen & System Audio Recording** (if it is not in
the list, click **+** and choose **Uyomi** in your home folder's **Applications** folder), then restart Uyomi
(う icon › **Quit**, then open it again). Continue with **[First steps](#first-steps)**.

**Updating** (when a new version is out): quit Uyomi (う icon › **Quit**), then in the Terminal:

```bash
cd ~/Uyomi && git pull && sh packaging/install_mac.sh
```

and open Uyomi again. The app is kept as it is, so macOS keeps its permissions. (If the script says that it made
Uyomi.app again, macOS sees a new app: remove the old **Uyomi** with **−** in **Screen & System Audio
Recording**, and **Accessibility** if it is there, then allow it again.)

## Using Uyomi

### First steps

The same on Windows and Mac, once Uyomi runs (its う icon is next to the clock on Windows, in the menu bar on a
Mac).

1. **Dictionaries: nothing to do.** At the first start Uyomi downloads by itself the English meanings
   ([Jitendex](https://jitendex.org/)), how common each word is (the BCCWJ list) and the kanji (KANJIDIC), in
   about a minute. The **Welcome** window asks one question: meanings in a second language too (French, German,
   Spanish…)? Choose one and Uyomi adds that language's JMdict, shown under the English meanings. If the download
   fails (no internet), the welcome window offers **Try again**, and Uyomi tries again by itself at its next start.
2. **Try it.** Open some Japanese text (a web page, a game, an image), press **Alt+S** (**⌥S** on a Mac), then
   rest the mouse on a word: its card appears after 0.2 s. Press **Esc** or click outside the card to close it.
   On each card, a bar says how common the word is, from full (**very common**) to nearly empty (**rare**).
3. **More dictionaries** (optional): **Settings › Dictionaries › Recommended dictionaries…** downloads one in a
   click (JMdict in other languages, names…); **Import…** adds your own Yomitan `.zip` files (**do not unzip
   them**). The same list orders and removes them.

### Everyday use

#### Keys

On a Mac, **Alt** is the **⌥ Option** key (⌥S, ⌥⇧S, ⌥A).

| Keys | Action |
|---|---|
| **Alt+S** | Read the screen (again) |
| Rest the mouse on a word | Look up the word (after 0.2 s; or hold a key instead, such as Shift: **Settings › Reading**) |
| **Alt** + move | Select text and copy it |
| **Alt+A** or **＋** | Add the word to Anki (✓: already there, the mouse on it says in which deck, a click adds it anyway; **↗** shows it in Anki) |
| **D / A** | Lengthen / shorten the matched word, while a card is shown (D / Q on AZERTY keyboards; the mouse wheel does it too on Windows; on a Mac, turn it on in **Settings › Keys and mouse**) |
| **Esc**, or a click outside the card | Close |
| **Alt+Shift+S** | Draw a fixed area to read (for example a game's dialogue box) |

All keys can be changed in **Settings › Keys and mouse**.

#### Automatic mode (games, visual novels)

Read once with Alt+S: Uyomi then reads the same area again by itself, when what is on the screen changes, when a click
closes the overlay, or both. **Settings › Reading** has these two choices and a slider for the wait before reading
again (0 to 10 seconds). It belongs to the window you read: go to another one (Alt+Tab) and it pauses, come back and
it reads again. To follow a video on one screen while you work on the other, uncheck **Only in the window read**. Tabs
of a browser are all one window. Esc stops it until your next Alt+S. To turn the mode on or off: the menu of the う icon, or a
shortcut of your own (**Settings › Keys and mouse**, none at first).

#### The う icon

On Windows, the **left click** opens a quick menu (look up on hover, automatic mode, mouse on the overlay, area to
read, connection status) and the **right click** the full menu. On a Mac, a click on the う icon in the menu bar opens
one menu with everything. The full menu has, from top to bottom: **Read the screen**, **Choose the fixed
area…**, **Close the overlay**, **Area to read**, **Mouse on the overlay** (for games), **Settings…**, **Setup
check…**, **Help** (the guide, report a problem, the version) and **Quit**.

#### Areas to read

う menu › **Area to read**: the window under the mouse (default), around the mouse, the whole screen, or a fixed
area. A fixed area (Alt+Shift+S) is the fastest: draw it once around a game's dialogue box.

### Optional: Anki cards

1. Install [Anki](https://apps.ankiweb.net/) and its [AnkiConnect](https://ankiweb.net/shared/info/2055492159)
   add-on: in Anki, **Tools › Add-ons › Get Add-ons…**, paste the code `2055492159`, then restart Anki.
2. Keep Anki open while you read: **Alt+A** (or **＋** on the card) adds the word, with the sentence you read it
   in. The *Uyomi* note type and deck are created at your first card. A **✓** on the card means the word is
   already in your collection (**↗** shows it in Anki). Click it to add the word anyway, to the deck you chose; if
   that deck already has a card for it, the new one replaces it and keeps its review history.
3. A word **usually written in kana** (できる, 出来る) has two buttons: **漢** makes the usual card, **あ** a card in
   kana, with the kanji on the back only. (With the *Uyomi* note type; Alt+A is 漢.)

The deck, the card model, the pronunciation and the decks that count as "already known" are in **Settings ›
Anki**. The setup check (う menu › **Setup check…**) shows whether Anki answers.

### Using Yomitan in your browser instead

If you already use Yomitan with your own dictionaries and settings, Uyomi can ask it instead (the browser must
then be open while you read):

1. In **Settings › Dictionaries**, choose **Yomitan (browser)**.
2. In your browser, open **Yomitan's settings** and turn on **Enable Yomitan API** (if you do not see it, enable
   *Advanced* at the bottom left of the settings page).
3. Open **Setup check…**, click **Install the bridge** (the small program that lets Uyomi talk to Yomitan),
   then restart your browser.

### Settings

う menu › **Settings…**, in six tabs. Rest the mouse on a setting to see what it does. **Restore defaults**
undoes every change, **Help** opens this page, **Apply** tries the settings without closing the window.

| Tab | What you find there |
|---|---|
| **General** | Language of Uyomi, start with Windows / open at login on a Mac, the "Ready" notification |
| **Reading** | What Alt+S reads (window, around the mouse, whole screen, fixed area); hover or hold a key to look up, and the wait before the card; the key to copy text; the automatic mode |
| **Card** | Text size, width, background opacity, number of meanings, dark or light theme (with a live preview); compact card on one line; kanji readings always shown; ▶ pronunciation button; frequency details (JLPT level, rank) |
| **Dictionaries** | Built-in (offline) or Yomitan in the browser; the imported dictionaries (recommended ones in one click, import, order, remove); which one gives the meanings, and the optional second-language line |
| **Keys and mouse** | All the shortcuts; what a click and the wheel do on the overlay; **Mouse on the overlay** for games |
| **Anki** | Card model, deck, pronunciation on the cards, which decks count as "already known" |

## Help

### Troubleshooting

**Start with the setup check**: う menu › **Setup check…** tests the text recognition, the dictionaries (or
Yomitan), Anki and the keys, shows ✓ / ! / ✗ for each, and has a button to fix what is missing. If it shows
only ✓ and something still goes wrong, find your problem below.

#### Reading the screen

- **Nothing happens when I press Alt+S.** Another program may use the shortcut (YomiNinja uses Alt+S by
  default): Uyomi says so at startup. Change it in **Settings › Keys and mouse**. Also check that the う icon is
  there: Uyomi may not be running (open it again; it never opens twice).
- **"No text found", or the card never appears (Mac).** Without the **Screen Recording** permission, macOS gives
  Uyomi a picture without the text. **Setup check…** says so on its **Text recognition** line, with an **Allow
  screen access** button. Right after an update, see [Mac](#mac) below.
- **The text is read with mistakes (Windows).** Without the Snipping Tool, Uyomi uses Windows' own text
  recognition, which makes more mistakes: the setup check offers **Get Snipping Tool** (Windows 11).
- **Reading is slow.** Reading the whole screen takes half a second to a second; the window under the mouse or
  a fixed area (Alt+Shift+S) is faster.

#### Dictionaries

- **The dictionaries did not install** (no internet at the first start). Click **Try again** in the welcome
  window, or restart Uyomi once you are online: it installs them by itself. **Settings › Dictionaries ›
  Recommended dictionaries…** works too.
- **"Yomitan does not answer"** (only when Uyomi looks words up through Yomitan in the browser). The browser must
  be open, with *Enable Yomitan API* turned on in Yomitan. The icon's quick menu shows the connection state;
  **Setup check…** can reinstall the bridge.

#### Games

- **The card does not appear over my game.** Games in *exclusive fullscreen* do not let any window draw over
  them: switch the game to *windowed* or *borderless fullscreen*.
- **Nothing happens in a game started as administrator.** Windows does not let a normal program see the mouse
  and keys of an administrator one: start Uyomi as administrator too.
- **The game reacts to the mouse while I read** (hovering a word moves the game's cursor or camera). Turn on
  **Mouse on the overlay** (**Settings › Keys and mouse**, or the icon's quick menu): while the overlay is shown,
  the game no longer sees the mouse. A click outside the card, or the wheel outside the highlighted word, then
  closes the overlay and goes straight to the game, where Uyomi's pointer was (two options turn this off). Games
  that read raw mouse movements (*Raw Input*) may still receive them.

#### Windows

- **SmartScreen or my antivirus warns about Uyomi.** Uyomi is not code-signed yet, and it uses global shortcuts
  and a mouse hook, which some antivirus programs flag as suspicious. The source code is here; on SmartScreen,
  click *More info › Run anyway*.

#### Mac

- **After an update, Uyomi no longer reads the screen** (or scrolling on a word closes the overlay), although it
  is still turned on in System Settings. macOS treats each new version as a new app, and the old switch no longer
  counts. In **System Settings › Privacy & Security**, remove **Uyomi** with **−** from **Screen & System Audio
  Recording** and from **Accessibility**, then open Uyomi and allow it again ([steps](#updating-1)).
- **macOS refuses to open Uyomi the first time.** Uyomi is not signed by an Apple developer yet: in **System
  Settings › Privacy & Security**, click **Open Anyway** next to *"Uyomi" was blocked…* (once).

#### Undoing changes

- **I changed too many settings.** **Settings › Restore defaults** puts them all back (your dictionaries and the
  fixed area stay).

Still stuck? See [Reporting a problem](#reporting-a-problem).

### FAQ

#### How do I look up Japanese words in a video game?

Open the game, press **Alt+S** and rest the mouse on the word. Uyomi reads the image on your screen, so it needs no
texthooker, no patch and no particular game engine. For a game's dialogue box, draw a fixed area once with
**Alt+Shift+S**: each new line is then read even faster.

#### Can I use Yomitan outside the browser?

Yomitan itself lives in the browser. Uyomi brings the same idea to your whole screen: it reads the text as an image,
and uses the same dictionaries (Yomitan `.zip` files), or your own Yomitan if you prefer.

#### Can I read raw manga with it?

Yes, on any page shown on your screen, vertical text included. Rest the mouse on a word in the bubble: the
furigana beside the kanji do not get in the way.

#### I'm a beginner. Is it for me?

If you know your kana, yes. Start with something you like, look up what you need, and let the bar on the card tell
you which words are worth keeping. Nobody understands everything at first, and that's fine.

#### Does Uyomi work on Netflix, YouTube or anime streaming sites?

Yes, with Japanese subtitles turned on: pause, press Alt+S and hover any word. It also works in desktop players
such as VLC or mpv, and on hardcoded subtitles.

#### How do I look up a kanji I can't copy or type?

Press Alt+S and rest the mouse on it: Uyomi reads it from the screen, so it works in games, images, screenshots
and scans, with no handwriting input.

#### Is Uyomi a YomiNinja alternative?

Yes: like YomiNinja, it reads any window with OCR. The main difference: Uyomi comes with its own offline
dictionary, so no browser is needed, and Anki cards are one key away. See [How Uyomi compares](#how-uyomi-compares).

#### Does it work on Mac?

Yes, on macOS 13 Ventura or later, using the Mac's own Live Text recognition (see
[Installation on macOS](#installation-on-macos)).

#### Which dictionaries should I use?

The ones installed at the first start are enough: [Jitendex](https://jitendex.org/) for meanings and example
sentences, KANJIDIC for the kanji readings, and the BCCWJ frequency list. For other languages, see
[Languages](#languages); **Settings › Dictionaries › Recommended dictionaries…** adds more (JMdict in other
languages, names), and [Yomitan's dictionary page](https://yomitan.wiki/dictionaries/) lists many others.

#### Is Uyomi free? Does it send anything online?

Free and open source, with no account and no ads. Everything runs on your computer; see [Privacy](#privacy) for the
only things that ever use the internet.

### Reporting a problem

う menu › **Help › Report a problem…**: Uyomi copies its diagnostic and opens a [new issue](../../issues/new/choose)
page in your browser; paste the diagnostic there (Ctrl+V, ⌘V on a Mac) with the steps that lead to the problem.
The diagnostic lists your Windows or macOS version, Uyomi's version and settings and the state of each piece; it
contains no text you read and no user name. (**Help › Copy the diagnostic** only copies it, to send it elsewhere.)

## About the project

### Privacy

Everything happens on your computer: the screen is read by the system's own text recognition, words are looked up in
Uyomi's built-in dictionary (or your local Yomitan), cards go to your local Anki. Uyomi collects no statistics
and never checks anything online by itself. It downloads dictionaries from GitHub
([Jitendex](https://jitendex.org/), the BCCWJ list of [yomitan-dictionaries](https://github.com/Kuuuube/yomitan-dictionaries)
and [jmdict-yomitan](https://github.com/yomidevs/jmdict-yomitan)) at the first start and when you ask for one with
**Recommended dictionaries**; nothing you read is sent.
The only thing you read that can be sent over the internet is a word's writing and reading, to JapanesePod101, to
fetch its pronunciation, and only if you turn it on: the ▶ button (**Settings › Card**) sends the word when you
click it, the Anki pronunciation (**Settings › Anki**) when you add a card. Both are off by default. Uyomi's
bridge to Yomitan only answers programs of your own computer, never web pages. Settings are in `%APPDATA%\Uyomi`,
imported dictionaries and the log in `%LOCALAPPDATA%\Uyomi` (on a Mac, everything is in
`~/Library/Application Support/Uyomi`).

### Support Uyomi

Uyomi is free and open source, and it will stay that way: no paid version, no account, no ads. It is built by one
learner of Japanese, in spare time, for everyone who got tired of alt-tabbing to a dictionary every time a game
threw a kanji at them.

If it helps you read, you can buy me a coffee on **[Ko-fi](https://ko-fi.com/josiolamenace)** ☕

Not in a tipping mood? A ⭐ on this page, a bug report, or a word to a fellow learner helps just as much.
頑張りましょう！

[![Support Uyomi on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/josiolamenace)

### Building from source

See [CONTRIBUTING.md](CONTRIBUTING.md): running from source, tests, translations, building the installer and the
Mac app, and a map of the code.

### License and credits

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
  the built-in dictionary; so do the cards.

All third-party components and their licenses: [THIRD_PARTY.md](THIRD_PARTY.md).

> *How it started: "Claude: recode YomiNinja from scratch and make it better. Make no mistake."*
