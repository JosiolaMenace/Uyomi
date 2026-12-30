# Changelog

## 1.5.0 (2026-12-30)

- Anki: a word usually written in kana has two buttons on the card. **漢** adds it as before; **あ** adds a card with
  the word in kana, in the sentence too, its kanji being on the back only. A word can have both cards.
- **Automatic mode**, for games and visual novels, replaces the two options that made Uyomi read again by itself. It
  reads again when what is on the screen changes, when a click closes the overlay, or both, after a wait chosen with a
  slider (0 to 10 seconds, by tenths). It pauses while you are in another window (Alt+Tab) and reads again when you
  come back; an option turns this off. It is turned on and off from the menu of the う icon, or with a shortcut of your
  own (none at first). The choices made in 1.4 are kept.

## 1.4.0 (2026-12-29)

- Anki: a word added again (✓, or Alt+A twice) no longer makes a second card in the chosen deck. If that deck already
  has a card of the same type for it, the new one replaces it, with its new sentence, and keeps its review history.
  The cards of your other decks are left alone.
- Card: ✓, already in Anki, says in which deck the word is, instead of its note type.

## 1.3.1 (2026-12-28)

- Windows: started from the last page of the installer, Uyomi read with Windows' less accurate text recognition until
  its next start. The installer makes the programs it starts prefer Windows' own libraries, and the Snipping Tool's
  recognition (OneOCR) then crashed on an older one.
- **The kanji of a word, larger**: click one, and the word opens, each kanji gliding above its meaning and its readings;
  click again to close it. In a long word, the kanji are side by side under it.
- Copying with Alt: the selection is in Uyomi's orange, deeper for a moment once the text is copied, instead of blue and
  green. The word looked up stays yellow.
- Card: no blinking text cursor any more after a click or a selection in it, and the mouse stays an arrow over its text.

## 1.3.0 (2026-12-26)

A new card, and a review of the whole app, tried with odd screens, odd dictionaries, a network that fails and an
Anki collection that changes meanwhile. Nothing to redo when updating, with one exception: on a Mac with two screens
of different sharpness, draw the fixed area again if it was on the second one.

- **A new card, in the colors of the icon.** The word is large, with its reading above its kanji (furigana), over a
  discreet う. A bar shows how common the word is, full for the most common ones, with a word beside it. The buttons
  are in the top right corner. The line of other possible words is gone; the length of the word can still be changed.
- **Exact values** if you want them: **Settings › Card › Frequency details** puts the JLPT level, the newspaper tag and
  the rank under the word.
- **Compact card** (**Settings › Card**, off at first): one line with the word, its reading and two translations, one
  for each main meaning. A click on the word or on ⌄ shows the whole card.
- **✓, already in Anki**: with the mouse on it, the card says in which note type, and ✓ turns into two ＋. A click then
  adds the word once more.
- **Each meaning on its own line again.** Recent versions of Jitendex mark their meanings differently: they were
  all read as a single one, on the card and on the Anki cards.
- The settings window has the colors of the card, light or dark like the system.
- **Dictionaries no longer make you wait.** Words are looked up and the settings open while a dictionary is
  imported or removed (they could stop for several seconds). The disk space of a dictionary removed or replaced is
  given back: it was kept, hundreds of MB after a few updates.
- A first installation cut short goes on at the next start. A damaged database is set aside for a new one, instead
  of refusing every import. The reason a file is refused is told in French too, and says what is wrong with it.
- **How common a word is.** Frequency dictionaries that count occurrences are understood: their numbers passed for
  ranks, and a word met 13 times for the 13th most common one. Those that give levels (JLPT, stars) are left out.
- The JLPT level of a common word no longer goes to a rarer one written the same (人気 is N3 read にんき, not ひとけ).
- **The card** covers the word only when it fits nowhere else, stays on its side while it shows the same word, goes
  beside the piece under the mouse when the word is cut by the end of a line (it went to the other end of the page),
  and is never cut on a small screen. Its margins follow the text size, and no
  English is left on a French card.
- The readings of the kanji are always those of the word shown, and are asked again after a failure. One
  definition written in an unusual way no longer hides the whole card.
- **Alt+S always answers.** A read given up or failed, or a screen that was locked for a moment, could block the
  next ones until a restart. Nothing is read under the darkened screen while you draw an area.
- **Anki.** ✓ and the new card are always for the word you asked for, even if the wheel changes it meanwhile, and
  in the reading you chose. **＋ again to add anyway** does add it. Deleting the deck, the note type or a note in
  Anki, or opening another profile, no longer needs a restart of Uyomi. An addition that fails is told even when
  its card is closed, and a refused card leaves no file in Anki.
- **Network.** An answer cut short, from Anki, Yomitan or a download, is told as such; half a pronunciation could
  end up on an Anki card.
- **Settings.** OK no longer undoes what was chosen meanwhile in the icon's menu or in the welcome window. The
  settings and the welcome window open at once, and every window fits a small screen. Settings that cannot be
  saved are told, and a settings file with a typing mistake is kept as `settings.json.damaged` instead of being
  lost.
