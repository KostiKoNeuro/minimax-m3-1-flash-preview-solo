"""Grab the desktop to a PNG - used for checking the pet while it runs.

    python tools/shot.py build/shots/pet.png [x y w h]
"""

import ctypes
import os
import sys


def grab(path, region=None):
    from PIL import ImageGrab
    ctypes.windll.user32.SetProcessDPIAware()
    img = ImageGrab.grab(bbox=region, all_screens=True)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path)
    return img.size


if __name__ == "__main__":
    dest = sys.argv[1] if len(sys.argv) > 1 else "build/shot.png"
    region = tuple(int(v) for v in sys.argv[2:6]) if len(sys.argv) > 5 else None
    print(dest, grab(dest, region))