"""The word of the card opening after a click on one of its kanji (card_motion)."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from uyomi.card import card_html
from uyomi.overlay import CardPopup

KANJI = {"食": {"onyomi": ["ショク"], "kunyomi": ["た.べる"], "definitions": ["eat", "food"]},
         "物": {"onyomi": ["ブツ"], "kunyomi": ["もの"], "definitions": ["thing"]},
         "今": {"onyomi": ["コン"], "kunyomi": ["いま"], "definitions": ["now"]},
         "年": {"onyomi": ["ネン"], "kunyomi": ["とし"], "definitions": ["year"]}}


def card(term, reading, opened):
    entry = {"headwords": [{"term": term, "reading": reading}],
             "definitions": [{"dictionary": "Jitendex.org", "entries": ["meaning"]}]}
    known = {c: KANJI[c] for c in term if c in KANJI}
    return card_html([entry], anki_button_shown=True, kanji_links=True, readings=known, kanji=known if opened else None)


@pytest.fixture
def popup():
    QApplication.instance() or QApplication([])
    popup = CardPopup(exclude_capture=False)
    popup.show()
    yield popup
    popup.finish_motion()
    popup.close()


def move(popup, html, place):
    before = popup.hold(html)
    popup.set_card(html)
    popup.move_from(before, place)
    popup._frames.stop()      # at the test's own pace


@pytest.mark.parametrize("term, reading", [("食べ物", "たべもの"), ("今年", "ことし"), ("食物食物食物", "しょくもつ")])
def test_the_word_opens_and_closes_without_losing_a_character(popup, term, reading):
    popup.set_card(card(term, reading, False))
    popup.move(200, 300)
    closed = popup.size()
    move(popup, card(term, reading, True), QPoint(200, 300))
    motion = popup.motion
    assert [g.text for g in motion.closed.glyphs] == [g.text for g in motion.opened.glyphs] == list(term)
    assert motion.card(0.0).size().toSize() == closed and motion.card(1.0).size().toSize() == popup.card_size
    assert popup.view.isHidden() and popup.shown_size().toSize() == popup.card_size
    # nothing of the kanji is under the line that only moves, and this line is not cut
    after = popup.view.document().find("meaning").block()
    top = popup.view.document().documentLayout().blockBoundingRect(after).top() + popup.view.y()
    assert top - 6 <= motion.opened.split <= top
    popup.finish_motion()
    assert popup.motion is None and not popup.view.isHidden() and popup.size() == popup.card_size
    move(popup, card(term, reading, False), QPoint(200, 300))      # and back
    assert popup.motion.opening(0.0) == 1.0 and popup.motion.opening(1.0) == 0.0
    popup.finish_motion()
    assert popup.size() == closed


def test_above_the_word_the_bottom_of_the_card_does_not_move(popup):
    popup.set_card(card("食べ物", "たべもの", False))
    popup.move(200, 400)
    bottom, html = 400 + popup.height(), card("食べ物", "たべもの", True)
    before = popup.hold(html)
    popup.set_card(html)
    popup.move_from(before, QPoint(200, bottom - popup.card_size.height()))
    motion = popup.motion
    assert motion.window == QRect(200, bottom - popup.card_size.height(), popup.card_size.width(),
                                  popup.card_size.height())
    for t in (0.0, 0.3, 1.0):
        assert abs(motion.window.y() + motion.card(t).bottom() - bottom) < 0.01
    image = QImage(popup.card_size, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    motion.paint(painter, 0.5)
    painter.end()


def test_kanji_read_together_are_tied(popup):
    popup.set_card(card("今年", "ことし", True))
    left, right = popup.ties()
    first, last = (found[0] for found, _count, _kana in popup._named_glyphs())
    middle = (first.left() + last.right()) / 2 + popup.view.x()
    assert abs((left[1].x() + right[1].x()) / 2 - middle) < 0.5 and left[0].x() < middle < right[0].x()
    popup.set_card(card("今年", "ことし", False))
    assert popup.ties() == []                                            # side by side: nothing to tie
    popup.set_card(card("食べ物", "たべもの", True))
    assert popup.ties() == []


def test_only_the_same_word_moves(popup):
    popup.set_card(card("食べ物", "たべもの", False))
    assert popup.hold(card("食べ物", "たべもの", False)) is None       # added to Anki: nothing opens
    assert popup.hold(None) is None
    move(popup, card("今年", "ことし", True), QPoint(200, 300))         # the wheel changed the word
    assert popup.motion is None and popup.pos() == QPoint(200, 300) and popup.size() == popup.card_size
    move(popup, card("今年", "ことし", False), QPoint(200, 300))
    assert popup.motion is not None
    popup.set_card(None)                                                 # the mouse has left: gone at once
    assert popup.motion is None and popup.isHidden()