- **Shortcuts.** A letter alone is refused for the shortcuts that work at any time (it could no longer be typed),
  and an unknown shortcut in the settings file gives the usual one: Uyomi did not start with some of them. With ⌘
  (Ctrl) held to look up on an AZERTY keyboard, ⌘Q shortens the word: pressed just after the card had closed, it
  quit the game. It now stays with Uyomi while the overlay is shown.
- **Copying with Alt held** works again when the system believes another key is still held: macOS can miss the release
  of a key, and every selection was then given up, whatever the key chosen for it.
- **Two screens on a Mac.** A MacBook and a monitor of another sharpness: the wrong part of the screen could be
  read, and the highlight was beside the words. When the screen of the fixed area is unplugged, Uyomi says so
  instead of reading elsewhere.
- Choosing an area: its size stays visible near the edges, it cannot go past the screen, and what is read is
  exactly what was drawn, whatever the corner it starts from.
- Pages full of text show their words sooner.
- macOS: sliders of a normal size, no cut text in the setup check, and one line that Live Text gives in disorder
  no longer prevents the whole page from being read.
- Windows: a shortcut changed in the settings replaces the former one, which kept working too, and `Ctrl++` no
  longer takes the Ctrl key alone. A copy of the Snipping Tool's recognition cut short is done again. The Yomitan
  bridge started from the source code works in a folder whose name has an accent.
- The diagnostic no longer contains rare kanji or full-width letters found in the log: like the rest of what you
  read, they are masked.
- For developers: `app.py` is split by subject into `app_*.py`; `CONTRIBUTING.md` has the map.

## 1.2.0 (2026-12-21)

- **First start in one window.** The basic dictionaries download and install by themselves, without a question:
  English meanings (Jitendex), how common each word is (BCCWJ) and the kanji (KANJIDIC). A welcome window asks
  only whether the meanings should also come in a second language, and installs its JMdict. It goes on in the
  background if the window is closed. The setup check stays (its **Setup check…** button), for Yomitan in the
  browser, Anki and other dictionaries.
- The first download failed (no Internet)? The welcome window offers **Try again**, and if Uyomi still has no
  dictionary at its next start, it installs the basic ones again by itself.
- Settings in six tabs instead of seven, the ones a newcomer needs first: **General**, **Reading**, **Card**,
  **Dictionaries** (now also which dictionary fills the card, and the second-language line), **Keys and mouse**
  (the shortcuts with the click, the wheel and the mouse on the overlay), **Anki**. Clearer labels, a
  **Restore defaults** button that undoes every change, and a **Help** button that opens the guide.
