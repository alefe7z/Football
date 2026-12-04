#!/usr/bin/env python3
"""Kit mask for a player texture: where the team's colours go.

  make_kit_mask.py <texture.jpg|png> <mask.png> [size]

Red channel: the kit's main colour (the shirt; yellow on the Tripo player);
green channel: the second colour (shorts, collar, cuffs, sock stripes; blue).
The Godot player shader replaces those colours with each team's and keeps the
light and shade painted in the texture (folds, seams). Needs Pillow and numpy.
"""

import sys

import numpy as np
from PIL import Image, ImageFilter


def mask(texture, size=1024):
    img = Image.open(texture).convert("RGB").resize((size, size), Image.LANCZOS)
    rgb = np.asarray(img).astype(np.float32) / 255
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.zeros_like(mx)
    d = np.maximum(mx - mn, 1e-6)
    hue = np.where(mx == r, ((g - b) / d) % 6, hue)
    hue = np.where(mx == g, (b - r) / d + 2, hue)
    hue = np.where(mx == b, (r - g) / d + 4, hue)
    hue = hue / 6.0
    primary = (hue >= 0.10) & (hue <= 0.20) & (sat > 0.45) & (mx > 0.25)
    secondary = (hue >= 0.50) & (hue <= 0.75) & (sat > 0.30) & (mx > 0.12)
    out = np.zeros(rgb.shape, dtype=np.uint8)
    out[..., 0] = primary * 255
    out[..., 1] = secondary * 255
    m = Image.fromarray(out)
    # drop specks (yellowish skin, dark seams), then soften the borders a little
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return m.filter(ImageFilter.GaussianBlur(1.2))


if __name__ == "__main__":
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
    mask(sys.argv[1], size).save(sys.argv[2])
    print("wrote", sys.argv[2])
