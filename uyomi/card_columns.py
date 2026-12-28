"""The columns of the kanji on the card, once laid out: each kanji exactly above its meaning and its readings (whatever
kana follow it), the first column in line with the text of the card, the same space between all of them. HTML tables
give each column a share of the free space instead, and cut the readings anywhere."""
from __future__ import annotations

from PySide6.QtGui import QFontMetricsF, QTextCursor, QTextDocument, QTextLength, QTextTable

from .kanji import SEPARATOR, is_own_kanji

GAP, SMALLEST_GAP = 26, 10   # between two columns, in pixels at 100 %


def _block(table: QTextTable, row: int, column: int):
    return table.cellAt(row, column).firstCursorPosition().block()


def _width(block) -> float:
    """Of the text on a single line."""
    return block.layout().maximumWidth() if block.text() else 0.0


def _kana_around(block) -> tuple[float, float]:
    """Width of the kana before and after the kanji of this cell."""
    text, line = block.text(), block.layout().lineAt(0)
    at = next((i for i, c in enumerate(text) if is_own_kanji(c)), None)
    if at is None or not line.isValid():
        return 0.0, 0.0
    start = len(text[:at].encode("utf-16-le")) // 2
    end = start + len(text[at].encode("utf-16-le")) // 2

    def x(position: int) -> float:
        value = line.cursorToX(position)
        return float(value[0] if isinstance(value, tuple) else value)
    return x(start) - x(0), x(block.length() - 1) - x(end)


def _set_padding(table: QTextTable, row: int, column: int, left: float, right: float) -> None:
    cell = table.cellAt(row, column)
    fmt = cell.format().toTableCellFormat()
    fmt.setLeftPadding(left)
    fmt.setRightPadding(right)
    cell.setFormat(fmt)


def share(needs: list[float], room: float, least: list[float]) -> list[float]:
    """Widths of the columns: what each needs, or, when they do not all fit, the widest ones reduced to the same
    width, but never under what their characters take (`least`)."""
    if sum(needs) <= room:
        return list(needs)
    low, high = 0.0, max(needs)
    for _ in range(30):
        level = (low + high) / 2
        if sum(min(need, max(level, floor)) for need, floor in zip(needs, least)) > room:
            high = level
        else:
            low = level
    return [min(need, max(low, floor)) for need, floor in zip(needs, least)]


