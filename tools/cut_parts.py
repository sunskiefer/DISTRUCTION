#!/usr/bin/env python3
"""Cut the panel parts out of the user's KICK (PERFORMER | BOHM | GROOVE) panel picture into art/parts/.

    python3 tools/cut_parts.py <kick picture.png>

Run once; the parts are kept in the repo (art/parts/*.png), so a build does not need the picture.
The parts: the TYPE encoder (its dashed ring in DISTRUCTION's red), a jack, the module screw, the rail screw,
the LED and the L'Cronx logo, all with transparent edges.
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art  # noqa: E402


def cut_circle(src, cx, cy, r, feather=1.5):
    pad = int(r + 3)
    box = (int(round(cx - pad)), int(round(cy - pad)), int(round(cx + pad)), int(round(cy + pad)))
    c = src.crop(box).convert("RGBA")
    w = c.width
    yy, xx = np.mgrid[0:w, 0:w]
    d = np.hypot(xx - (cx - box[0]), yy - (cy - box[1]))
    a = np.clip((r - d) / feather + 0.5, 0, 1) * 255
    c.putalpha(Image.fromarray(a.astype(np.uint8)))
    return c


def accent_ring(im, r_min):
    a = np.asarray(im).astype(float)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot(xx - (w - 1) / 2, yy - (h - 1) / 2)
    lum = a[..., :3].mean(-1)
    m = (d > r_min) & (lum > 120)
    k = (lum[m] / 255.0)[:, None]
    a[m, :3] = np.array(art.ACCENT, float)[None, :] * np.clip(k * 1.05, 0, 1)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def cut_logo(srcL):
    x0, y0, x1, y1 = 440, 768, 880, 870
    L = srcL[y0:y1, x0:x1].copy()
    yy, xx = np.mgrid[y0:y1, x0:x1]
    keep = np.ones_like(L, bool)
    for jx in (410, 493, 577, 660, 743, 828, 908):        # the jacks of the KICK's second row
        keep &= np.hypot(xx - jx, yy - 758) > 31
    keep &= ~((xx >= 796) & (yy <= 793))                    # the black OUT box
    keep &= ~(np.hypot(xx - 410, yy - 852) < 20)            # bottom screws
    keep &= ~(np.hypot(xx - 908, yy - 852) < 20)
    a = np.clip((200 - L) / 150.0, 0, 1) * keep
    rgba = np.zeros(L.shape + (4,), np.uint8)
    rgba[..., :3] = 12
    rgba[..., 3] = (a * 255).astype(np.uint8)
    img = Image.fromarray(rgba, "RGBA")
    return img.crop(img.getbbox())


def main():
    src = Image.open(sys.argv[1]).convert("RGB")
    srcL = np.asarray(src.convert("L")).astype(float)
    out = art.PARTS
    os.makedirs(out, exist_ok=True)
    enc = accent_ring(cut_circle(src, 861.2, 350.8, 76), 63)
    enc.save(os.path.join(out, "encoder.png"))
    cut_circle(src, 861.2, 350.8, 60).save(os.path.join(out, "encoder_knob.png"))   # the turning part inside the ring
    cut_circle(src, 150.3, 666.1, 30.5).save(os.path.join(out, "jack.png"))
    cut_circle(src, 152, 61, 17).save(os.path.join(out, "screw.png"))
    cut_circle(src, 152, 61, 15).save(os.path.join(out, "screw_head.png"))
    cut_circle(src, 22.5, 63.4, 13).save(os.path.join(out, "rail_screw.png"))
    cut_circle(src, 182, 492, 11).save(os.path.join(out, "led.png"))
    cut_logo(srcL).save(os.path.join(out, "logo.png"))
    print("parts ->", out, sorted(os.listdir(out)))


if __name__ == "__main__":
    main()
