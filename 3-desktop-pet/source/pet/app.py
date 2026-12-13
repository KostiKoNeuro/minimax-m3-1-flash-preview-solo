"""Application wiring: tray menu, clipboard watcher, bubble plumbing."""

import os
import sys
import time

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtGui import (QAction, QBrush, QColor, QCursor, QGuiApplication,
                           QIcon, QPainter, QPen, QPixmap)
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import personality
from .bubble_window import BubbleWindow
from .pet_window import SPRITE_SCALE, PetWindow
from .sprites import SpriteLibrary

CLIPBOARD_DEBOUNCE_MS = 350
MAX_COPIED_CHARS = 200_000


def make_tray_icon(lib):
    """A tiny hand-drawn hamster face: reads well even at 16 px."""
    icon = QIcon()
    for size in (16, 24, 32, 48):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = size / 32.0
        fur, rim = QColor(226, 168, 96), QColor(70, 62, 58)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(226, 168, 96))
        p.drawEllipse(int(1 * s), int(5 * s), int(30 * s), int(24 * s))     # head
        p.setBrush(QColor(244, 229, 205))                                    # muzzle
        p.drawEllipse(int(8 * s), int(14 * s), int(16 * s), int(13 * s))
        p.setBrush(QColor(222, 152, 152))                                    # ears
        p.drawEllipse(int(1 * s), int(0 * s), int(9 * s), int(9 * s))
        p.drawEllipse(int(22 * s), int(0 * s), int(9 * s), int(9 * s))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rim, max(1.0, 1.8 * s)))                                # glasses
        p.drawEllipse(int(3 * s), int(9 * s), int(11 * s), int(11 * s))
        p.drawEllipse(int(18 * s), int(9 * s), int(11 * s), int(11 * s))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(50, 40, 35))
        p.drawEllipse(int(7 * s), int(12 * s), int(3.4 * s), int(4.2 * s))    # eyes
        p.drawEllipse(int(21 * s), int(12 * s), int(3.4 * s), int(4.2 * s))
        p.setBrush(QColor(226, 122, 132))                                     # nose
        p.drawEllipse(int(14 * s), int(19 * s), int(4 * s), int(3 * s))
        p.end()
        icon.addPixmap(pm)
    return icon


class Controller(QObject):
    def __init__(self, app, args):
        super().__init__()
        self.app = app
        self.args = args
        # The library must be scaled to match the window exactly, otherwise the
        # per-pixel click-through test looks at the wrong coordinates.
        self.lib = SpriteLibrary(scale=SPRITE_SCALE)
        self.bubble = BubbleWindow()

        self.pet = PetWindow(self.lib)
        self.pet.on_bubble.connect(self._on_bubble)

        self._last_clip = None
        self._last_clip_at = 0.0
        self._started_at = time.monotonic()
        self._clip_debounce = QTimer(self)
        self._clip_debounce.setSingleShot(True)
        self._clip_debounce.timeout.connect(self._on_clipboard)

        self.tray = None
        self._build_tray()

        clip = QGuiApplication.clipboard()
        # Windows fires an initial dataChanged as the clipboard subsystem comes
        # up. Remember what is already there so we do not "react" to a copy
        # that happened before the pet was watching.
        self._last_clip = clip.text()
        self._last_clip_at = time.monotonic()
        clip.dataChanged.connect(lambda: self._clip_debounce.start(CLIPBOARD_DEBOUNCE_MS))

    # ------------------------------------------------------------- tray
    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_tray_icon(self.lib), self)
        self.tray.setToolTip("Byte - your desktop hamster")

        menu = QMenu()
        self.act_feed = QAction("Feed", menu)
        self.act_feed.triggered.connect(self.pet.feed)
        self.act_sleep = QAction("Sleep", menu)
        self.act_sleep.triggered.connect(self._toggle_sleep)
        self.act_quit = QAction("Quit", menu)
        self.act_quit.triggered.connect(self.quit)

        menu.addAction(self.act_feed)
        menu.addAction(self.act_sleep)
        menu.addSeparator()
        menu.addAction(self.act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _toggle_sleep(self):
        self.pet.toggle_sleep()
        self._sync_sleep_label()

    def _sync_sleep_label(self):
        if self.tray:
            self.act_sleep.setText("Wake up" if self.pet.state == "sleep" else "Sleep")

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.pet.feed()
        self._sync_sleep_label()

    # ------------------------------------------------------------- events
    def _on_bubble(self, text, seconds):
        rect = self.pet.geometry()
        self.bubble.show_line(text, seconds, rect)
        self._sync_sleep_label()

    def _on_clipboard(self):
        clip = QGuiApplication.clipboard()
        mime = clip.mimeData()
        text = ""
        if mime is not None and mime.hasText():
            text = clip.text() or ""
        elif mime is not None and mime.hasImage():
            self._react("a picture! I can see it. I cannot read it. I am very round.",
                        3.0)
            return

        text = text[:MAX_COPIED_CHARS]
        now = time.monotonic()
        if text == self._last_clip and now - self._last_clip_at < 3.0:
            return
        if now - self._started_at < 1.5:
            # settling down after launch: just remember it, do not react
            self._last_clip, self._last_clip_at = text, now
            return
        self._last_clip = text
        self._last_clip_at = now
        self._react(text)

    def _react(self, text):
        line = personality.react_to_clipboard(text)
        self.pet.read_clipboard(line)

    # ------------------------------------------------------------- lifecycle
    def start(self):
        self.pet.start()
        # idle label needs to follow the pet falling asleep by itself
        self._sleep_poll = QTimer(self)
        self._sleep_poll.timeout.connect(self._sync_sleep_label)
        self._sleep_poll.start(2000)

        if self.args.force_sleep:
            QTimer.singleShot(600, lambda: self.pet.toggle_sleep(force=True))
        if self.args.sample_clipboard:
            QTimer.singleShot(1200, lambda: self._react(self.args.sample_clipboard))

        # Support/testing aid: pop the tray menu open without a mouse click.
        open_menu = os.environ.get("BYTE_OPEN_TRAY_MENU")
        if open_menu and self.tray:
            QTimer.singleShot(int(open_menu), self._pop_tray_menu)

    def _pop_tray_menu(self):
        if self.tray:
            self.tray.contextMenu().popup(QCursor.pos())

    def quit(self):
        self.pet.close()
        self.bubble.hide_bubble()
        if self.tray:
            self.tray.hide()
        self.app.quit()


class Args:
    def __init__(self, argv):
        self.force_sleep = "--force-sleep" in argv
        self.sample_clipboard = None
        if "--sample-clipboard" in argv:
            i = argv.index("--sample-clipboard")
            if i + 1 < len(argv):
                self.sample_clipboard = argv[i + 1]


def run(argv):
    argv = list(argv)
    app = QApplication(argv)
    app.setApplicationName("Byte")
    app.setQuitOnLastWindowClosed(False)      # closing the pet is not quitting
    controller = Controller(app, Args(argv))
    controller.start()
    return app.exec()