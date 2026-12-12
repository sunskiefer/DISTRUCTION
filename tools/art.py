#!/usr/bin/env python3
"""DISTRUCTION's panel art, in the KICK (PERFORMER | BOHM | GROOVE) look approved from the renders (2026-12-10):
black module between two rails, the light-grey jack strip under a red line, white labels on black and black on grey,
outputs in black boxes, the L'Cronx logo on the first page only, screws top and bottom, PlateauXXL's Rogan knobs with
white caps, the KICK's encoder with a red ring, red line accents.

Everything is drawn from tools/spec.py (positions) and art/parts/ (the parts cut from the KICK picture by
tools/cut_parts.py), so a control moved in spec.py or with the Panel Editor moves here too.

Text sizes follow the standing XXL rule (the Meta4MPCXXL 0.1.2 sizes are the minimum): names 36 px SemiBold,
tiles and values 30 px Bold or more; nothing on the panel is smaller than 26 px.
"""
import io
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec  # noqa: E402

ROOT = spec.ROOT
PARTS = os.path.join(ROOT, "art", "parts")
FONTS = os.path.join(ROOT, "art", "fonts")
KSVG = os.path.join(ROOT, "art", "knobsvg")
W, H = spec.W, spec.H
SCALE = 1280 / 1393.0             # the KICK picture is 1393 wide; the Force page is 1280
ENC_F = 62 / 76.0                 # the encoder: its red ring 62 px round on the page
SS = 4                            # supersampling for drawn shapes

BLACK = (28, 28, 28)
RAIL = (22, 22, 22)
GREY = (217, 217, 217)
INK = (238, 238, 238)
INK_DARK = (24, 24, 24)
DIM_TEXT = (170, 170, 170)
ACCENT = tuple(int(v) for v in os.environ.get("ACCENT", "245,55,57").split(","))   # Ohmicide red: KICK LED red until the
ACCENT_DARK = tuple(int(c * 0.42 + 28 * 0.58) for c in ACCENT)                     # user gives the module's own
ACCENT_SOFT = tuple(int(c * 0.72 + 120 * 0.28) for c in ACCENT)
TILE_OFF = (44, 44, 44)
TILE_EDGE = (92, 92, 92)
BOX = (12, 12, 12)
ROGAN = 0.83 * math.pi            # the Rogan knobs' range in VCV: -0.83 pi .. +0.83 pi
FRAMES = 128


def font(weight, px):
    return ImageFont.truetype(os.path.join(FONTS, "TitilliumWeb-%s.ttf" % weight), int(px))


F_LABEL = font("SemiBold", 36)        # the Meta4 knob name size (35.7 px) or more
F_TILE = font("Bold", 30)             # tiles and readouts (26 px Bold or more)
F_BIG = font("Bold", 44)
F_HINT = font("SemiBold", 30)
F_TITLE = font("Bold", 44)


def part(name):
    return Image.open(os.path.join(PARTS, name)).convert("RGBA")


def scaled(im, f):
    return im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)


# ------------------------------------------------------------------------------------------------ knobs
def rogan(kind, px, angle_deg=0.0):
    """PlateauXXL's Valley Rogan1PS knob (background, knob, cap), the cap recoloured white; px wide, turned by angle"""
    layers = {"med": ("Rogan1PSMed-bg", "Rogan1PSWhiteMed", "Rogan1PSWhiteMed-fg"),
              "small": ("Rogan1PSSmall-bg", "Rogan1PSWhiteSmall", "Rogan1PSWhiteSmall-fg")}[kind]
    big = px * SS
    imgs = []
    for n in layers:
        png = subprocess.run(["rsvg-convert", "-w", str(big), "-h", str(big), os.path.join(KSVG, n + ".svg")],
                             capture_output=True, check=True).stdout
        imgs.append(Image.open(io.BytesIO(png)).convert("RGBA"))
    return imgs


def knob_kind(r):
    return "small" if r < 36 else "med"


