"""What the parts of the application share: the shortcuts' numbers, the worker threads, and the signals that bring
their results back to the interface's thread."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal

log = logging.getLogger("uyomi")
HK_READ, HK_CLOSE, HK_REGION, HK_ANKI, HK_SHORTER, HK_LONGER, HK_AUTO = 1, 2, 3, 4, 5, 6, 7


class Pool(ThreadPoolExecutor):
    """Worker pool whose unexpected errors go to the log (otherwise the ThreadPoolExecutor keeps them in
    results nobody reads: they would vanish silently)."""

    def submit(self, fn, /, *args, **kwargs):
        def run():
            try:
                return fn(*args, **kwargs)
            except Exception:
                log.exception("unexpected error (thread %s)", self._thread_name_prefix)
                raise
        return super().submit(run)


class Bridge(QObject):
    """Signals from the worker threads, handled in the UI thread."""
    hotkey = Signal(int)
    ocr_done = Signal(object, object, int)   # page, capture, number of the read (see App._read)
    ocr_failed = Signal(str, int)            # error, number of the read
    lookup_done = Signal(int, object, object)
    screen_checked = Signal(object, bool)
    closed_checked = Signal(object, object, bool)   # automatic mode, overlay closed: area, detector, has it changed?
    anki_done = Signal(object, object, object)   # card, result, (word, reading) it is about
    anki_opened = Signal(object, int, str)   # card, cards shown in Anki, error
    kanji_done = Signal(object, object, int)   # card, KANJIDIC entries {kanji: entry or None}, dictionary source
    text_settled = Signal(object)            # automatic re-read: the new text is still
    links = Signal(bool, bool)               # do Yomitan and Anki answer? (checked every 5 s)
    pointer = Signal()                       # mouse on the overlay: the pointer moved or a button was pressed
    warning = Signal(str)                    # error of a worker thread to report (notification)
    notice = Signal(str)                     # information from a worker thread (notification)
    audio_ready = Signal(object, str, str)   # card, result (found, missing…), MP3 file to play (or "")
    installed = Signal(object, object)       # dictionaries installed in the background: titles, error lines
    install_step = Signal()                  # one more dictionary dealt with, others to come
    settings_lists = Signal(int, object)     # number of the settings window, what Anki and Yomitan answered
    recognition_row = Signal(object)         # welcome: what is missing to read the screen (setup check's line)
