#!/usr/bin/python3
"""Generate an enlarged animation sample using the actual pet renderer.

Optional documentation dependency: python3-pil (not needed by the app).
"""
from io import BytesIO
from pathlib import Path
import math
import sys

import cairo
from PIL import Image

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src/hapana"))
from hapana import draw_pet, color, rect

frames = []
width, height = 500, 204
for idx in range(64):
    t = idx / 12
    phase = math.tau * idx / 64
    x = 140 - 134 * math.cos(phase)
    direction = 1 if idx < 32 else -1
    state = "happy" if idx in range(29, 36) or idx in range(0, 6) else "walk"
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)
    color(cr, "#f3eee9")
    cr.paint()
    rect(cr, 14, 13, width - 28, height - 26, 18, "#fffaf5")
    rect(cr, 25, 169, width - 50, 1, 0, "#e8dfdb")
    cr.translate(16 + x, 9)
    draw_pet(cr, t, state, direction)
    png = BytesIO()
    surface.write_to_png(png)
    png.seek(0)
    frames.append(Image.open(png).convert("RGB"))
output = root / "docs/hapana-animation.gif"
frames[0].save(output, save_all=True, append_images=frames[1:], duration=83,
               loop=0, optimize=True, disposal=2)
print(f"Rendered {len(frames)} animation frames to {output}")