def knob_strip(r):
    """the filmstrip for knobs of radius r: 128 frames of 2r+10 px, transparent around the knob, minimum first"""
    frame = 2 * r + 10
    px = 2 * r + 8
    bg, knob, fg = rogan(knob_kind(r), px)
    out = Image.new("RGBA", (frame, frame * FRAMES), (0, 0, 0, 0))
    for i in range(FRAMES):
        a = -ROGAN + 2.0 * ROGAN * i / (FRAMES - 1)
        cell = Image.new("RGBA", bg.size, (0, 0, 0, 0))
        cell.alpha_composite(bg)
        cell.alpha_composite(knob.rotate(-math.degrees(a), resample=Image.BICUBIC))
        cell.alpha_composite(fg)
        small = cell.resize((px, px), Image.LANCZOS)
        out.alpha_composite(small, ((frame - px) // 2, i * frame + (frame - px) // 2))
    return out


def knob_still(r, value01):
    """one frame of the strip (for the previews and the picking page)"""
    px = 2 * r + 8
    bg, knob, fg = rogan(knob_kind(r), px)
    a = -ROGAN + 2.0 * ROGAN * value01
    cell = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    cell.alpha_composite(bg)
    cell.alpha_composite(knob.rotate(-math.degrees(a), resample=Image.BICUBIC))
    cell.alpha_composite(fg)
    return cell.resize((px, px), Image.LANCZOS)


ENC_SWEEP = 150.0


def encoder_knob(angle_deg):
    """the encoder's turning part (the KICK encoder inside its red ring) with a red mark so it shows its turn"""
    k = part("encoder_knob.png")
    k = scaled(k, ENC_F)
    big = k.resize((k.width * SS, k.height * SS), Image.LANCZOS)
    d = ImageDraw.Draw(big)
    c = big.width / 2.0
    r0, r1 = c * 0.70, c * 0.90
    w = 5 * SS
    d.line([(c, c - r0), (c, c - r1)], fill=ACCENT + (255,), width=w)
    d.ellipse([c - w / 2, c - r1 - w / 2, c + w / 2, c - r1 + w / 2], fill=ACCENT + (255,))
    d.ellipse([c - w / 2, c - r0 - w / 2, c + w / 2, c - r0 + w / 2], fill=ACCENT + (255,))
    big = big.rotate(-angle_deg, resample=Image.BICUBIC)
    return big.resize(k.size, Image.LANCZOS)


def encoder_strip(r=58):
    frame = 2 * r + 10
    out = Image.new("RGBA", (frame, frame * FRAMES), (0, 0, 0, 0))
    for i in range(FRAMES):
        a = -ENC_SWEEP + 2 * ENC_SWEEP * i / (FRAMES - 1)
        k = encoder_knob(a)
        out.alpha_composite(k, ((frame - k.width) // 2, i * frame + (frame - k.height) // 2))
    return out


# ------------------------------------------------------------------------------------------------ small pictures
def rr(img, box, r, fill=None, outline=None, width=1):
    """a rounded rectangle drawn supersampled onto an RGBA image"""
    x0, y0, x1, y1 = box
    w, h = int(math.ceil(x1 - x0)) + 2, int(math.ceil(y1 - y0)) + 2
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    ImageDraw.Draw(big).rounded_rectangle([SS, SS, (x1 - x0 + 1) * SS - 1, (y1 - y0 + 1) * SS - 1], radius=r * SS,
                                          fill=fill, outline=outline, width=width * SS)
    img.alpha_composite(big.resize((w, h), Image.LANCZOS), (int(x0) - 1, int(y0) - 1))


def tile(text, w, h, state="off", f=None, radius=8):
    """a big readable tile: off (dark), saved (dark red), on (red)"""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if state == "on":
        rr(im, (1, 1, w - 2, h - 2), radius, fill=ACCENT + (255,), outline=ACCENT_SOFT + (255,), width=2)
        col = (255, 255, 255)
    elif state == "saved":
        rr(im, (1, 1, w - 2, h - 2), radius, fill=ACCENT_DARK + (255,), outline=ACCENT_SOFT + (255,), width=2)
        col = (240, 240, 240)
    elif state == "press":
        rr(im, (1, 1, w - 2, h - 2), radius, fill=(70, 70, 70, 255), outline=(200, 200, 200, 255), width=2)
        col = (255, 255, 255)
    else:
        rr(im, (1, 1, w - 2, h - 2), radius, fill=TILE_OFF + (255,), outline=TILE_EDGE + (255,), width=2)
        col = (214, 214, 214)
    if text:
        ImageDraw.Draw(im).text((w / 2, h / 2 + 1), text, font=f or F_TILE, fill=col + (255,), anchor="mm")
    return im


def blank(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def flash(w, h, alpha=60, radius=10):
    im = blank(w, h)
    rr(im, (1, 1, w - 2, h - 2), radius, fill=(255, 255, 255, alpha))
    return im


def arrow(direction, w=42, h=42, lit=False):
    """the stepper's ends: a red triangle on the value box (the box itself is in the page art)"""
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy, s = w * SS / 2, h * SS / 2, 9 * SS
    col = (255, 255, 255, 255) if lit else ACCENT_SOFT + (255,)
    if direction == "prev":
        d.polygon([(cx - s * 0.7, cy), (cx + s * 0.6, cy - s), (cx + s * 0.6, cy + s)], fill=col)
    else:
        d.polygon([(cx + s * 0.7, cy), (cx - s * 0.6, cy - s), (cx - s * 0.6, cy + s)], fill=col)
    return im.resize((w, h), Image.LANCZOS)


# ---- the cables: KutilXXL's (0.3.3, tested on the Force): its curve, its cable and plug drawing, its colours
def cable_points(p1, p2, n=48, floor=1e9):
    (x1, y1), (x2, y2) = p1, p2
    dist = math.hypot(x2 - x1, y2 - y1)
    sag = 22 + 0.2 * dist
    bow = 0.0
    if abs(x2 - x1) < 0.35 * abs(y2 - y1):
        bow = (0.18 * abs(y2 - y1) + 16) * (1 if (int(x1) // 7) % 2 else -1)
    low = min(max(y1, y2) + sag, floor)
    c1 = (x1 + (x2 - x1) * 0.2 + bow, low)
    c2 = (x2 - (x2 - x1) * 0.2 + bow, low)
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        a, b, c, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        pts.append((a * x1 + b * c1[0] + c * c2[0] + e * x2, a * y1 + b * c1[1] + c * c2[1] + e * y2))
    return pts


PLUG_R = 20


def draw_cable(p1, p2, colour, plug=PLUG_R, clip=(0, 0, W, H), plug2=True):
    """-> (image, x, y): KutilXXL's (BUSTEDXXL) cable, exactly its drawing, scaled to these jacks (KutilXXL's jacks are
    about 15 px round, these 28: plug and cable sizes follow)"""
    width, outline = 7.5, 11.5
    pts = cable_points(p1, p2, floor=clip[3] - outline - 2)
    m = outline + plug + 2
    x0 = max(clip[0], int(math.floor(min(p[0] for p in pts) - m)))
    y0 = max(clip[1], int(math.floor(min(p[1] for p in pts) - m)))
    x1 = min(clip[2], int(math.ceil(max(p[0] for p in pts) + m)))
    y1 = min(clip[3], int(math.ceil(max(p[1] for p in pts) + m)))
    S = 3
    im = Image.new("RGBA", ((x1 - x0) * S, (y1 - y0) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sp = [((x - x0) * S, (y - y0) * S) for x, y in pts]
    dark = tuple(int(v * 0.45) for v in colour)
    d.line(sp, fill=dark + (235,), width=max(1, int(outline * S)), joint="curve")
    d.line(sp, fill=colour + (240,), width=max(1, int(width * S)), joint="curve")
    hl = tuple(min(255, int(v * 1.35) + 30) for v in colour)
    d.line([(x, y - width * S * 0.22) for x, y in sp], fill=hl + (150,), width=max(1, int(width * S * 0.25)))
    ends = [sp[0]] + ([sp[-1]] if plug2 else [])
    for (x, y) in ends:
        draw_plug(d, x, y, plug * S, colour)
    im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    return im, x0, y0


def draw_plug(d, x, y, r, colour):
    """KutilXXL's plug: a dark rim, the cable's colour, a light spot"""
    dark = tuple(int(v * 0.45) for v in colour)
    hl = tuple(min(255, int(v * 1.35) + 30) for v in colour)
    d.ellipse([x - r, y - r, x + r, y + r], fill=dark + (255,))
    d.ellipse([x - r * 0.78, y - r * 0.78, x + r * 0.78, y + r * 0.78], fill=colour + (255,))
    d.ellipse([x - r * 0.35, y - r * 0.55, x + r * 0.1, y - r * 0.1], fill=hl + (200,))


def tag_image(text, colour):
    """the name at the end of a cable that leaves the page (KutilXXL's tag, at this plugin's 26 px minimum text)"""
    f = font("Bold", 26)
    w = int(ImageDraw.Draw(Image.new("RGB", (4, 4))).textlength(text, font=f)) + 24
    h = 40
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=8 * S, fill=(18, 18, 18, 235), outline=colour + (255,), width=2 * S)
    d.text((w * S / 2, h * S / 2), text, font=font("Bold", 26 * S), fill=INK + (255,), anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


STUB_REACH = 160


# ---- HOMICIDE's cable (0.2.2): its draw_path and its edge stub, at this panel's jack size
HM_FLOOR = H - 2 * 5.0 - 2
HM_PLUG = 17


def hm_cable(pts, colour, plug=HM_PLUG, plug2=True):
    """HOMICIDE's draw_path: dark outline, coloured core, a highlight, a plug at each end (KUTILXXL's / BUSTEDXXL's
    cable, a little see-through so the panel's text reads under it); -> (image, x, y)"""
    width, outline = 5.5, 8.5
    m = outline + plug + 2
    x0 = max(0, int(math.floor(min(p[0] for p in pts) - m)))
    y0 = max(0, int(math.floor(min(p[1] for p in pts) - m)))
    x1 = min(W, int(math.ceil(max(p[0] for p in pts) + m)))
    y1 = min(H, int(math.ceil(max(p[1] for p in pts) + m)))
    S = 3
    im = Image.new("RGBA", ((x1 - x0) * S, (y1 - y0) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sp = [((x - x0) * S, (y - y0) * S) for x, y in pts]
    dark = tuple(int(v * 0.45) for v in colour)
    d.line(sp, fill=dark + (200,), width=max(1, int(outline * S)), joint="curve")
    d.line(sp, fill=colour + (205,), width=max(1, int(width * S)), joint="curve")
    hl = tuple(min(255, int(v * 1.35) + 30) for v in colour)
    d.line([(x, y - width * S * 0.22) for x, y in sp], fill=hl + (130,), width=max(1, int(width * S * 0.25)))
    for (x, y) in [sp[0]] + ([sp[-1]] if plug2 else []):
        r = plug * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=dark + (255,))
        d.ellipse([x - r * 0.78, y - r * 0.78, x + r * 0.78, y + r * 0.78], fill=colour + (255,))
        d.ellipse([x - r * 0.35, y - r * 0.55, x + r * 0.1, y - r * 0.1], fill=hl + (200,))
    return im.resize((x1 - x0, y1 - y0), Image.LANCZOS), x0, y0


def hm_edge(p1, side, ey, colour):
    """HOMICIDE's edge_stub: from the jack, hanging out through the left / right edge at height ey (no tag)"""
    ex = -14 if side == "l" else W + 14
    return hm_cable(cable_points(p1, (ex, ey), floor=HM_FLOOR), colour, plug2=False)


def src_y(n):
    """the height a cable from output n crosses the screen edge at: one height per output, in the jack strip"""
    y0, y1 = spec.STRIP_Y + 14, H - 14
    return y0 + (y1 - y0) * (n + 0.5) / len(spec.OUTS)


def page_y(pg):
    """the height a cable to page pg leaves at (one bundle per page, HOMICIDE's edge_y)"""
    return H - 18 - 31 * spec.IN_PAGES.index(pg)


def plug_only(p1, colour):
    """a cable to or from another page: only its plug in the socket (KutilXXL's plug); -> (image, x, y)"""
    S = 3
    n = (2 * PLUG_R + 4) * S
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw_plug(ImageDraw.Draw(im), n / 2, n / 2, PLUG_R * S, colour)
    im = im.resize((n // S, n // S), Image.LANCZOS)
    return im, int(round(p1[0] - im.width / 2)), int(round(p1[1] - im.height / 2))


def edge_cable(p1, colour, side):
    """a cable to or from another page: from the plug in this socket off the left or right edge of the screen, toward
    the page its other end is on (as KutilXXL / BUSTEDXXL's cross-screen cables, without the tag); -> (image, x, y)"""
    ex = -14 if side == "l" else W + 14
    return draw_cable(p1, (ex, min(H - 40, p1[1] + 34)), colour, plug2=False)


def stub(p1, colour, label):
    """a cable to or from another page (KutilXXL's cross-screen stub): from the jack toward the nearer side of the panel,
    with the name of where it goes; -> (image, x, y)"""
    side = "l" if p1[0] < W / 2 else "r"
    ex = max(STUB_REACH * 0.35 + 30, p1[0] - STUB_REACH) if side == "l" else min(W - STUB_REACH * 0.35 - 30, p1[0] + STUB_REACH)
    low_row = p1[1] > (spec.ROW_Y[0] + spec.ROW_Y[1]) / 2
    p2 = (ex, p1[1] - 34) if low_row else (ex, min(H - 30, p1[1] + 30))   # the bottom row's stubs rise, never off the page
    im, x0, y0 = draw_cable(p1, p2, colour, plug2=False)
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.alpha_composite(im, (x0, y0))
    # no name tag: the cable just leaves the page (tags removed at the user's ask, 0.1.3)
    bb = full.getbbox()
    return full.crop(bb), bb[0], bb[1]


def ring(size=84):
    """the ring round a picked socket: KutilXXL's (a plain ring in the plugin's accent)"""
    r = 34
    S = 4
    im = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    c = size * S / 2
    ImageDraw.Draw(im).ellipse([c - r * S, c - r * S, c + r * S, c + r * S], outline=ACCENT + (255,), width=4 * S)
    return im.resize((size, size), Image.LANCZOS)


# what the manual says each distortion without a drawn curve is (References), two short lines in the diagram's place
TYPE_WORDS = {
    "Disto": ("ANALOG", "LIMITER"), "Attrac": ("CHAOTIC", "ATTRACTOR"), "Lowfi": ("OP-AMP", "SLEW"),
    "Lowrfi": ("NONLINEAR", "SLEW"), "BrwnNz": ("RANDOM", "WALK NOISE"), "Filter": ("SHAPER +", "RESO LPF"),
    "DwnSpl": ("SAMPLE", "& HOLD"), "Bitcrsh": ("BIT DEPTH", "CRUSH"), "Jelly": ("ENVELOPE", "DRIVEN"),
    "Fractl": ("CHAOTIC", "FEEDBACK"), "Accum": ("MODULATOR", "LIKE"), "TimeFr": ("TIME", "FREEZE"),
    "Clicks": ("VINYL", "CLICKS"), "ChastB": ("FLOAT", "MANTISSA"), "SuspB": ("FLOAT", "EXPONENT"),
    "Vinyl": ("RIAA +", "STYLUS"), "Vynil": ("VINYL", "+ DC"), "Bounce": ("BALL IN", "CYLINDER"),
    "Zippy": ("LORENZ", "CHAOS"),
}


def diagram(entry, name):
    """a TYPE's picture for the MAIN screen, as the manual draws them: the transfer curve (input across, output up),
    the plain line with MOD fully left and the shaded lines as MOD turns right, measured from the DSP itself;
    the distortions the manual draws no curve for show what they are in two words"""
    x, y, w, h = spec.DIAG_BOX
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=6 * SS, fill=(16, 16, 16, 255), outline=(60, 60, 60, 255),
                        width=2 * SS)
    if entry["kind"] != "curve":
        im = im.resize((w, h), Image.LANCZOS)
        dd = ImageDraw.Draw(im)
        a, b = TYPE_WORDS[name]
        f = font("Bold", 28)
        for s, yy in ((a, h / 2 - 20), (b, h / 2 + 20)):
            while dd.textlength(s, font=f) > w - 16:
                f = font("Bold", f.size - 1)
        dd.text((w / 2, h / 2 - 20), a, font=f, fill=ACCENT_SOFT + (255,), anchor="mm")
        dd.text((w / 2, h / 2 + 20), b, font=f, fill=INK + (255,), anchor="mm")
        return im
    g = (58, 58, 58, 255)
    for i in range(1, 4):
        gx, gy = w * SS * i / 4, h * SS * i / 4
        d.line([gx, 4 * SS, gx, (h - 4) * SS], fill=g, width=SS)
        d.line([4 * SS, gy, (w - 4) * SS, gy], fill=g, width=SS)
    d.line([w * SS / 2, 4 * SS, w * SS / 2, (h - 4) * SS], fill=ACCENT_DARK + (255,), width=2 * SS)
    d.line([4 * SS, h * SS / 2, (w - 4) * SS, h * SS / 2], fill=ACCENT_DARK + (255,), width=2 * SS)
    pad = 12
    curves = entry["curves"]
    m = max(1e-6, max(abs(p[1]) for c in curves for p in c))

    def pts(c):
        return [((pad + (u + 1) / 2 * (w - 2 * pad)) * SS, (h - pad - (v / m + 1) / 2 * (h - 2 * pad)) * SS) for u, v in c]

    for k, c in reversed(list(enumerate(curves[1:], 1))):      # shaded: MOD turned right, fainter the further
        a = int(200 - 45 * k)
        d.line(pts(c), fill=ACCENT_SOFT + (a,), width=2 * SS, joint="curve")
    d.line(pts(curves[0]), fill=ACCENT + (255,), width=4 * SS, joint="curve")   # plain: MOD fully left
    return im.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------------------------------------------ the pages
class Page:
    def __init__(self, name):
        self.name = name
        self.img = Image.new("RGBA", (W, H), RAIL + (255,))
        self.texts = []        # (xy, text, font, colour, anchor)
        self.parts = []        # (image, x, y)
        self.check = []        # (what, box) for the overlap check
        self.screws = []

    def text(self, xy, s, f, col, anchor="mm", check=True):
        self.texts.append((xy, s, f, col, anchor))
        if check:
            bb = ImageDraw.Draw(self.img).textbbox(xy, s, font=f, anchor=anchor)
            self.check.append(("text " + s, bb))

    def put(self, im, cx, cy):
        self.parts.append((im, int(round(cx - im.width / 2)), int(round(cy - im.height / 2))))

    def module(self, full=False):
        d = ImageDraw.Draw(self.img)
        x0, x1 = spec.MOD_X0, spec.MOD_X1
        strip = H if full else spec.STRIP_Y
        d.rectangle([x0, 0, x1, strip], fill=BLACK + (255,))
        if not full:
            d.rectangle([x0, strip, x1, H], fill=GREY + (255,))
            d.rectangle([x0, strip - 2, x1, strip + 1], fill=ACCENT + (255,))
        d.line([x0, 0, x0, H], fill=(10, 10, 10, 255), width=2)
        d.line([x1, 0, x1, H], fill=(10, 10, 10, 255), width=2)
        rs = scaled(part("rail_screw.png"), 1.0)
        for x in (30, W - 30):
            for y in (32, H - 32):
                self.put(rs, x, y)
        for i, (sx, sy) in enumerate(spec.SCREWS):
            on_grey = sy > spec.STRIP_Y and not full
            self.put(scaled(part("screw_head.png" if on_grey else "screw.png"), SCALE), sx, sy)
            self.screws.append((sx, sy, 16))

    def finish(self):
        out = self.img.copy()
        for im, x, y in self.parts:
            out.alpha_composite(im, (x, y))
        d = ImageDraw.Draw(out)
        for xy, s, f, col, anchor in self.texts:
            d.text(xy, s, font=f, fill=col + (255,), anchor=anchor)
        return out

    def overlaps(self, m=4):
        bad = []
        for sx, sy, sr in self.screws:
            for n, b in self.check:
                nx, ny = min(max(sx, b[0]), b[2]), min(max(sy, b[1]), b[3])
                if math.hypot(sx - nx, sy - ny) < sr + m:
                    bad.append(("screw", n))
        for i in range(len(self.check)):
            for j in range(i + 1, len(self.check)):
                (na, a), (nb, b) = self.check[i], self.check[j]
                if not (na.startswith("text") or nb.startswith("text")):
                    continue
                mm = 2 if ("jack" in na or "jack" in nb) else m    # a Q or J tail may come 2 px from a jack's nut
                if a[0] < b[2] + mm and b[0] < a[2] + mm and a[1] < b[3] + mm and b[1] < a[3] + mm:
                    bad.append((na, nb))
        return bad


def stepper_box(c):
    x0 = c["cx"] - c["w"] / 2.0
    y0 = c["top"] + 40
    return (x0, y0, x0 + c["w"], y0 + c["h"])


def control_boxes(c):
    """the boxes a control covers (for the overlap check)"""
    k = c["kind"]
    if k in ("knob", "att"):
        r = c["r"] + 4
        return [(c["cx"] - r, c["cy"] - r, c["cx"] + r, c["cy"] + r)]
    if k == "encoder":
        return [(c["cx"] - c["r"], c["cy"] - c["r"], c["cx"] + c["r"], c["cy"] + c["r"])]
    if k == "step":
        return [stepper_box(c)]
    if k in ("tile", "button"):
        x, y, w, h = c["box"]
        return [(x, y, x + w, y + h)]
    if k == "tiles":
        return [(x, y, x + w, y + h) for x, y, w, h in c["boxes"]]
    return []


def draw_controls(p):
    """the fixed parts of every control on page p: names, value boxes, the encoder, empty step tiles, att signs"""
    for c in spec.CONTROLS:
        if c["page"] != p.name:
            continue
        k = c["kind"]
        for b in control_boxes(c):
            p.check.append(("ctl " + c["key"], b))
        if k == "knob":
            p.text(c.get("label_xy") or (c["cx"], c["cy"] + c["r"] + spec.KNOB_LABEL_DY), c["label"], F_LABEL, INK)
        elif k == "att":
            r = c["r"]
            p.text((c["cx"] - r - 24, c["cy"] + 2), "–", F_LABEL, INK)
            p.text((c["cx"] + r + 24, c["cy"] + 2), "+", F_LABEL, INK)
        elif k == "encoder":
            p.put(scaled(part("encoder.png"), ENC_F * c["r"] / 62.0), c["cx"], c["cy"])
            p.text(c.get("label_xy") or (c["cx"], c["cy"] + c["r"] + spec.KNOB_LABEL_DY), c["label"], F_LABEL, INK)
        elif k == "step":
            p.text(c.get("label_xy") or (c["cx"], c["top"] + spec.STEP_LABEL_DY), c["label"], F_LABEL, INK)
            b = stepper_box(c)
            rr(p.img, b, 8, fill=BOX + (255,), outline=TILE_EDGE + (255,), width=2)
        elif k == "button" and c["key"].startswith("step_"):
            x, y, w, h = c["box"]
            t = tile(c["text"], int(w), int(h), "off", F_BIG)
            p.parts.append((t, int(round(x)), int(round(y))))
        if c.get("label_xy") and k in ("tiles", "tile", "button"):
            p.text(c["label_xy"], c["label"], F_LABEL, INK)


def draw_screen(p):
    scr = spec.SCREENS.get(p.name)
    if not scr:
        return
    x0, y0, x1, y1, n = scr
    rr(p.img, (x0, y0, x1, y1), 10, fill=(10, 10, 10, 255), outline=ACCENT + (255,), width=3)
    p.check.append(("screen", (x0, y0, x1, y1)))


def draw_jacks(p):
    jacks = [j for j in spec.JACKS if j["page"] == p.name]
    for r in (0, 1):
        row = {j["col"]: j for j in jacks if j["row"] == r}
        y = spec.ROW_Y[r]
        i = 0
        while i < 7:
            j = row.get(i)
            kind = j["kind"] if j else None
            if kind in ("out", "audio_out", "audio_in"):
                e = i
                while e + 1 < 7 and row.get(e + 1) and row[e + 1]["kind"] == kind:
                    e += 1
                box = (spec.COLS[i] - 72, y - 76, spec.COLS[e] + 72, y + 38)
                if kind == "audio_in":
                    rr(p.img, box, 24, outline=(40, 40, 40, 255), width=3)
                else:
                    rr(p.img, box, 24, fill=(14, 14, 14, 255))
                i = e + 1
            else:
                i += 1
        for c, j in row.items():
            x = spec.COLS[c]
            p.put(scaled(part("jack.png"), SCALE), x, y)
            col = INK if j["kind"] in ("out", "audio_out") else INK_DARK
            p.text((x, y - spec.JACK_LABEL_DY), j["label"], F_LABEL, col)
            p.check.append(("jack " + j["key"], (x - 28, y - 28, x + 28, y + 28)))
    if p.name == "MAIN":
        a, b = spec.COLS[1], spec.COLS[2]
        logo = part("logo.png")
        p.put(scaled(logo, ((b - a) + 120) / logo.width), (a + b) / 2, spec.ROW_Y[1] - 6)


F_PATCH = font("Bold", 26)


def patch_art(p):
    """the PATCH page: one grey panel, a row per module and direction, the outputs on dark strips (as on the modules)"""
    d = ImageDraw.Draw(p.img)
    d.rectangle([spec.MOD_X0, 0, spec.MOD_X1, H], fill=GREY + (255,))
    jack = scaled(part("jack.png"), SCALE * 0.82)
    for r, (title, kind, js) in enumerate(spec.PATCH_ROWS):
        y = spec.PATCH_Y0 + r * spec.PATCH_DY
        if kind == "out":
            x1 = spec.PATCH_X0 + (len(js) - 1) * spec.PATCH_DX
            rr(p.img, (spec.PATCH_X0 - 60, y - 52, x1 + 60, y + 30), 18, fill=(14, 14, 14, 255))
        w1, w2 = title.split()
        p.text((108, y - 24), w1, F_PATCH, INK_DARK, "lm")
        p.text((108, y + 6), w2, F_PATCH, INK_DARK, "lm")
        for c, j in enumerate(js):
            x = spec.PATCH_X0 + c * spec.PATCH_DX
            p.put(jack, x, y + 4)
            p.text((x, y - spec.PATCH_LABEL_DY), j["label"], F_PATCH, INK if kind == "out" else INK_DARK)


def page_art(name, controls=True):
    p = Page(name)
    if name == "PATCH":
        p.module()
        patch_art(p)
        return p
    p.module()
    draw_screen(p)
    if controls:
        draw_controls(p)
    draw_jacks(p)
    return p


# ------------------------------------------------------------------------------------------------ patching pages
def picking_overlay(name):
    """shown over the top of any page while a cable waits for its other end (the controls step aside)"""
    p = Page(name)
    p.module()
    rr(p.img, (100, 110, 1180, 382), 16, fill=(12, 12, 12, 255), outline=ACCENT + (255,), width=3)
    p.text((140, 150), "PATCHING", F_LABEL, ACCENT_SOFT, "lm")
    p.text((140, 330), "TAP BOTH ENDS", F_HINT, DIM_TEXT, "lm")
    return p.finish().crop((0, 0, W, spec.STRIP_Y - 2)).convert("RGB")


def connected_page():
    p = Page("CONNECTED")
    p.module(full=True)
    p.text((640, 62), "CONNECTED", F_TITLE, INK)
    d = ImageDraw.Draw(p.img)
    d.rectangle([160, 96, 1120, 99], fill=ACCENT + (255,))
    for lbl, y in (("FROM", spec.CONN_FROM_Y), ("TO", spec.CONN_TO_Y)):
        p.text((140, y - 52), lbl, F_HINT, DIM_TEXT, "lm")
        rr(p.img, (140, y - 30, 1140, y + 30), 10, fill=BOX + (255,), outline=TILE_EDGE + (255,), width=2)
    big = Image.new("RGBA", (40 * SS, 70 * SS), (0, 0, 0, 0))
    bd = ImageDraw.Draw(big)
    bd.rectangle([17 * SS, 0, 23 * SS, 46 * SS], fill=ACCENT + (255,))
    bd.polygon([(2 * SS, 42 * SS), (38 * SS, 42 * SS), (20 * SS, 68 * SS)], fill=ACCENT + (255,))
    p.put(big.resize((40, 70), Image.LANCZOS), 640, (spec.CONN_FROM_Y + spec.CONN_TO_Y) / 2)
    return p.finish().convert("RGB")


def dim_strip(name, which):
    """the sockets that cannot take the cable being made, dimmed: which = 'outs' (an input is wanted) or 'ins'"""
    y0 = spec.STRIP_Y
    im = Image.new("RGBA", (W, H - y0), (0, 0, 0, 0))
    for j in spec.JACKS:
        if j["page"] != name:
            continue
        k = j["kind"]
        dim = k in ("audio_in", "audio_out") or (k == "out" and which == "outs") or (k == "in" and which == "ins")
        if not dim:
            continue
        x, y = spec.jack_xy(j)
        on_black = k in ("out", "audio_out")
        rr(im, (x - 64, y - 66 - y0, x + 64, y + 34 - y0), 14,
           fill=((0, 0, 0, 175) if on_black else (217, 217, 217, 205)))
    return im


# ------------------------------------------------------------------------------------------------ the browser tile
def browser_tile():
    im = Image.new("RGBA", (270, 110), BLACK + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 76, 269, 109], fill=GREY + (255,))
    d.rectangle([0, 74, 269, 77], fill=ACCENT + (255,))
    k = knob_still(30, 0.7)
    im.alpha_composite(k, (14, 6))
    im.alpha_composite(scaled(knob_still(30, 0.35), 1.0), (88, 6))
    d.text((240, 38), "DISTRUCTION", font=font("Bold", 30), fill=INK + (255,), anchor="rm")
    logo = part("logo.png")
    lg = scaled(logo, 26 / logo.height)
    im.alpha_composite(lg, (int(135 - lg.width / 2), 79))
    d.rectangle([0, 0, 269, 109], outline=(90, 90, 90, 255), width=2)
    return im.convert("RGB")


def main():
    """the page renders alone (tools/post_skin.py puts the art into the skin)"""
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "art")
    os.makedirs(out, exist_ok=True)
    bad = []
    for n in spec.PAGES:
        p = page_art(n)
        p.finish().convert("RGB").save(os.path.join(out, "bg_%s.png" % n))
        for b in p.overlaps():
            bad.append((n,) + b)
    for b in bad:
        print("overlap:", b)
    print("art: %d pages -> %s, %d overlaps" % (len(spec.PAGES), out, len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
