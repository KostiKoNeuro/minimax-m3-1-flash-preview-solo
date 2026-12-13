"""Turn raw kie.ai downloads into clean, consistently-sized transparent sprites.

The image model returns art on an opaque white canvas even when asked for a
transparent background, so this script:

  1. keys out the background (flood fill from the border, white + unsaturated)
  2. rebuilds a soft 1px antialiased edge and removes the white halo by
     "un-premultiplying" the boundary pixels
  3. trims to the character's bounding box
  4. normalises every sprite onto the same 256x256 canvas, same scale, same
     baseline (feet line) so the animation does not jitter

Run:  python tools/prepare_sprites.py
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "build", "raw")
OUT = os.path.join(ROOT, "assets", "sprites")

CANVAS = 256          # final sprite canvas
BODY = 214            # longest side of the character inside the canvas
BASELINE = 236        # y of the "feet" line; a few px of room for fall/ragdoll
MAX_SHEEN = 0.98      # guard against upscaling tiny images forever


def to_rgba(path):
    im = Image.open(path).convert("RGBA")
    return np.asarray(im).astype(np.float32) / 255.0


def has_real_alpha(rgba):
    a = rgba[..., 3]
    return float((a < 0.5).mean()) > 0.02


def key_out_white(rgba):
    """Remove a white studio background, keeping soft clean edges."""
    rgb = rgba[..., :3]
    a0 = rgba[..., 3]
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    # "paper white": very bright and almost colourless
    white = (mn > 0.955) & ((mx - mn) < 0.06)

    labels, n = ndimage.label(white)
    if n == 0:
        return rgba
    border = set(labels[0, :].tolist()) | set(labels[-1, :].tolist())
    border |= set(labels[:, 0].tolist()) | set(labels[:, -1].tolist())
    border.discard(0)
    bg = np.isin(labels, list(border))
    if bg.mean() < 0.05:
        return rgba  # no usable background, leave the image alone

    # Antialias: inside a thin band next to the background, opacity follows how
    # white the pixel is; 0.955 -> 0, ~0.80 -> opaque.
    soft = np.clip((0.955 - mn) / 0.155, 0.0, 1.0)
    band = ndimage.binary_dilation(bg, iterations=2) & ~bg

    alpha = np.ones(rgb.shape[:2], np.float32)
    alpha[bg] = 0.0
    alpha = np.where(band, np.minimum(alpha, soft), alpha)
    alpha = np.minimum(alpha, a0)

    # Undo the white halo: c = (c - (1-a)*white) / a
    rgb = np.where(alpha[..., None] > 0.02,
                   np.clip((rgb - (1.0 - alpha[..., None])) / np.maximum(alpha[..., None], 0.02), 0, 1),
                   rgb)
    rgb[bg] = 0.0

    out = np.dstack([rgb, alpha[..., None]])
    return out


def trim(rgba):
    mask = rgba[..., 3] > 0.35
    if not mask.any():
        return rgba
    ys, xs = np.where(mask)
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    return rgba[y0:y1, x0:x1]


def to_canvas(rgba):
    h, w = rgba.shape[:2]
    side = max(w, h)
    scale = min(BODY / side, MAX_SHEEN if side < 96 else 9.9)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    im = im.resize((nw, nh), Image.LANCZOS)

    out = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    x = (CANVAS - nw) // 2
    y = BASELINE - nh
    if y < 0:
        # too tall for the baseline: keep it whole, hang from the top
        y = 0
    out.alpha_composite(im, (x, y))
    return out


def contact_sheet(paths, dest, cols=6):
    rows = math.ceil(len(paths) / cols)
    cell = 128
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (40, 40, 48, 255))
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGBA").resize((cell, cell), Image.LANCZOS)
        # checkerboard so transparency is visible
        bg = Image.new("RGBA", (cell, cell), (255, 255, 255, 255))
        d = ImageDraw.Draw(bg)
        for yy in range(0, cell, 16):
            for xx in range(0, cell, 16):
                if (xx // 16 + yy // 16) % 2:
                    d.rectangle([xx, yy, xx + 15, yy + 15], fill=(205, 205, 212, 255))
        bg.alpha_composite(im)
        sheet.alpha_composite(bg, ((i % cols) * cell, (i // cols) * cell))
    sheet.save(dest)


from PIL import ImageDraw  # noqa: E402  (used by contact_sheet)

POSES = ["idle", "walk1", "walk2", "walk3", "walk4", "sleep", "drag", "fall",
         "happy", "read", "eat"]


def main():
    os.makedirs(OUT, exist_ok=True)
    made, missing = [], []
    for name in POSES:
        src = os.path.join(RAW, name + ".png")
        if not os.path.exists(src):
            missing.append(name)
            continue
        rgba = to_rgba(src)
        if not has_real_alpha(rgba):
            rgba = key_out_white(rgba)
        rgba = trim(rgba)
        out = to_canvas(rgba)
        dest = os.path.join(OUT, name + ".png")
        out.save(dest, "PNG", optimize=True)
        made.append(dest)
        print(f"  {name:6s} ok")
    if missing:
        print("  MISSING:", ", ".join(missing))
    if made:
        contact_sheet(made, os.path.join(ROOT, "build", "contact_sheet.png"))
        print("contact sheet ->", os.path.join(ROOT, "build", "contact_sheet.png"))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
