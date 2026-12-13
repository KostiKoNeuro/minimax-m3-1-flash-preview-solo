"""The little speech bubble. Always click-through, never takes focus."""

from PySide6.QtCore import (QEasingCurve, QPropertyAnimation, QRect, Qt, QTimer,
                            Signal)
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QWidget

from . import bubble, winapi

MARGIN = 6
TAIL_SPACE = 13


class BubbleWindow(QWidget):
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_AlwaysStackOnTop, True)
        self.setFocusPolicy(Qt.NoFocus)

        self.hwnd = int(self.winId())
        winapi.set_ex_style(self.hwnd,
                            winapi.get_ex_style(self.hwnd)
                            | winapi.WS_EX_TRANSPARENT
                            | winapi.WS_EX_NOACTIVATE
                            | winapi.WS_EX_TOOLWINDOW)

        self.font = QFont("Segoe UI", 9)
        self.font.setStyleHint(QFont.SansSerif)
        self.text = ""

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide_bubble)

        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self.hide()

    def show_line(self, text, seconds, anchor_rect):
        if not text:
            self.hide_bubble()
            return
        self.text = text
        w, h, _lines = bubble.measure(text, self.font, max_width=200)

        screen = QGuiApplication.primaryScreen().availableGeometry()
        # sit above the hamster, nudged so the tail points at its head
        x = anchor_rect.center().x() - w // 2 - int(w * (bubble.TAIL_ANCHOR[0] - 0.5))
        y = anchor_rect.top() - h - TAIL_SPACE - MARGIN
        x = max(screen.left() + 4, min(screen.right() - w - 4, x))
        if y < screen.top() + 4:            # no room above: hang below instead
            y = anchor_rect.bottom() + MARGIN

        self.setGeometry(QRect(x, y, w, h + TAIL_SPACE))
        self.show()
        winapi.force_topmost(self.hwnd)
        self.update()
        self._anim.stop()
        self.setWindowOpacity(0.0)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._hide_timer.start(int(seconds * 1000))

    def hide_bubble(self):
        self._anim.stop()
        self.hide()

    def paintEvent(self, _event):
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        bubble.paint(p, self.text, self.rect(), self.font)