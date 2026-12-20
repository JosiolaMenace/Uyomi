"""First start: a single simple window. The basic dictionaries install by themselves in the background (English
meanings, how common words are, kanji: no question), and the window only asks whether the meanings should
also come in a second language. Everything else (Yomitan in the browser, Anki, other dictionaries, ZIP files)
stays in the setup check and the settings, for those who want it.

The download and the import go on after the window is closed; the app is told when they are done.
"""
from __future__ import annotations

import logging
import queue
import threading
from typing import Callable, Optional

from .i18n import tr

log = logging.getLogger(__name__)
NO_SECOND = ""   # value of the "No, English is enough" choice


def suggested_second_language(interface: str) -> str:
    """Second language offered first: the interface's, if a JMdict exists in it (French interface -> french);
    none for English."""
    from .dictionary_ui import LANGUAGE_CODES
    return next((lang for lang, code in LANGUAGE_CODES.items() if code == interface and lang != "english"),
                NO_SECOND)


class Installer:
    """Downloads and imports dictionaries one after the other, in one background thread, in the order asked.
    More can be asked while it works (the second language chosen after the basic ones started). The callbacks
    are called in the background thread: `progress(label, done, total)`, then `finished(imported, errors)`
    once nothing is left to do."""

    def __init__(self, local, progress: Callable[[str, int, int], None],
                 finished: Callable[[list[str], list[str]], None]) -> None:
        self.local, self.progress, self.finished = local, progress, finished
        self._queue: queue.Queue[str] = queue.Queue()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.imported: list[str] = []
        self.errors: list[str] = []
        self.failed_names: list[str] = []   # files that could not be installed, while working
        self.last_failed: list[str] = []    # the same, for the last batch told: "Try again" installs them

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def add(self, names) -> None:
        with self._lock:
            for name in names:
                self._queue.put(name)
            if not self.busy:
                self._thread = threading.Thread(target=self._work, name="install", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        from .dictionary_ui import install_dictionaries
        done, failed = [], []
        try:
            while True:
                with self._lock:
                    try:
                        name = self._queue.get_nowait()
                    except queue.Empty:
                        # under the lock: an add() from now on starts a new thread, which reports its own files
                        self._thread = None
                        done, failed = self.imported, self.errors
                        self.last_failed = self.failed_names
                        self.imported, self.errors, self.failed_names = [], [], []   # told once
                        break
                imported, errors = install_dictionaries(self.local, [name], self.progress)
                with self._lock:
                    self.imported += imported
                    self.errors += errors
                    if errors:
                        self.failed_names.append(name)
        finally:
            try:
                self.local.store.close()   # this thread's connection to the database
            except Exception:  # noqa: BLE001
                pass
        self.finished(list(done), list(failed))


def WelcomeDialog(installer_state: Callable[[], tuple], interface: str,
                  read_key: str, screen_row=None, open_setup: Optional[Callable[[], None]] = None, parent=None,
                  retry: Optional[Callable[[], None]] = None):
    """The first start's window. `installer_state()` -> (label, done, total, busy[, failed]), read every half
    second; `retry`: installs again what failed (no Internet at first…), offered by a "Try again" button while
    nothing is installing and something failed. `screen_row`: the setup check's text recognition line when
    something is missing there (Mac: Screen Recording permission; Windows: OneOCR files), else None. After
    exec(), `dialog.second_language` holds the language chosen for the meanings ("french"…) or NO_SECOND."""
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                                   QVBoxLayout)
    from .dictionary_ui import LANGUAGES
    from .icon import app_icon

    class Dialog(QDialog):
        def __init__(self) -> None:
            super().__init__(parent)
            self.setWindowTitle(tr("Welcome to Uyomi"))
            self.setMinimumWidth(500)
            self.second_language = NO_SECOND
            layout = QVBoxLayout(self)
            layout.setSpacing(14)

            head = QHBoxLayout()
            logo = QLabel()
            logo.setPixmap(app_icon().pixmap(64, 64))
            head.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
            title = QLabel(f"<span style='font-size:20px; font-weight:600;'>{tr('Welcome to Uyomi')}</span><br>"
                           + tr("Read Japanese on your screen: point at a word to see what it means."))
            title.setWordWrap(True)
            head.addWidget(title, 1)
            layout.addLayout(head)

            # 1. the basic dictionaries, already on their way
            self.status = QLabel()
            self.status.setWordWrap(True)
            self.bar = QProgressBar()
            self.bar.setTextVisible(False)
            self.retry = QPushButton(tr("Try again"))
            self.retry.setAutoDefault(False)
            self.retry.setVisible(False)
            if retry is not None:
                self.retry.clicked.connect(lambda: (retry(), self.update_state()))
            layout.addWidget(self._section(tr("Dictionaries"), tr(
                "Uyomi is installing what it needs: English meanings, how common each word is, and the kanji. "
                "Nothing to do, it goes on even if you close this window."), self.status, self.bar, self.retry))

            # 2. the only question
            self.language = QComboBox()
            self.language.addItem(tr("No, English is enough"), NO_SECOND)
            for title_, lang in LANGUAGES.items():
                if lang != "english":
                    self.language.addItem(title_, lang)
            self.language.setCurrentIndex(max(self.language.findData(suggested_second_language(interface)), 0))
            layout.addWidget(self._section(tr("Meanings in another language too?"), tr(
                "Shown under the English ones. Fewer words are translated than in English."), self.language))

            # 3. reading the screen: only when the system still needs something
            if screen_row is not None:
                buttons = []
                for label, action in screen_row.actions:
                    b = QPushButton(label)
                    b.clicked.connect(lambda _=False, a=action: self._note(a()))
                    buttons.append(b)
                self.screen_note = QLabel()
                self.screen_note.setWordWrap(True)
                self.screen_note.setVisible(False)
                layout.addWidget(self._section(screen_row.title, screen_row.detail, *buttons, self.screen_note))

            hint = QLabel(tr("Then press {key} to read the screen, and point at a word.").format(key=read_key))
            hint.setWordWrap(True)
            layout.addWidget(hint)

            footer = QHBoxLayout()
            if open_setup is not None:
                more = QPushButton(tr("Setup check…"))
                more.setFlat(True)
                more.setAutoDefault(False)
                more.setToolTip(tr("Anki, other dictionaries, Yomitan in the browser: each piece checked, with "
                                   "a button to fix it"))
                more.clicked.connect(lambda: (self.accept(), open_setup()))
                footer.addWidget(more)
            footer.addStretch(1)
            start = QPushButton(tr("Start"))
            start.setDefault(True)
            start.clicked.connect(self.accept)
            footer.addWidget(start)
            layout.addLayout(footer)

            self.timer = QTimer(self)
            self.timer.timeout.connect(self.update_state)
            self.timer.start(500)
            self.update_state()

        @staticmethod
        def _section(heading: str, text: str, *widgets) -> QFrame:
            frame = QFrame()
            frame.setFrameShape(QFrame.Shape.StyledPanel)
            col = QVBoxLayout(frame)
            label = QLabel(f"<b>{heading}</b><br>{text}")
            label.setWordWrap(True)
            col.addWidget(label)
            for w in widgets:
                col.addWidget(w)
            return frame

        def _note(self, text: Optional[str]) -> None:
            self.screen_note.setText(text or "")
            self.screen_note.setVisible(bool(text))

        def update_state(self) -> None:
            label, done, total, busy, *rest = installer_state()
            failed = bool(rest and rest[0])
            self.status.setText(label)
            self.bar.setVisible(busy)
            self.retry.setVisible(retry is not None and failed and not busy)
            self.bar.setMaximum(total if busy and total > 0 else 0)
            self.bar.setValue(done if total > 0 else 0)

        def done(self, result: int) -> None:   # Start, Setup check… or the window closed: the choice shown
            self.second_language = self.language.currentData()
            self.timer.stop()
            super().done(result)

    return Dialog()
