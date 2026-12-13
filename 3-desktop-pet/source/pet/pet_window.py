"""The hamster: a borderless, click-through, always-on-top window that walks
the taskbar, falls when thrown, sleeps when you leave, and comments on what
you copy."""

import math
import random
import time

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QCursor, QPainter, QGuiApplication, QTransform)
from PySide6.QtWidgets import QWidget

from . import personality, winapi
from .sprites import SpriteLibrary

# --- appearance -------------------------------------------------------------
SPRITE_SCALE = 0.72            # 256px sprite canvas -> ~184px window
SPRITE_PX = int(256 * SPRITE_SCALE)
FOOT_BASELINE = 236 / 256.0    # where the feet sit inside the sprite canvas

# --- behaviour --------------------------------------------------------------
TICK_MS = 33                   # ~30 fps while moving
IDLE_TICK_MS = 90              # standing still costs much less
HIT_TEST_MS = 25               # click-through responsiveness
WALK_SPEED_MIN, WALK_SPEED_MAX = 34.0, 78.0
GRAVITY = 2900.0               # px / second^2
FLOOR_BOUNCE = 0.34
SLEEP_AFTER_S = 60.0           # system-idle time before he dozes off
WAKE_AFTER_S = 2.5             # activity short of that still counts as "still away"
SLEEPWALK_AFTER_S = 22.0       # ...after which he sleep-walks to a new spot

BUSY_STATES = ("walk", "fall", "drag", "eat", "happy", "read")


