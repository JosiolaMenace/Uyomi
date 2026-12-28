"""Step 2 tests: shortcuts, card, changed-screen detection, placement and rendering of the overlay."""
import threading

import pytest
from PIL import Image, ImageDraw

from uyomi.card import card_html, short_dict
from uyomi.change import ChangeDetector
from uyomi.native.windows.input import IS_WINDOWS, MOD_ALT, MOD_CONTROL, parse_hotkey
from uyomi.yomitan import extract_senses


# ------------------------------------------------------------------ shortcuts
def test_parse_hotkey():
    assert parse_hotkey("alt+s") == (MOD_ALT, ord("S"))
    assert parse_hotkey("Ctrl + Alt + F12") == (MOD_CONTROL | MOD_ALT, 0x7B)
    assert parse_hotkey("esc") == (0, 0x1B)
    for bad in ["", "hyper+s", "alt+é"]:
        with pytest.raises(ValueError):
            parse_hotkey(bad)


@pytest.mark.skipif(not IS_WINDOWS, reason="Windows uniquement")
def test_hotkey_thread_roundtrip():
    from uyomi.native.windows.input import HotkeyThread
    got, ev = [], threading.Event()
    hk = HotkeyThread(lambda i: (got.append(i), ev.set()))
    hk.start()
    try:
        assert hk.register(41, "ctrl+alt+shift+f11")
        other = HotkeyThread(lambda i: None)
        other.start()
        assert not other.register(42, "ctrl+alt+shift+f11")  # already taken
        other.stop()
        hk.simulate(41)
        assert ev.wait(1) and got == [41]
    finally:
        hk.stop()
        hk.join(1)
    assert not hk.is_alive()


