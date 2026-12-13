"""A small cartoon speech bubble drawn with QPainter - no image assets needed."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QPainter,
                           QPainterPath, QPen, QPolygonF)

BUBBLE_BG = QColor(255, 253, 246, 245)
BUBBLE_EDGE = QColor(94, 68, 43, 235)
TEXT_COLOR = QColor(58, 42, 28)
TAIL_ANCHOR = (0.30, 1.0)      # where the tail meets the bubble, in 0..1 box coords


def wrap(text, font, max_width):
    """Greedy word wrap. QFontMetrics.wrapText is not exposed by PySide6, so
    this does it by hand."""
    fm = QFontMetrics(font)
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for word in words:
            trial = word if not cur else cur + " " + word
            if fm.horizontalAdvance(trial) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def measure(text, font, max_width=210):
    lines = wrap(text, font, max_width)
    fm = QFontMetrics(font)
    w = max((fm.horizontalAdvance(l) for l in lines), default=10) + 22
    h = fm.height() * len(lines) + 14
    return max(w, 40), h, lines


def paint(painter, text, box, font, opacity=1.0):
    """Draw the bubble filling `box`, with the tail pointing down at
    TAIL_ANCHOR inside it."""
    w, h = box.width(), box.height()
    pad = 2.0
    body = QRectF(pad, pad, w - 2 * pad, h - 2 * pad)

    path = QPainterPath()
    r = 9.0
    path.addRoundedRect(body, r, r)

    # tail
    ax = body.left() + body.width() * TAIL_ANCHOR[0]
    aw = 9.0
    tip = QPointF(ax + 3, body.bottom() + 11)
    tail = QPolygonF([
        QPointF(ax - aw, body.bottom() - 1),
        tip,
        QPointF(ax + aw, body.bottom() - 1),
    ])
    tail_path = QPainterPath()
    tail_path.addPolygon(tail)
    tail_path = tail_path.simplified()
    path = path.united(tail_path)

    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setOpacity(opacity)

    painter.setPen(QPen(QColor(94, 68, 43, 255), 2))
    painter.setBrush(QBrush(BUBBLE_BG))
    painter.drawPath(path)

    painter.setPen(QColor(TEXT_COLOR))
    painter.setFont(font)
    lines = wrap(text, font, int(body.width() - 20))
    fm = QFontMetrics(font)
    line_h = fm.height()
    total = line_h * len(lines)
    y = body.top() + (body.height() - total) / 2.0 + fm.ascent()
    for line in lines:
        w = fm.horizontalAdvance(line)
        painter.drawText(int(body.left() + (body.width() - w) / 2.0), int(y), line)
        y += line_h
    painter.restore()