class PetWindow(QWidget):
    def __init__(self, sprites=None, scale=SPRITE_SCALE):
        super().__init__(None)
        self.lib = sprites or SpriteLibrary(scale=scale)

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
        self.setFixedSize(QSize(SPRITE_PX, SPRITE_PX))
        self.setCursor(Qt.OpenHandCursor)

        self.hwnd = int(self.winId())

        # --- state machine
        self.state = "idle"
        self.anim = "idle"
        self.frame = 0
        self.frame_accum = 0.0
        self.state_until = 0.0
        self.bubble_until = 0.0

        # --- movement
        self.pos_x = 0.0                 # top-left of the window in Qt logical px
        self.pos_y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1              # 1 = right, -1 = left
        self.walk_speed = 50.0
        self.next_decision = 0.0
        self.ground_y = 0.0
        self.squash = 0.0
        self.breathe = 0.0
        self.sleep_walking = False

        self.dragging = False
        self.drag_offset = QPoint()
        self.drag_history = []

        self.sleep_started = 0.0
        self.last_idle_check = 0.0

        self._click_through = None
        self.on_feed = Signal()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

        self.hit_timer = QTimer(self)
        self.hit_timer.timeout.connect(self._update_click_through)
        self.hit_timer.start(HIT_TEST_MS)

        self.topmost_timer = QTimer(self)
        self.topmost_timer.timeout.connect(self._reassert_topmost)
        self.topmost_timer.start(1500)

        self._place_on_ground(initial=True)

    # ------------------------------------------------------------- geometry
    def _screen_rect(self):
        return QGuiApplication.primaryScreen().availableGeometry()

    def _taskbar_top(self):
        """Y of the surface he stands on: the top edge of the taskbar."""
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() or 1.0
        if winapi.taskbar_rect() is not None and winapi.taskbar_is_bottom():
            return winapi.taskbar_rect().top / dpr      # shell rect is physical px
        # Taskbar docked to a side (or the shell would not tell us): stand on
        # the bottom of the work area instead.
        return screen.availableGeometry().bottom() + 1

    def _place_on_ground(self, initial=False):
        self.ground_y = self._taskbar_top()
        if initial:
            area = self._screen_rect()
            self.pos_x = area.left() + area.width() * 0.35
        self.pos_y = self.ground_y - SPRITE_PX * FOOT_BASELINE

    def _move_to(self, x=None, y=None):
        if x is not None:
            self.pos_x = float(x)
        if y is not None:
            self.pos_y = float(y)
        self.move(int(round(self.pos_x)), int(round(self.pos_y)))

    def _sync_to_ground(self, bob=0.0):
        self._move_to(y=self.ground_y - SPRITE_PX * FOOT_BASELINE - bob)

    # ------------------------------------------------------------- commands
    def start(self):
        self._place_on_ground(initial=True)
        self._move_to()
        self.show()
        style = winapi.get_ex_style(self.hwnd)
        winapi.set_ex_style(self.hwnd, style | winapi.WS_EX_NOACTIVATE
                            | winapi.WS_EX_TOOLWINDOW)
        self.timer.start(TICK_MS)
        self._tick()

    def feed(self):
        """Tray 'Feed': munch a seed, then celebrate."""
        if self.dragging:
            return
        self._enter("eat", 1.9)
        QTimer.singleShot(1900, lambda: self._celebrate(personality.pick([
            "nom nom nom. thank you, human.",
            "a seed! the highest honour you can bestow.",
            "chef's kiss. 10/10, would crunch again.",
            "I have never been this happy and I am very small.",
        ])))

    def toggle_sleep(self, force=None):
        asleep = self.state == "sleep"
        if force is True or (force is None and not asleep):
            if not self.dragging and self.state != "fall":
                self._enter("sleep", seconds=None)
                self.sleep_started = time.monotonic()
        else:
            self._wake()

    def read_clipboard(self, line):
        """Someone copied something: pick up the note and read it."""
        if self.dragging or self.state == "fall":
            return
        if self.state == "sleep":
            self._wake(quiet=True)
        self._enter("read", 4.2)
        self.on_bubble.emit(line, 3.4)

    # ------------------------------------------------------------- bubble
    on_bubble = Signal(str, float)

    def _celebrate(self, line):
        self._enter("happy", 1.3)
        self.on_bubble.emit(line, 2.8)

    def _wake(self, quiet=False):
        if self.state != "sleep":
            return
        if quiet:
            self._enter("idle")
        else:
            self._celebrate(personality.pick(personality.WAKING))

    # ------------------------------------------------------------- states
    def _enter(self, state, seconds=None):
        self.state = state
        self.anim = state
        self.frame = 0
        self.frame_accum = 0.0
        self.state_until = (time.monotonic() + seconds) if seconds else 0.0

    # ------------------------------------------------------------- main loop
    def _tick(self):
        now = time.monotonic()
        dt = TICK_MS / 1000.0

        if now - self.last_idle_check > 0.4:
            self.last_idle_check = now
            self._watch_idle(now)

        if self.state_until and now >= self.state_until \
                and self.state not in ("drag", "fall", "sleep", "walk", "idle"):
            self._enter("idle")

        getattr(self, "_do_" + self.state)(dt, now)

        self.anim = "walk" if self.sleep_walking else self.state
        frames = self.lib.frames(self.anim)
        step = TICK_MS if self.state in BUSY_STATES else IDLE_TICK_MS
        self.frame_accum += step
        ms = self.lib.frame_ms(self.anim)
        while self.frame_accum >= ms:
            self.frame_accum -= ms
            self.frame = (self.frame + 1) % len(frames)

        self.squash *= 0.82
        self.breathe += dt
        self.update()

        self.timer.setInterval(TICK_MS if self.state in BUSY_STATES else IDLE_TICK_MS)

    def _watch_idle(self, now):
        away = winapi.idle_ms() / 1000.0
        if away >= SLEEP_AFTER_S and self.state != "sleep" and not self.dragging \
                and self.state != "fall":
            self._enter("sleep", seconds=None)
            self.sleep_started = now
            self.sleep_walking = False
            self.on_bubble.emit(personality.pick(personality.SLEEPING_NOTES), 2.6)
        elif away < WAKE_AFTER_S and self.state == "sleep":
            self._wake()

    # ------------------------------------------------------------- behaviours
    def _do_idle(self, dt, now):
        self.sleep_walking = False
        self._sync_to_ground()
        if self.squash > 0.02 or now < self.next_decision:
            return
        self.next_decision = now + random.uniform(1.4, 4.5)
        roll = random.random()
        if roll < 0.55:
            self._start_walk()
        elif roll < 0.74:
            self.on_bubble.emit(personality.pick(MUSINGS), 3.0)

    def _start_walk(self):
        self._enter("walk")
        self.walk_speed = random.uniform(WALK_SPEED_MIN, WALK_SPEED_MAX)
        if random.random() < 0.4:
            self.facing *= -1
        self.next_decision = time.monotonic() + random.uniform(0.6, 2.6)

    def _do_walk(self, dt, now):
        area = self._screen_rect()
        left = area.left()
        right = area.left() + area.width() - SPRITE_PX
        self.pos_x += self.facing * self.walk_speed * dt

        if self.pos_x <= left:
            self.pos_x, self.facing = left, 1
        elif self.pos_x >= right:
            self.pos_x, self.facing = right, -1

        if now >= self.next_decision:
            if random.random() < 0.45:
                self.facing *= -1          # changed its mind
            self.next_decision = now + random.uniform(0.8, 3.0)
            if random.random() < 0.3:
                self._enter("idle")
                self.next_decision = now + random.uniform(0.8, 2.0)
                return
        self._sync_to_ground(abs(math.sin(now * 9.0)) * 2.2)

    def _do_sleep(self, dt, now):
        if not self.sleep_started:
            self.sleep_started = now
        if now - self.sleep_started > SLEEPWALK_AFTER_S:
            # sleep-walk to a new patch of taskbar
            self.sleep_walking = True
            area = self._screen_rect()
            self.pos_x = max(area.left(),
                         min(area.left() + area.width() - SPRITE_PX,
                             self.pos_x + random.choice([-1, 1]) * 18.0 * dt))
        else:
            self.sleep_walking = False
        self._sync_to_ground()

    def _do_drag(self, dt, now):
        c = QCursor.pos()
        self._move_to(c.x() - self.drag_offset.x(), c.y() - self.drag_offset.y())

    def _do_fall(self, dt, now):
        self.vy += GRAVITY * dt
        self.pos_x += self.vx * dt
        self.pos_y += self.vy * dt
        self.pos_x = max(self._screen_rect().left() - SPRITE_PX // 2, self.pos_x)

        floor = self.ground_y - SPRITE_PX * FOOT_BASELINE
        if self.pos_y >= floor:
            impact = abs(self.vy)
            self.pos_y = floor
            if impact > 320 and abs(self.vx) < 70:
                self.vy = -self.vy * FLOOR_BOUNCE
                self.vx *= 0.6
                self.squash = min(0.35, impact / 2600.0)
            else:
                self.vy = 0.0
                self.squash = min(0.45, impact / 2200.0)
                self._enter("idle")
                if impact > 500:
                    self.on_bubble.emit(
                        personality.pick(personality.LANDING), 2.2)
        self._move_to()

    def _do_happy(self, dt, now):
        self._sync_to_ground(abs(math.sin(now * 12.0)) * 4.0)

    def _do_read(self, dt, now):
        self._sync_to_ground()

    def _do_eat(self, dt, now):
        self._sync_to_ground(abs(math.sin(now * 14.0)) * 1.6)

    # ------------------------------------------------------------- input
    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        # Belt and braces: the click-through flag is refreshed on a timer, so a
        # very fast click can arrive before it has caught up with the cursor.
        # Never grab the pet from a pixel that is not part of the hamster.
        frames = self.lib.frames(self.anim)
        name = frames[self.frame % len(frames)]
        if not self.lib.opaque_at(name, event.position().x(), event.position().y()):
            event.ignore()
            return

        self.dragging = True
        self.state_until = 0.0
        self._enter("drag")
        c = QCursor.pos()
        self.drag_offset = QPoint(int(c.x() - self.pos_x), int(c.y() - self.pos_y))
        self.drag_history = [(time.monotonic(), c.x(), c.y())]
        self.timer.setInterval(TICK_MS)
        event.accept()

    def mouseMoveEvent(self, event):
        if not self.dragging:
            return
        c = QCursor.pos()
        self.drag_history.append((time.monotonic(), c.x(), c.y()))
        del self.drag_history[:-6]
        self._do_drag(0, time.monotonic())
        self.update()

    def mouseReleaseEvent(self, event):
        if not self.dragging:
            return
        self.dragging = False
        vx = vy = 0.0
        h = self.drag_history
        if len(h) >= 2:
            t0, x0, y0 = h[0]
            t1, x1, y1 = h[-1]
            if t1 > t0:
                vx = (x1 - x0) / (t1 - t0) * 0.85
                vy = (y1 - y0) / (t1 - t0) * 0.85
        self.vx = max(-1600, min(1600, vx))
        self.vy = max(-1600, min(1600, vy))
        self._enter("fall")
        self.on_bubble.emit(personality.pick([
            "wheee!", "AAAAaa!", "this is fine!", "physics!!",
        ]), 1.4)
        self.timer.setInterval(TICK_MS)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        self.feed()

    # ------------------------------------------------------------- click-through
    def _update_click_through(self):
        """Let clicks fall through the empty part of the window.

        Toggled from the cursor position instead of per-pixel hit testing in
        WM_NCHITTEST, which does not pass input across processes. While the
        hamster is grabbed we always stay clickable.
        """
        if self.dragging or not self.isVisible():
            return
        cx, cy = winapi.get_cursor_pos()
        dpr = self.devicePixelRatioF() or 1.0
        lx = int((cx / dpr) - self.pos_x)
        ly = int((cy / dpr) - self.pos_y)
        frames = self.lib.frames(self.anim)
        name = frames[self.frame % len(frames)]
        on_pet = self.lib.opaque_at(name, lx, ly)
        want = not on_pet
        if want != self._click_through:
            self._click_through = want
            winapi.set_click_through(self.hwnd, want)

    # ------------------------------------------------------------- painting
    def current_frame(self):
        frames = self.lib.frames(self.anim)
        return self.lib.pixmap(frames[self.frame % len(frames)])

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        pm = self.current_frame()
        if self.facing < 0 and self.anim not in ("sleep", "read", "eat"):
            pm = pm.transformed(QTransform().scale(-1, 1))

        if self.squash > 0.01:
            # squash on landing: flatten vertically, bulge horizontally
            pm = pm.scaled(int(pm.width() * (1 + self.squash * 0.35)),
                           max(1, int(pm.height() * (1 - self.squash))),
                           Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap((self.width() - pm.width()) // 2,
                         self.height() - pm.height() - 2, pm)
            return

        if self.state == "idle":
            b = 1.0 + 0.012 * math.sin(self.breathe * 1.8)   # breathing
            if abs(b - 1.0) > 0.001:
                pm = pm.scaled(int(pm.width() * b), int(pm.height() * b),
                               Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((self.width() - pm.width()) // 2,
                     self.height() - pm.height(), pm)

    # ------------------------------------------------------------- plumbing
    def _reassert_topmost(self):
        if self.isVisible():
            winapi.force_topmost(self.hwnd)

    def focusInEvent(self, event):
        self.clearFocus()          # never steal the caret from a real window
        event.ignore()

    def close(self):
        self.timer.stop()
        self.hit_timer.stop()
        self.topmost_timer.stop()
        super().close()


MUSINGS = [
    "I wonder what a byte tastes like.",
    "2 + 2. ... is it 5? I should ask someone.",
    "my glasses are fogged. this is a good day.",
    "would a checksum of this taskbar even pass?",
    "I have thoughts. they are small and mostly about seeds.",
    "gravity is a suggestion and I am a strong believer.",
    "do hamsters dream in hexadecimal?",
]