# ------------------------------------------------------------------ card
JITENDEX_LIKE = {"type": "structured-content", "content": [
    {"tag": "span", "title": "Ichidan verb", "data": {"code": "v1"}, "content": "1-dan"},
    {"tag": "ol", "content": [
        {"tag": "li", "data": {"sense-number": "1"}, "content": [
            {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": "to eat"}]},
            {"tag": "div", "data": {"content": "extra-info"}, "content": "EXEMPLE À IGNORER"}]},
        {"tag": "li", "data": {"sense-number": "2"}, "content": [
            {"tag": "span", "title": "colloquial", "content": "col"},
            {"tag": "ul", "data": {"content": "glossary"}, "content": [
                {"tag": "li", "content": "to live on"}, {"tag": "li", "content": "<b>"}]}]}]}]}


def test_extract_senses_keeps_glosses_and_tags_only():
    senses = extract_senses([JITENDEX_LIKE])
    assert [(s.tags, s.glosses) for s in senses] == [(["1-dan"], ["to eat"]), (["1-dan", "col"], ["to live on", "<b>"])]
    assert [s.glosses for s in extract_senses(["manger", "  "])] == [["manger"]]


EXAMPLE = {"tag": "div", "data": {"content": "extra-info"}, "content": {
    "tag": "div", "data": {"content": "example-sentence"}, "content": [
        {"tag": "div", "data": {"content": "example-sentence-a"}, "content": [
            "もっと", {"tag": "ruby", "content": ["果", {"tag": "rt", "content": "くだ"}]}, "物を",
            {"tag": "span", "data": {"content": "example-keyword"}, "content": "食べる"}, "べきです。"]},
        {"tag": "div", "data": {"content": "example-sentence-b"}, "content": [
            "You should eat more fruit.", {"tag": "span", "data": {"content": "attribution-footnote"}, "content": "[1]"}]}]}}


@pytest.mark.parametrize("data", [None, "x", ["glossary"], 3, {"content": ["glossary"]}, {"content": {"a": 1}}])
def test_a_definition_written_in_an_odd_way_does_not_lose_the_card(data):
    """The whole card gave way to an error when one part of one definition was not described as Yomitan expects."""
    odd = {"type": "structured-content", "content": [
        {"tag": "div", "data": data, "content": "manger"}, None, 5,
        {"tag": "span", "title": "noun", "data": data, "content": "nom"},
        {"tag": "div", "data": {"content": "example-sentence"}, "content": [
            {"tag": "div", "data": data, "content": "x"},
            {"tag": "div", "data": {"content": "example-sentence-a"}, "content": {"data": data, "content": "食べる。"}},
            {"tag": "div", "data": {"content": "example-sentence-b"}, "content": [{"data": data, "content": "I eat."}]}]}]}
    entry = {"headwords": [{"term": "食べる", "reading": "たべる"}],
             "definitions": [{"dictionary": "A", "entries": [odd]}, {"dictionary": "B", "entries": ["avaler"]}]}
    html = card_html([entry])
    assert "食べる" in html and "manger" in html


def test_usually_kana_is_shown_when_the_main_sense_says_so():
    uk = {"type": "structured-content", "content": [
        {"tag": "span", "title": "Ichidan verb", "data": {"code": "v1"}, "content": "1-dan"},
        {"tag": "span", "title": "word usually written using kana alone", "data": {"code": "uk"}, "content": "kana"},
        {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": "to be able to do"}]}]}
    senses = extract_senses([uk])
    assert senses[0].usually_kana and senses[0].codes == ["v1", "uk"]

    def entry(term, reading, content):
        return {"headwords": [{"term": term, "reading": reading}],
                "definitions": [{"dictionary": "Jitendex.org", "entries": [content]}]}
    assert "surtout en kana" in card_html([entry("出来る", "できる", uk)])
    assert "surtout en kana" not in card_html([entry("できる", "できる", uk)])        # already written in kana
    assert "surtout en kana" not in card_html([entry("食べる", "たべる", JITENDEX_LIKE)])


def test_examples_are_extracted_without_furigana():
    content = {"type": "structured-content", "content": [{"tag": "li", "data": {"sense-number": "1"}, "content": [
        {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": "to eat"}]}, EXAMPLE]}]}
    ex = extract_senses([content])[0].examples[0]
    assert ex.jp_html == "もっと果物を<span class='kw'>食べる</span>べきです。"
    assert ex.en == "You should eat more fruit."


def test_minimal_card_order_and_content():
    content = {"type": "structured-content", "content": [{"tag": "li", "data": {"sense-number": "1"}, "content": [
        {"tag": "ul", "data": {"content": "glossary"}, "content": [{"tag": "li", "content": g} for g in
                                                                 ["to eat", "to dine", "to feed", "to munch"]]},
        EXAMPLE]}]}
    entry = {"headwords": [{"term": "食べる", "reading": "たべる", "sources": [{"originalText": "食べた"}],
                            "tags": [{"name": "⭐"}, {"name": "news13k"}]}],
             "frequencies": [{"dictionary": "BCCWJ", "frequency": 266, "headwordIndex": 0},
                             {"dictionary": "BCCWJ", "frequency": 199, "headwordIndex": 0}],
             "inflectionRuleChainCandidates": [{"inflectionRules": [{"name": "-た"}]}],
             "definitions": [{"dictionary": "Jitendex.org [2025-03-04]", "entries": [content]},
                             {"dictionary": "JMdict (French) [2025-03-17]", "entries": ["manger"]},
                             {"dictionary": "JMdict (French) [2025-03-17]", "entries": ["se <nourrir>"]}]}
    other = {"headwords": [{"term": "食", "reading": "しょく"}], "definitions": []}
    h = card_html([entry, other], frequency_details=True)
    order = [h.index(x) for x in ["べる</span>", "news13k", "BCCWJ&nbsp;<b>199</b>", "食べた ← passé",
                                  "to eat; to dine; to feed; …", "You should eat more fruit.",
                                  "manger · se &lt;nourrir&gt;", "icon:bar10"]]
    assert "しょく" not in h                       # the other possible words are not on the card
    assert order == sorted(order)
    assert "[1]" not in h and "くだ" not in h  # neither source reference nor furigana in the example
    assert short_dict("Jitendex.org [2025-03-04]") == "Jitendex.org"


# ------------------------------------------------------------------ changed screen
def _frame(text_color=0, clock="12:00", shift=0):
    im = Image.new("RGB", (800, 400), "white")
    d = ImageDraw.Draw(im)
    for i in range(6):  # "dialogue": dark bars imitating text
        d.rectangle([60 + i * 100, 300 + shift, 130 + i * 100, 330 + shift], fill=(text_color,) * 3)
    d.text((740, 10), clock, fill="black")
    return im


def test_change_detector_ignores_small_changes_but_sees_new_text():
    regions = [(50, 290, 700, 340), (735, 5, 790, 25)]  # dialogue + clock
    det = ChangeDetector(_frame(), regions)
    assert not det.changed(_frame())                       # identical
    assert not det.changed(_frame(clock="12:01"))          # only the clock changes
    assert det.changed(_frame(shift=40))                   # the text moved (scrolling / new line of dialogue)


# ------------------------------------------------------------------ overlay
def test_place_popup_and_runs():
    from PySide6.QtCore import QPointF, QRectF, QSizeF

    from uyomi.model import Box, Char
    from uyomi.overlay import place_popup, runs
    area = QRectF(0, 0, 1000, 800)
    below = place_popup(QRectF(100, 100, 60, 30), QSizeF(300, 200), area, vertical=False)
    assert below == QPointF(100, 138)
    above = place_popup(QRectF(100, 700, 60, 30), QSizeF(300, 200), area, vertical=False)
    assert above.y() == 700 - 8 - 200
    left = place_popup(QRectF(900, 100, 30, 120), QSizeF(300, 200), area, vertical=True)
    assert left.x() == 900 - 8 - 300
    clamped = place_popup(QRectF(950, 100, 40, 30), QSizeF(300, 200), area, vertical=False)
    assert clamped.x() == 1000 - 300 - 4
    chars = [Char("a", Box(10 + 20 * i, 10, 20, 20)) for i in range(3)] + [Char("b", Box(10, 60, 20, 20))]
    assert [len(r) for r in runs(chars)] == [3, 1]


def test_overlay_renders_highlight_and_popup():
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from uyomi.model import Box, Char
    from uyomi.overlay import Overlay
    QApplication.instance() or QApplication([])
    ov = Overlay(exclude_capture=False)
    ov.cover(QRect(0, 0, 800, 600), 1.0, (0, 0))
    span = [Char(c, Box(110 + 20 * i, 110, 20, 20)) for i, c in enumerate("日本")]
    ov.set_hover(span[0], span, "<b>日本</b> 【にほん】<div>Japan</div>", vertical=False)
    img = QImage(800, 600, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    ov.render_all(p)   # overlay + card window
    p.end()
    hl = img.pixelColor(120, 110)            # in the highlighted word: yellow tint
    assert hl.red() > 200 and hl.blue() < 230
    popup = img.pixelColor(400, 140)         # in the card (below the word): dark background
    assert popup.red() < 80
    assert img.pixelColor(700, 500) == QColor("white")  # elsewhere: transparent


def test_card_popup_is_selectable_and_plus_link_emits():
    from PySide6.QtCore import QUrl
    from PySide6.QtWidgets import QApplication

    from uyomi.card import ADD_LINK, card_html
    from uyomi.overlay import CardPopup
    app = QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    entry = {"headwords": [{"term": "食べる", "reading": "たべる"}],
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["to eat"]}]}
    popup.set_card(card_html([entry], anki_button_shown=True))
    assert popup.height() > 40 and popup.view.height() > 20       # size fitted to the content
    got = []
    popup.link_clicked.connect(got.append)
    popup.view.anchorClicked.emit(QUrl(ADD_LINK))                   # click on "＋"
    assert got == [ADD_LINK]
    saved = app.clipboard().text()                                  # the clipboard is given back intact
    try:
        popup.view.selectAll()
        popup.view.copy()                                           # Ctrl+C
        assert "to eat" in app.clipboard().text() and "食べる" in app.clipboard().text()
    finally:
        app.clipboard().setText(saved)
    popup.set_card(None)
    assert popup.html is None and not popup.isVisible()


def test_popup_goes_above_when_unfolded_kanji_would_not_fit_below():
    """Card that fits below the word, but no longer once the kanji are unfolded: placed above right away, so
    that a click on a kanji does not make it jump onto the word (the mouse would leave it, the card would close)."""
    from PySide6.QtCore import QRectF, QSizeF

    from uyomi.overlay import place_popup
    area, word = QRectF(0, 0, 1000, 800), QRectF(100, 500, 60, 30)
    assert place_popup(word, QSizeF(300, 200), area, vertical=False).y() == 538            # fits: below
    above = place_popup(word, QSizeF(300, 200), area, vertical=False, room=300)            # 538 + 300 > 800
    assert above.y() == 500 - 8 - 200
    grown = place_popup(word, QSizeF(300, 300), area, vertical=False, room=300)            # unfolded: upwards
    assert grown.y() + 300 == above.y() + 200


def test_card_popup_measures_unfolded_card():
    from PySide6.QtWidgets import QApplication

    from uyomi.app_card import KANJI_PLACEHOLDER
    from uyomi.card import card_html
    from uyomi.overlay import CardPopup
    QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    entry = {"headwords": [{"term": "食事", "reading": "しょくじ"}],
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["meal"]}]}
    folded = card_html([entry], kanji_links=True)
    unfolded = card_html([entry], kanji_links=True, kanji={c: KANJI_PLACEHOLDER for c in "食事"})
    popup.set_card(folded, unfolded=unfolded)
    assert popup.room > popup.height() + 30          # two more lines of kanji
    # safety margin: higher than the measured unfolded card (real kanji with longer meanings)
    popup.set_card(unfolded)
    assert popup.room == 0
    popup.set_card(folded, unfolded=unfolded)
    assert popup.room >= popup.height() * 1.15 or popup.room >= popup.height() + 40
    popup.set_card(folded)
    assert popup.room == 0


def test_popup_stays_out_of_the_taskbar():
    """Taskbar at the bottom: the room below the word is counted without it, the card does not go under it."""
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import QApplication

    from uyomi.overlay import Overlay
    QApplication.instance() or QApplication([])
    ov = Overlay(exclude_capture=False)
    ov.resize(1000, 800)
    ov._usable = QRectF(0, 0, 1000, 752)              # 48 px taskbar
    ov.popup.set_card("<div>x</div>")
    ov.popup.resize(300, 200)
    ov.popup.room = 220
    ov._rect = lambda chars: QRectF(100, 500, 60, 30)  # word at 530: 538 + 220 > 752 - 4, but < 800
    ov.span, ov.vertical = [object()], False
    r = ov.popup_rect()
    assert r.bottom() <= 500                          # above the word, not under the taskbar
    ov._usable, ov.span = None, [object()]            # another word, whole screen: the card fits below
    assert ov.popup_rect().top() == 538


def test_room_below_is_measured_with_the_real_kanji_readings_when_known():
    """A kanji with many readings (生) takes more room than the typical readings: when they are known, the
    room kept below the word is measured with them, so that a click on the kanji never lacks room."""
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication

    from uyomi.app_card import apply_lookup
    QApplication.instance() or QApplication([])
    seen = []
    overlay = SimpleNamespace(set_hover=lambda *a, unfolded=None: seen.append(unfolded))
    block = SimpleNamespace(span=lambda offset, n: [], vertical=False)
    hit = SimpleNamespace(char=None, block=block, offset=0)
    entry = {"headwords": [{"term": "生", "reading": "せい"}], "maxOriginalTextLength": 1,
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["life"]}]}
    many = {"生": {"onyomi": ["セイ", "ショウ"], "definitions": ["life", "genuine", "birth"],
                   "kunyomi": ["い.きる", "い.かす", "い.ける", "う.まれる", "う.まれ", "うまれ", "う.む", "お.う",
                               "は.える", "は.やす", "き", "なま", "なま-", "な.る", "な.す", "む.す", "-う"]}}
    apply_lookup(overlay, hit, [entry])
    apply_lookup(overlay, hit, [entry], kanji_measure=many)
    typical, real = seen
    assert "genuine" in real and "genuine" not in typical                  # measured with the real readings


def test_no_text_cursor_in_the_card_but_its_text_can_still_be_copied():
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QFocusEvent, QTextCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from uyomi.overlay import CardPopup
    app = QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    popup.set_card("<div class='sense'>to eat</div>")
    view = popup.view
    before = view.grab().toImage()

    def focused():
        """The card with the keyboard, as after a click in it."""
        QApplication.sendEvent(view, QFocusEvent(QEvent.Type.FocusOut))
        QApplication.sendEvent(view, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason))
        return view.grab().toImage()
    assert focused() == before
    view.setCursorWidth(2)
    assert focused() != before                             # the check does see a text cursor
    view.setCursorWidth(0)
    assert view.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor
    view.moveCursor(QTextCursor.MoveOperation.Start)
    view.moveCursor(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
    assert popup.selected_text() == "to eat"
    saved = app.clipboard().text()                         # the clipboard is given back intact
    try:
        for _ in range(8):   # another program (clipboard history…) may hold the clipboard for a moment
            QTest.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
            if app.clipboard().text() == "to eat":
                break
            QTest.qWait(250)
        assert app.clipboard().text() == "to eat"
        QTest.qWait(250)
    finally:
        app.clipboard().setText(saved)
