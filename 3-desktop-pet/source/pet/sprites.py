"""Loads the generated PNGs once and hands out QPixmaps / hit-test masks."""

import os

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITE_DIR = os.path.join(ROOT, "assets", "sprites")

# pose name -> list of frames. A single-frame list means "hold this".
ANIMATIONS = {
    "idle":  ["idle"],
    "walk":  ["walk1", "walk2", "walk3", "walk4"],
    "sleep": ["sleep"],
    "drag":  ["drag"],
    "fall":  ["fall"],
    "happy": ["happy"],
    "read":  ["read"],
    "eat":   ["eat"],
}

# How long one frame of an animation is shown, milliseconds.
FRAME_MS = {
    "idle":  520,
    "walk":  105,
    "sleep": 900,
    "drag":  400,
    "fall":  90,
    "happy": 130,
    "read":  700,
    "eat":   190,
}


class SpriteLibrary:
    def __init__(self, scale=1.0):
        self.scale = scale
        self._pixmaps = {}
        self._masks = {}          # (name, frame) -> set of opaque pixel coords
        self._images = {}

    def _load(self, name):
        if name in self._pixmaps:
            return self._pixmaps[name]
        path = os.path.join(SPRITE_DIR, name + ".png")
        img = QImage(path)
        if img.isNull():
            raise FileNotFoundError("missing sprite: " + path)
        self._images[name] = img
        pm = QPixmap.fromImage(img)
        if self.scale != 1.0:
            pm = pm.scaled(int(img.width() * self.scale),
                           int(img.height() * self.scale),
                           Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._pixmaps[name] = pm
        return pm

    def pixmap(self, name):
        return self._load(name)

    def frames(self, anim):
        return ANIMATIONS.get(anim, ["idle"])

    def frame_ms(self, anim):
        return FRAME_MS.get(anim, 400)

    def opaque_at(self, name, x, y):
        """True when local pixel (x, y) is part of the character.

        Used to decide whether the window should swallow the mouse click or
        let it fall through to the window underneath.
        """
        alpha = self._alpha(name)
        h, w = alpha.shape
        x, y = int(x), int(y)
        if not (0 <= x < w and 0 <= y < h):
            return False
        return int(alpha[y, x]) > 40

    def _alpha(self, name):
        """Alpha plane of the scaled pixmap, as a uint8 numpy array (cached)."""
        key = name + "|alpha"
        if key in self._masks:
            return self._masks[key]
        img = self._load(name).toImage().convertToFormat(QImage.Format_RGBA8888)
        w, h = img.width(), img.height()
        ptr = img.constBits()
        arr = np.frombuffer(ptr, np.uint8, count=w * h * 4).reshape(h, w, 4)
        arr = arr.copy()          # detaches from the (temporary) QImage memory
        alpha = arr[:, :, 3]
        self._masks[key] = alpha
        return alpha

    def opaque_bounds(self, name):
        """(x, y, w, h) of the visible character inside the sprite canvas."""
        key = name + "|bounds"
        if key in self._masks:
            return self._masks[key]
        alpha = self._alpha(name)
        ys, xs = np.where(alpha > 40)
        if len(xs) == 0:
            out = (0, 0, alpha.shape[1], alpha.shape[0])
        else:
            out = (int(xs.min()), int(ys.min()),
                   int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))
        self._masks[key] = out
        return out