def _break_readings(block, width: float) -> None:
    """Goes to the next line between two readings, never inside one; the dot between them is then left out."""
    text = block.text()
    if not text or _width(block) <= width:
        return
    cursor = QTextCursor(block)
    cursor.setPosition(block.position() + 1)
    metrics = QFontMetricsF(cursor.charFormat().font())
    dot, used, at, cuts = metrics.horizontalAdvance(SEPARATOR), 0.0, 0, []
    for item in text.split(SEPARATOR):
        size = metrics.horizontalAdvance(item) * 1.04   # the word's own reading is bolder
        if at and used + dot + size > width:
            cuts.append(at - len(SEPARATOR))
            used = size
        else:
            used += size + (dot if at else 0.0)
        at += len(item) + len(SEPARATOR)
    for cut in reversed(cuts):
        cursor.setPosition(block.position() + cut)
        cursor.setPosition(block.position() + cut + len(SEPARATOR), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText("\u2028")


def _lines_width(block) -> float:
    """Of the longest of its lines, as they are."""
    layout = block.layout()
    return max((layout.lineAt(i).naturalTextWidth() for i in range(layout.lineCount())), default=0.0) \
        if block.text() else 0.0


def align_word(doc: QTextDocument, table: QTextTable, room: float, scale: float) -> None:
    """The opened word (kanji.opened_rows): characters, meanings, readings; the buttons in the last column.
    `room`: width for the word, left of the buttons."""
    count = table.columns() - 1
    words = []      # room taken by the characters on each side of the middle of the kanji
    for c in range(count):
        block = _block(table, 0, c)
        before, after = _kana_around(block)
        half = (_width(block) - before - after) / 2
        words.append((half + before, half + after))
    below = [max(_width(_block(table, row, c)) for row in (1, 2)) for c in range(count)]
    if _place(table, words, below, room, scale):   # some went to the next line: their column is then narrower
        doc.size()
        below = [max(_lines_width(_block(table, row, c)) for row in (1, 2)) for c in range(count)]
        _place(table, words, below, room, scale)


def _place(table: QTextTable, words: list[tuple[float, float]], below: list[float], room: float, scale: float) -> bool:
    """Sets the columns for these widths; True if a meaning or readings do not fit on one line."""
    count, gaps, wrapped = len(words), len(words) - 1, False
    needs = [max(left, text / 2) + max(right, text / 2) + 1 for (left, right), text in zip(words, below)]
    if not gaps:             # a single kanji: everything starts with the text of the card
        needs = [max(sum(words[0]), below[0]) + 1]
    gap = min(max((room - sum(needs)) / gaps, SMALLEST_GAP * scale), GAP * scale) if gaps else 0.0
    widths = share(needs, room - gap * gaps, [left + right + 1 for left, right in words])
    lengths = []
    for c, ((left, right), text, width) in enumerate(zip(words, below, widths)):
        space = gap if c < gaps else 0.0
        if width < needs[c] - 0.01:
            wrapped = True
            text = min(text, width - 1 if not gaps else max(width - 1 - max(left, right), 0.0) * 2
                       if width - 1 < 2 * max(left, right) else width - 1)
            _break_readings(_block(table, 2, c), text)
        if not gaps:
            paddings = [(0.0, 0.0)] * 3
        else:   # each line is centered between its paddings: around the middle of the kanji, not of the column
            before, after = max(left, text / 2), max(right, text / 2)
            under = (before - text / 2, after - text / 2)
            paddings = [(before - left, after - right), under, under]
        for row, (near, far) in enumerate(paddings):
            _set_padding(table, row, c, near, far + space)
        lengths.append(QTextLength(QTextLength.Type.FixedLength, width + space))
    fmt = table.format()
    fmt.setColumnWidthConstraints([*lengths, QTextLength()])
    table.setFormat(fmt)
    return wrapped


def align_tiles(table: QTextTable, width: float, scale: float) -> None:
    """The kanji under a long word (kanji.section_html): columns of the same width over the width of the text."""
    each, pad = width / table.columns(), 6 * scale
    for row in range(table.rows()):
        for c in range(table.columns()):
            cell = table.cellAt(row, c)
            if cell.columnSpan() > 1 or not cell.firstCursorPosition().block().text().strip("\xa0"):
                continue
            _set_padding(table, row, c, pad, pad)
            fmt = _block(table, row, c).blockFormat()
            fmt.setRightMargin(0)
            QTextCursor(_block(table, row, c)).setBlockFormat(fmt)
            if SEPARATOR in _block(table, row, c).text():
                _break_readings(_block(table, row, c), each - 2 * pad - 1)
    fmt = table.format()
    fmt.setWidth(QTextLength(QTextLength.Type.FixedLength, width))
    fmt.setColumnWidthConstraints([QTextLength(QTextLength.Type.FixedLength, each)] * table.columns())
    table.setFormat(fmt)


def align(doc: QTextDocument, width: float, scale: float) -> None:
    """After the layout of a card whose kanji are explained. `width`: of its text."""
    tables = [f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)]
    if not tables:
        return
    if tables[0].rows() > 1:
        buttons = [f for f in tables[0].childFrames() if isinstance(f, QTextTable)]
        beside = max((_width(_block(b, 0, 0)) for b in buttons), default=0.0) + 14 * scale if buttons else 0.0
        align_word(doc, tables[0], doc.textWidth() - beside, scale)
    elif len(tables) > 1:
        align_tiles(tables[1], width, scale)
