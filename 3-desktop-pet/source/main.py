#!/usr/bin/env python3
"""Entry point for Byte, the desktop hamster.

    python main.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pet.app import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run(sys.argv))