- The icon's menu: **Settings…** and **Setup check…** side by side, and a **Help** menu with the guide online,
  **Report a problem…** (the diagnostic copied, GitHub's issue page opened) and Uyomi's version. *Captured area*
  is now *Area to read*.
- New installations speak the system's language (English or French) instead of always English.
- macOS, from the source code: one command, `sh packaging/install_mac.sh`, installs or updates everything and
  makes the app (it keeps the app when nothing changed, so macOS keeps its permissions).
- README: a three-step quick start at the top, a table of contents, a Troubleshooting section and a map of the
  settings.
- Quick menu: the lookup key choices (Shift, Ctrl, Alt…) are gone; one item, **Look up on hover**, stays. Holding
  a key to look up is still chosen in **Settings › Reading**.
- The card shows one badge for how common a word is (**very common**, **common**, **uncommon**, **rare**)
  instead of a JLPT level, a newspaper tag and a frequency rank side by side. The details are still there:
  **Settings › Card › Frequency details**.
- macOS: turning on an option that needs the Accessibility permission opened two windows (macOS's request and
  System Settings), sometimes twice. It now opens macOS's request alone, once.
- **Ukiyomi is now Uyomi**, with a new icon: the hiragana う on an orange tile. Nothing to redo when updating:
  at its first start Uyomi moves the settings, the imported dictionaries and the Yomitan bridge from the
  Ukiyomi folders, keeps using the Ukiyomi note type in Anki until you rename it, and takes over Ukiyomi's
  start with Windows / at login. On Windows the installer updates the Ukiyomi installation in place. On a Mac,
  drag Uyomi to Applications, delete the old Ukiyomi app, and give Uyomi the Screen Recording (and, if used,
  Accessibility) permission again: macOS ties them to the app's name.

## 1.1.0 (2026-12-17)

- Setup check, dictionaries: a **Recommended dictionaries** button downloads and imports a dictionary in one
  click (JMdict in English, French, German, Spanish and other languages; KANJIDIC; JMnedict), from the
  jmdict-yomitan project. Languages other than English know fewer words: they are offered together with the
  English JMdict, which answers for the missing ones. Importing your own `.zip` files (Jitendex, frequency
  lists…) is still there.
- Importing a newer edition of a dictionary (the date in its name changes) replaces the older one instead of
  adding a second copy, and an import can be cancelled.
- Setup check, Anki: a button copies AnkiConnect's add-on code, and the line turns green by itself once Anki
  answers; Ukiyomi now checks that AnkiConnect really answers, not only that its port is open.
- Setup check, text recognition: Ukiyomi tests it by reading a sample text. On Windows 10 (or when the Snipping
  Tool's recognition is unavailable), an **Install Japanese OCR** button installs Windows' Japanese text
  recognition (Windows asks for administrator permission).
- Two screens with different scaling (for example 100 % and 150 %) on Windows: the overlay and the card now show
  on the screen that was read.
- Setup check: the checks run in the background, so the window shows at once and never freezes (it could
  freeze while reading its sample text or waiting for Anki).
- Visual novels: an option reads the same area again 1 to 5 s after a click closes the overlay (the click has
  shown the next line): **Settings › Reading › After a click closes the overlay**.
- Card: the conjugation applied to the word read is named in plain words (食べなかった ← negative · past).
- Card: the room kept below the word for the kanji readings (unfolded by a click on a kanji) is measured with
  their real readings when the built-in dictionary knows them, so the card no longer jumps for kanji with many
  readings.
- Settings › Card: sliders for text size, width and background opacity, number of meanings shown, and a live
  preview of the card.
- Settings: an **Apply** button uses the settings at once and keeps the window open, to try them and come back.
- Settings › Dictionary: a **Recommended dictionaries…** button, as in the setup check.
- OneOCR now and then crashed while starting, and Ukiyomi then read with Windows' less accurate recognition until
  the next restart: it now tries OneOCR once more, and goes back to it when the setup check finds it working.

- The pronunciation and the dictionary downloads have their secure connections checked by Windows or macOS, like a
  browser: on some PCs, and in the Mac app, they could be refused.
- macOS: a ready-made app, **`Ukiyomi-<version>-macOS-apple-silicon.dmg`** (Macs with an Apple chip): drag
  Ukiyomi to Applications, nothing else to install. It is built on GitHub with each version; Intel Macs still
  install from the source code.
- macOS: with **On a highlighted word, the wheel changes its length** already on, a new or updated Ukiyomi never
  asked for the Accessibility permission, and scrolling on a word silently closed the overlay. Ukiyomi now asks
  macOS itself (its dialog adds the right app to the list), and the log says whether Accessibility is granted.

Thanks to @Beurreboule for the guided setup (recommended dictionaries, AnkiConnect), the Japanese OCR test and
installation on Windows, and the two-screen fix.

## 1.0.0 (2026-12-04)

First public version. Out of the box: English interface, plain hover (the card appears when the mouse rests
0.2 s on a word), built-in offline dictionary (the setup check helps import the first one), mouse on the overlay
and pronunciation off; everything can be changed in Settings.

- Screen OCR on demand (Alt+S): window under the mouse, around the mouse, whole screen or a fixed area;
  horizontal and vertical Japanese, furigana ignored. OneOCR (Snipping Tool) with Windows OCR as a fallback;
  on Windows 10, Windows OCR once the Japanese language is added (the setup check opens the right settings).
- Hover lookups in the built-in dictionary (offline, the default): import Yomitan dictionary .zip files
  (Jitendex, JMdict, KANJIDIC, frequency lists…), same deinflection as Yomitan. Or through Yomitan in the browser,
  with Ukiyomi's own bridge to the extension, installed in one click from the setup check; the bridge answers
  programs of this computer only, never web pages.
- Dictionary card: meanings, reading, estimated JLPT level, frequency, example sentence, optional second-language
  line, other possible words, kanji readings, optional ▶ to hear the word (JapanesePod101, needs the internet);
  adjustable text size, dark or light theme.
- Anki: one-key cards with the sentence read on screen (without the name box of a game's dialogue window) and kanji
  tiles, optional pronunciation (off by default), "already known" marks across the whole collection.
- Made for games: optional automatic re-read when the dialogue changes, text copy by selection; optionally, the
  mouse is held on the overlay while reading, and a click or the wheel outside the card goes straight to the
  game.
- Settings in tabs (Reading, Mouse, Dictionary, Card, Shortcuts, Anki, General), setup check window, diagnostic
  for bug reports, English and French interface, installer and portable version; the license texts of
  everything inside the app are in its `licenses` folder.
- macOS 13+: Ukiyomi.app in a `.dmg` for Apple silicon, nothing else to install (Intel Macs: from source, with
  `packaging/make_mac_launcher.sh` for an Ukiyomi.app launcher). Live Text reads the screen at Retina
  sharpness, vertical text included, with the Vision framework as a fallback; ⌥S / ⇧ shortcuts, menu bar icon,
  Yomitan bridge for Firefox, Zen, Chrome, Edge and Brave, opening at login; scrolling the page closes the
  overlay (optionally, on a highlighted word, the wheel changes its length), and Ukiyomi's messages show
  briefly under the menu bar; mouse on the overlay for games (Quartz event tap, off by default). Both options
  need the Accessibility permission, which Ukiyomi asks for when one of them is turned on.
