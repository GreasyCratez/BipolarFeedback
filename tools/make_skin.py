#!/usr/bin/env python3
"""Bipolar Feedback skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

0.2.0: the pedal as a 3D object on a warm wooden table, after the real active-feedback-loop pedal (handbook
references/pedal-3d-process.md, the route of Junkz / Howlz 0.2.0). tools/chassis/pedal.png is a path-traced colour plate
of our own model (tools/render_pedal.py, Blender; the print is tools/face_paint.py): a stone-washed aluminium box under
hand-stamped black capitals, a large FEED knob and two smaller WET / DRY knobs in gloss black with knurled skirts, two
chrome mini toggles, a chrome-domed LED, a chrome footswitch, the Greasy.wtf mark, all standing on varnished planks.
The plate and its anchors.json are checked in, so this script needs only Pillow and numpy. Live on the pedal: the three
knob pointers (engraved lines drawn in the plate's perspective from the anchors), both toggles (rendered positions),
the LED (lit while engaged) and the footswitch.

The CONTROL DECK on the right holds the four Q-Link columns, in the order the hardware banks them (Q-Links.json is
byte-identical to 0.1.3): A the knobs (FEED, WET, DRY), B the switches (FEED +/-, WET +/-, ENGAGE), C the tray's three
SLOT devices and LOOP DELAY, D their AMOUNTs and LOOP TONE. LEVEL and NOISE FLOOR are touch only (under A and B, outside
their frames). The BENT page (fnKey 1) is tools/bent_board.py + tools/bent_spec.py, untouched.

No maker name, logo, product name or copied artwork anywhere.

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
SKIRT = 0.343                                  # (defaults used by the hardware drawers below)
SS = 4
TOG_TOP, TOG_R = 29, 27.72                     # a toggle image: the nut's centre from the top, and its radius
PS = 3
OLIVE = (196, 214, 92)                         # the LED, the deck's lines
OLIVE_DEEP = (118, 134, 44)
OUT_TOP, OUT_BOT = (40, 44, 22), (22, 25, 12)
OUT_LINE = (196, 208, 112)
OUT_TEXT = (244, 247, 228)
import argparse
import json
import math
import os
import random
import shutil
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_HEAVY = os.path.join(HERE, "fonts", "Barlow-BlackItalic.ttf")     # OFL

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/bipolar_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Feed", "Wet", "Dry", "Feed Pol", "Wet Pol", "Engage", "Slot 1", "Amount 1", "Slot 2", "Amount 2",
          "Slot 3", "Amount 3", "Loop Delay", "Loop Tone", "Noise",
          "Coil", "Gnaw", "Hiss", "Skin", "Shed", "Twist", "Route", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
DEVS = ["Off", "Fuzz", "Phaser", "Reverb", "Delay", "Pitch", "Ring", "Filter", "Tape", "Crush"]
CHOICES = {"Slot 1": DEVS, "Slot 2": DEVS, "Slot 3": DEVS, "Route": ["Stock", "Reverse", "Pair"]}
BOOLS = ["Engage", "Noise", "Bend"]
SIGNS = ["Feed Pol", "Wet Pol"]


def H(name):
    return "Parameter %d" % P[name]


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


HID_LINE = OUT_LINE
HID_TEXT = OUT_TEXT


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def rotated_text(text, fnt, fill, track=1.5, pad=4):
    """Text rotated 90 degrees counter-clockwise (reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    im = Image.new("RGB", (w, h))
    px = im.load()
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m



def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = linear(big, big, light, dark, 60)
    layer.paste(g, (0, 0), circle_mask(big, r, cx, cy))
    return layer
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a

# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def hexagon(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def knob_strip(size, frames, skirt=SKIRT, tip=1.42, white_line=False, tip_col=(14, 14, 16), line_col=(238, 238, 232)):
    """The pedal's knob: a dark flat top inside a knurled skirt with a bright rim, and a pointed, teardrop tip that sticks
    out of the rim at the pointer (a white line along it on the big one). Fixed top-left lighting."""
    big = size * SS
    c = big / 2
    sr = big * skirt
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - sr * 0.98, c - sr * 0.86, c + sr * 1.02, c + sr * 1.14], fill=(0, 0, 0, 125))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.022)))
    # skirt: dark metal, a bright rim on the lit side
    sk = linear(big, big, (66, 66, 70), (14, 14, 16), 55)
    base.paste(sk, (0, 0), circle_mask(big, sr, c, c))
    d = ImageDraw.Draw(base)
    nk = 96
    for k in range(nk):
        a = 2 * math.pi * k / nk
        r0, r1 = sr * 0.80, sr * 0.975
        lit = math.cos(a + 2.35)                       # light from the top left
        col = (128, 128, 134, 120) if lit > 0.1 else ((4, 4, 5, 150) if lit < -0.1 else (70, 70, 74, 100))
        d.line([(c + math.cos(a) * r0, c + math.sin(a) * r0), (c + math.cos(a) * r1, c + math.sin(a) * r1)], fill=col, width=max(2, SS))
    d.ellipse([c - sr, c - sr, c + sr, c + sr], outline=(104, 104, 110, 230), width=int(SS * 1.4))
    d.arc([c - sr, c - sr, c + sr, c + sr], 175, 285, fill=(196, 196, 202, 190), width=int(SS * 1.8))
    d.arc([c - sr * 0.985, c - sr * 0.985, c + sr * 0.985, c + sr * 0.985], 300, 420, fill=(6, 6, 8, 160), width=int(SS * 1.6))
    # the flat top: glossy near-black with a faint sheen
    tr = sr * 0.80
    top = radial(big, (74, 74, 78), (40, 40, 43), centre=(0.40, 0.34), power=0.8)
    base.paste(top, (0, 0), circle_mask(big, tr, c, c))
    d = ImageDraw.Draw(base)
    d.ellipse([c - tr, c - tr, c + tr, c + tr], outline=(8, 8, 10, 255), width=int(SS * 1.6))
    d.arc([c - tr + SS * 3, c - tr + SS * 3, c + tr - SS * 3, c + tr - SS * 3], 195, 285, fill=(255, 255, 255, 70), width=SS * 2)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - 150.0 + 300.0 * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux

        def pt(r, w_):
            return (c + ux * r + nx * w_, c + uy * r + ny * w_)

        # teardrop tip: wide at the skirt, a long concave taper to a point
        left, right = [], []
        steps = 14
        for i in range(steps + 1):
            t = i / steps
            r = sr * (0.84 + (tip - 0.84) * t)
            half = sr * 0.36 * math.cos(math.pi / 2 * t) ** 1.8 + (sr * 0.012 if i < steps else 0.0)
            left.append(pt(r, half))
            right.append(pt(r, -half))
        poly = left + right[::-1]
        dd.polygon(poly, fill=rgba(tip_col, 255))
        dd.line(left, fill=(150, 150, 156, 220) if nx * -0.7 + ny * -0.7 > 0 else (96, 96, 100, 170), width=int(SS * 1.5))
        dd.line(right, fill=(150, 150, 156, 220) if (-nx) * -0.7 + (-ny) * -0.7 > 0 else (70, 70, 74, 150), width=int(SS * 1.5))
        if white_line:
            dd.line([pt(sr * 0.90, 0), pt(sr * (tip - 0.04), 0)], fill=rgba(line_col, 255), width=int(SS * 2.8))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip
def stomp(size, pressed=False):
    """The footswitch from above: a chrome hex nut, a ring, a flat pale chrome cap (as the photo)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hexagon(c + big * 0.02, c + big * 0.045, big * 0.47), fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    hexpts = hexagon(c, c, big * 0.47)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hexpts, fill=255)
    nut = linear(big, big, (250, 250, 252), (110, 110, 118), 55).convert("RGBA")
    im.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(im)
    for k in range(6):                                            # bevelled edges of the nut
        a, b = hexpts[k], hexpts[(k + 1) % 6]
        mid = (a[0] + b[0]) / 2 - c, (a[1] + b[1]) / 2 - c
        lit = (-mid[0] * 0.7 - mid[1] * 0.7) > 0
        d.line([a, b], fill=(255, 255, 255, 220) if lit else (64, 64, 72, 230), width=int(SS * 2.2))
    d.polygon(hexpts, outline=(86, 86, 94, 255))
    im = Image.alpha_composite(im, chrome(big, big * 0.385, c, c, (240, 240, 244), (92, 92, 100)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.385, c - big * 0.385, c + big * 0.385, c + big * 0.385], outline=(60, 60, 68, 255), width=int(SS * 1.5))
    d.ellipse([c - big * 0.33, c - big * 0.33, c + big * 0.33, c + big * 0.33], outline=(255, 255, 255, 150), width=SS)
    d.rectangle([c - big * 0.035, c - big * 0.385, c + big * 0.035, c - big * 0.33], fill=(14, 14, 16, 255))   # the notch
    capr = big * (0.285 if not pressed else 0.272)
    cy = c + (SS * 2.5 if pressed else 0)
    cap = linear(big, big, (252, 252, 254), (196, 198, 204) if not pressed else (176, 178, 184), 60)
    cm = circle_mask(big, capr, c, cy)
    im.paste(cap, (0, 0), cm)
    d = ImageDraw.Draw(im)
    d.ellipse([c - capr, cy - capr, c + capr, cy + capr], outline=(120, 120, 128, 255), width=int(SS * 1.6))
    d.arc([c - capr + SS * 2, cy - capr + SS * 2, c + capr - SS * 2, cy + capr - SS * 2], 190, 280, fill=(255, 255, 255, 220), width=SS * 2)
    return downsample(im, size, size)


def toggle_img(w, h, minus):
    """A chrome mini toggle seen from above: a hex nut, a washer, a lever that points to '+' (left) or '-' (right)."""
    k = SS
    big = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    cx, cy = w * k / 2, TOG_TOP * k
    r = TOG_R * k
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hexagon(cx + 2 * k, cy + 3.5 * k, r), fill=(0, 0, 0, 105))
    big = Image.alpha_composite(big, sh.filter(ImageFilter.GaussianBlur(2.2 * k)))
    hp = hexagon(cx, cy, r, 30)
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).polygon(hp, fill=255)
    nut = linear(w * k, h * k, (250, 250, 250), (150, 150, 156), 55).convert("RGBA")
    big.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(big)
    for i in range(6):
        a, b = hp[i], hp[(i + 1) % 6]
        mid = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
        d.line([a, b], fill=(255, 255, 255, 230) if (-mid[0] - mid[1]) > 0 else (92, 92, 100, 230), width=int(1.6 * k))
    d.ellipse([cx - r * 0.66, cy - r * 0.66, cx + r * 0.66, cy + r * 0.66], outline=(110, 110, 118, 230), width=int(1.3 * k))
    d.ellipse([cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42], fill=(44, 42, 46, 255))
    sgn = 1 if minus else -1
    tip = (cx + sgn * r * 0.98, cy + r * 0.22)
    # shadow of the lever, then the lever: a dark shaft and a chrome ball at the tip
    sh2 = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh2).line([(cx + 1.5 * k, cy + 3 * k), (tip[0] + 1.5 * k, tip[1] + 3.2 * k)], fill=(0, 0, 0, 120), width=int(r * 0.34))
    big = Image.alpha_composite(big, sh2.filter(ImageFilter.GaussianBlur(1.6 * k)))
    d = ImageDraw.Draw(big)
    d.line([(cx, cy), tip], fill=(38, 36, 40, 255), width=int(r * 0.30))
    d.line([(cx, cy - r * 0.07), (tip[0], tip[1] - r * 0.07)], fill=(140, 140, 148, 235), width=int(max(2, r * 0.07)))
    br = r * 0.20
    ball = Image.new("RGBA", big.size, (0, 0, 0, 0))
    bm = Image.new("L", big.size, 0)
    ImageDraw.Draw(bm).ellipse([tip[0] - br, tip[1] - br, tip[0] + br, tip[1] + br], fill=255)
    ball.paste(linear(w * k, h * k, (255, 255, 255), (118, 118, 126), 55).convert("RGBA"), (0, 0), bm)
    big = Image.alpha_composite(big, ball)
    d = ImageDraw.Draw(big)
    d.ellipse([tip[0] - br, tip[1] - br, tip[0] + br, tip[1] + br], outline=(70, 70, 78, 255), width=int(1.2 * k))
    d.ellipse([tip[0] - br * 0.5, tip[1] - br * 0.6, tip[0] - br * 0.05, tip[1] - br * 0.15], fill=(255, 255, 255, 230))
    return downsample(big, w, h)
def pill_button(text, on, w, h, colour):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 38), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            ((30, 34, 12, 255)) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)


import numpy as np  # noqa: E402

_HB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "GreasyCratez-Handbook", "shared")
sys.path.insert(0, _HB)
from knob_indent_line import indent_line_strip  # noqa: E402  the engraved white pointer (house asset)

# ------------------------------------------------------------------------------------------------------------------
# Palette and layout
# ------------------------------------------------------------------------------------------------------------------
W, HT = 1280, 628
VALUE = OUT_TEXT
INK = (26, 26, 28)
CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)

# the deck: right of the pedal. Four Q-Link columns, four rows.
DX, DY, DW, DH = 748, 10, 524, 608
COL_X0, COL_PITCH = 762, 124                  # Q-Link frames 114 wide, 10 apart
CELL_W = 100
QPAD = 6
ROWS = (100, 212, 324, 452)
CELL_H = 110
KNOB = 56
NAME_Y, VAL_Y = 66, 78
VAL_W, VAL_H = 92, 22
KNOB_FR = 64
FACE_FR = 127
DECK_COLS = [("THE KNOBS", ["Feed", "Wet", "Dry", "Level"]),
             ("THE SWITCHES", ["Feed Pol", "Wet Pol", "Engage", "Noise"]),
             ("TRAY: DEVICE", ["Slot 1", "Slot 2", "Slot 3", "Loop Delay"]),
             ("TRAY: AMOUNT", ["Amount 1", "Amount 2", "Amount 3", "Loop Tone"])]
NAMES = {"Feed": "FEED", "Wet": "WET", "Dry": "DRY", "Level": "LEVEL", "Feed Pol": "FEED +/-", "Wet Pol": "WET +/-",
         "Engage": "ENGAGE", "Slot 1": "SLOT 1", "Slot 2": "SLOT 2", "Slot 3": "SLOT 3", "Loop Delay": "LOOP DELAY",
         "Amount 1": "AMOUNT 1", "Amount 2": "AMOUNT 2", "Amount 3": "AMOUNT 3", "Loop Tone": "LOOP TONE"}
STATE = {"Feed Pol": ("+", "-"), "Wet Pol": ("+", "-"), "Engage": ("ENGAGED", "BYPASSED")}


def col_x(c):
    return COL_X0 + c * COL_PITCH + QPAD + (COL_PITCH - 10 - 2 * QPAD - CELL_W) // 2


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


class Print:
    """Everything printed on the deck, drawn at 3x and reduced."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * PS, h * PS), (255, 255, 255, 0))
        self.d = ImageDraw.Draw(self.im)

    def text(self, xy, s, size, fill=OUT_TEXT, track=1.0, anchor="mm", path=FONT_SEMI, alpha=255):
        return tracked(self.d, (xy[0] * PS, xy[1] * PS), s, font(path, int(round(size * PS))), rgba(fill, alpha), track * PS, anchor) / PS

    def line(self, pts, width=2.0, fill=OUT_LINE, alpha=255):
        self.d.line([(x * PS, y * PS) for x, y in pts], fill=rgba(fill, alpha), width=max(1, int(round(width * PS))))

    def flat(self):
        return downsample(self.im, self.w, self.h)


def deck_panel(w, h, seed=9):
    """The deck: a dark olive enamel plate (the family's outboard colour) with a faint grain, a rolled edge that
    catches the light on its top, a double olive frame."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + 0.07 * (value_noise(w, h, 1, rng, sx=50.0) - 0.5) + 0.10 * (value_noise(w, h, 90, rng) - 0.5) - 0.16 * v
    top, bot = np.array(OUT_TOP, np.float32), np.array(OUT_BOT, np.float32)
    col = (top[None, None, :] * (1 - v[..., None]) + bot[None, None, :] * v[..., None]) * lum[..., None]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=255)
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18, outline=(120, 126, 92, 255), width=2)
    d.rounded_rectangle([2, 2, w - 3, h - 3], radius=16, outline=(20, 22, 10, 255), width=2)
    d.line([(20, 1), (w - 20, 1)], fill=(224, 230, 190, 200), width=1)                  # the lit top edge
    d.rounded_rectangle([10, 10, w - 11, h - 11], radius=12, outline=rgba(OUT_LINE, 150), width=2)
    d.rounded_rectangle([15, 15, w - 16, h - 16], radius=9, outline=rgba(OUT_LINE, 70), width=1)
    return im


def screw(size):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    im.alpha_composite(chrome(big, big * 0.46, c, c, (232, 232, 236), (96, 96, 104)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], outline=(40, 40, 44, 255), width=SS)
    for a in (35, 125):
        t = math.radians(a)
        d.line([(c - math.cos(t) * big * 0.30, c - math.sin(t) * big * 0.30), (c + math.cos(t) * big * 0.30, c + math.sin(t) * big * 0.30)],
               fill=(36, 36, 40, 255), width=int(big * 0.09))
    return downsample(im, size, size)


def value_slot(w, h):
    """The window a live value sits in: a recessed dark slot with an olive lower lip."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=5 * SS, fill=(9, 11, 4, 255), outline=rgba(OUT_LINE, 110), width=SS)
    d.line([(6 * SS, h * SS - 2 * SS), (w * SS - 6 * SS, h * SS - 2 * SS)], fill=rgba(OUT_LINE, 90), width=SS)
    d.line([(6 * SS, 2 * SS), (w * SS - 6 * SS, 2 * SS)], fill=(0, 0, 0, 200), width=SS * 2)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Live parts on the rendered pedal (positions from tools/chassis/anchors.json)
# ------------------------------------------------------------------------------------------------------------------
FACE_SIZE = {"Feed": 128, "Wet": 96, "Dry": 96}
FACE_LINE = {"Feed": dict(rho=(0.26, 0.80), width=0.10, depth=1.8), "Wet": dict(rho=(0.26, 0.78), width=0.105, depth=1.4),
             "Dry": dict(rho=(0.26, 0.78), width=0.105, depth=1.4)}


def face_origin(name):
    c = ANCH["knobs"][name]["c"]
    s = FACE_SIZE[name]
    return int(round(c[0] - s / 2.0)), int(round(c[1] - s / 2.0))


def face_pointer_strip(name, frames=FACE_FR, sweep=300.0):
    """The engraved white line on a rendered knob, drawn in the knob top's own plane (from the anchors), so it turns in the
    plate's perspective (house asset shared/knob_indent_line.py)."""
    a = ANCH["knobs"][name]
    c = np.array(a["c"])
    s = FACE_SIZE[name]
    ox, oy = face_origin(name)
    ex, ey = np.array(a["ex"]) - c, np.array(a["ey"]) - c
    return indent_line_strip(s, frames, (c[0] - ox, c[1] - oy), ex, ey, sweep=sweep, **FACE_LINE[name])


def toggle_patch(name, pos):
    """One rendered toggle position, feathered into the plate at its edges."""
    x0, y0, w, h = ANCH["toggles"][name]["patch"]
    im = Image.open(os.path.join(CHASSIS, "tog_%s_%d.png" % (name.lower(), pos))).convert("RGBA")
    if im.size != (w, h):
        sys.exit("make_skin: tog_%s_%d.png is %s, anchors.json says %s" % (name.lower(), pos, im.size, (w, h)))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    im.putalpha(Image.fromarray((np.clip((edge - 1.0) / 6.0, 0, 1) * 255).astype(np.uint8), "L"))
    return im


def meter_box():
    c, r = ANCH["led"]["c"], ANCH["led"]["r"]
    s = int(r * 7)
    return int(c[0]) - s // 2, int(c[1]) - s // 2, s, s


def meter_img(on):
    """The LED: lit while ENGAGE is on, an olive glow and a hot lens over the rendered dome. Dark: nothing is drawn, the
    plate's own unlit dome shows."""
    x0, y0, w, h = meter_box()
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if not on:
        return im
    c, r = ANCH["led"]["c"], ANCH["led"]["r"]
    cx, cy = (c[0] - x0) * SS, (c[1] - y0) * SS
    rr = r * SS
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - rr * 2.6, cy - rr * 2.6, cx + rr * 2.6, cy + rr * 2.6], fill=rgba(OLIVE, 105))
    gd.ellipse([cx - rr * 1.5, cy - rr * 1.5, cx + rr * 1.5, cy + rr * 1.5], fill=rgba((226, 240, 120), 120))
    big.alpha_composite(glow.filter(ImageFilter.GaussianBlur(rr * 0.8)))
    d = ImageDraw.Draw(big)
    lens = radial(int(rr * 2.4), (252, 255, 190), (170, 196, 60), centre=(0.46, 0.42), power=0.9)
    lm = Image.new("L", lens.size, 0)
    ImageDraw.Draw(lm).ellipse([lens.width / 2 - rr, lens.height / 2 - rr, lens.width / 2 + rr, lens.height / 2 + rr], fill=255)
    lens = lens.convert("RGBA")
    lens.putalpha(lm.point(lambda v_: int(v_ * 0.88)))
    big.alpha_composite(lens, (int(cx - lens.width / 2), int(cy - lens.height / 2)))
    d.ellipse([cx - rr * 0.62, cy - rr * 0.74, cx - rr * 0.08, cy - rr * 0.28], fill=(255, 255, 240, 170))
    return downsample(big, w, h)


def fs_box():
    f = ANCH["footswitch"]
    x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
    y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
    return x0, y0, x1 - x0, y1 - y0


# ------------------------------------------------------------------------------------------------------------------
# Deck cells
# ------------------------------------------------------------------------------------------------------------------
def switch_img(param, on):
    """A deck switch cell: the hardware seen from above, its state printed in a value window under the printed name."""
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    if param == "Engage":
        im.alpha_composite(stomp(56, pressed=on), ((CELL_W - 56) // 2, 2))
    else:
        t = toggle_img(CELL_W, 58, on)               # on = the second position, '-'
        im.alpha_composite(t, (0, -2))
    im.alpha_composite(value_slot(VAL_W, VAL_H), ((CELL_W - VAL_W) // 2, VAL_Y))
    p = Print(CELL_W, CELL_H)
    word = STATE[param][1 if on else 0]
    if param == "Engage":
        col = OLIVE if on else (150, 156, 120)
        word = "ENGAGED" if on else "BYPASSED"
    else:
        col = VALUE
    p.text((CELL_W / 2, VAL_Y + VAL_H / 2), word, 17, col, track=1.2)
    im.alpha_composite(p.flat())
    return im


def deck_layout():
    """Every deck widget: knobs, switches and the NOISE pill, with the Q-Link column they belong to (None = touch only)."""
    wg = []
    for c, (title, params) in enumerate(DECK_COLS):
        for r, p in enumerate(params):
            x, y = col_x(c), ROWS[r]
            touch_only = p in ("Level", "Noise")
            col = None if touch_only else c
            if p == "Noise":
                wg.append(dict(kind="pill", param=p, x=x + 2, y=y + 24, cw=96, ch=32, on="pill_noise_on.png", off="pill_noise_off.png",
                               text="NOISE FLOOR", col=None))
            elif p in STATE:
                wg.append(dict(kind="button", param=p, x=x, y=y, cw=CELL_W, ch=CELL_H, on="deck_%s_on.png" % p.lower().replace(" ", "_"),
                               off="deck_%s_off.png" % p.lower().replace(" ", "_"), col=col))
            else:
                wg.append(dict(kind="knob", param=p, x=x, y=y, cw=CELL_W, ch=CELL_H, kx=(CELL_W - KNOB) // 2, ky=2, size=KNOB,
                               strip="knob_deck.png", col=col))
    return wg


def face_widgets():
    wg = []
    for name in ("Feed", "Wet"):                                   # first: the patches sit under the knob pointers
        x0, y0, w, h = ANCH["toggles"][name]["patch"]
        wg.append(dict(kind="button", param=name + " Pol", x=x0, y=y0, cw=w, ch=h, on="tog_%s_on.png" % name.lower(),
                       off="tog_%s_off.png" % name.lower(), col=None))
    for p in ("Feed", "Wet", "Dry"):
        x, y = face_origin(p)
        s = FACE_SIZE[p]
        wg.append(dict(kind="face", param=p, x=x, y=y, cw=s, ch=s, strip="face_%s.png" % p.lower(), col=None))
    x, y, w, h = meter_box()
    wg.append(dict(kind="button", param="Engage", x=x, y=y, cw=w, ch=h, on="meter_on.png", off="meter_off.png", col=None))
    x, y, w, h = fs_box()
    wg.append(dict(kind="button", param="Engage", x=x, y=y, cw=w, ch=h, on="stomp_clear.png", off="stomp_clear.png", col=None))
    return wg


def qrects():
    """One frame per Q-Link bank, A to D, each around the cells of its column that the Q-Links reach (rows 1-3 for A and B)."""
    out = []
    for c in range(4):
        boxes = [(wd["x"], wd["y"], wd["cw"], wd["ch"]) for wd in deck_layout() if wd["col"] == c]
        l = min(b[0] for b in boxes) - QPAD
        t = min(b[1] for b in boxes) - QPAD
        r = max(b[0] + b[2] for b in boxes) + QPAD
        btm = max(b[1] + b[3] for b in boxes) + QPAD
        out.append("%d %d %d %d" % (l, t, r - l, btm - t))
    return out


# ------------------------------------------------------------------------------------------------------------------
# The page
# ------------------------------------------------------------------------------------------------------------------
def draw_page():
    plate = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if plate.size != (W, HT):
        sys.exit("make_skin: tools/chassis/pedal.png must be %dx%d" % (W, HT))
    im = plate.copy()
    panel = deck_panel(DW, DH)
    sh = Image.new("RGBA", (W, HT), (0, 0, 0, 0))
    sh.paste((0, 0, 0, 200), (DX - 4, DY + 8), panel.getchannel("A"))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    im.alpha_composite(panel, (DX, DY))
    sc = screw(14)
    for sx, sy in ((DX + 24, DY + 24), (DX + DW - 24, DY + 24), (DX + 24, DY + DH - 24), (DX + DW - 24, DY + DH - 24)):
        im.alpha_composite(sc, (sx - 7, sy - 7))
    p = Print(W, HT)
    p.text((COL_X0 + 18, 42), "BIPOLAR FEEDBACK", 25, OUT_TEXT, track=2.2, anchor="lm", path=FONT_HEAVY)
    p.text((COL_X0 + 4 * COL_PITCH - 24, 44), "Q-LINK COLUMNS", 14, OUT_LINE, track=1.8, anchor="rm", alpha=200)
    p.line([(COL_X0 + 10, 62), (COL_X0 + 4 * COL_PITCH - 24, 62)], width=1.2, alpha=110)
    for c, (title, _) in enumerate(DECK_COLS):
        p.text((col_x(c) + CELL_W / 2, 82), title, 14, OLIVE if c < 2 else (236, 190, 110), track=1.6, path=FONT_SEMI)
    for wd in deck_layout():
        if wd["kind"] == "pill":
            continue
        name_y = wd["y"] + NAME_Y
        if wd["kind"] == "knob":
            im.alpha_composite(value_slot(VAL_W, VAL_H), (wd["x"] + (CELL_W - VAL_W) // 2, wd["y"] + VAL_Y))
        p.text((wd["x"] + CELL_W / 2, name_y), NAMES[wd["param"]], 15, OUT_TEXT, track=1.4)
    p.text((DX + DW / 2, 588), "COLUMNS C + D ARE OURS: THE TRAY THE LOOP RUNS THROUGH, 1 > 2 > 3", 12, OUT_LINE, track=1.1,
           path=FONT_MED, alpha=190)
    im.alpha_composite(p.flat())
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def knob_cell_name(wd):
    return "deck_%s_%s" % (wd["strip"].split(".")[0], "menu" if wd["param"] in CHOICES else "knob")


def knob_cell_def(wd):
    w, h = wd["cw"], wd["ch"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], KNOB_FR), "%d %d %d %d" % (wd["kx"], wd["ky"], wd["size"], wd["size"]),
                      "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VALUE), 17.0), "%d %d %d %d" % ((w - VAL_W) // 2, VAL_Y - 1, VAL_W, VAL_H),
                      "No", "Show", "Always")]
    overlay = "menu overlay" if wd["param"] in CHOICES else "knob overlay"
    return component_definition(acts(overlay), children, "00000000")


def face_def(wd):
    """A live knob on the pedal itself: the pointer film strip only (its value shows on the deck)."""
    w, h = wd["cw"], wd["ch"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], FACE_FR), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    overlay = "menu overlay" if wd["param"] in CHOICES else "knob overlay"
    return component_definition(acts(overlay), children, "00000000")


def cell_name(wd):
    return "face_%s" % wd["strip"].split(".")[0] if wd["kind"] == "face" else knob_cell_name(wd)


def children_for(widgets, cell_defs):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        bounds = "%d %d %d %d" % (wd["x"], wd["y"], wd["cw"], wd["ch"])
        if wd["kind"] in ("button", "pill"):
            tag = "pedal" if wd["on"].startswith(("tog_", "meter", "stomp")) else "deck"
            ch.append(entry("%s %s" % (p, tag), "Button", button_data(wd["on"], wd["off"], 1, 1), bounds, "No", "Hide", "Always", remap=remap))
        else:
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = knob_cell_def(wd) if wd["kind"] == "knob" else face_def(wd)
            ch.append(entry(p + (" pedal" if wd["kind"] == "face" else ""), name, obj(("version", 1), ("handleName", "Data")),
                            bounds, "Yes", "Hide", "Always", remap=remap))
    return ch


def build_tui():
    cell_defs = {}
    bgc = "ff1c1816"
    ch = children_for(face_widgets() + deck_layout(), cell_defs)
    defs = list(cell_defs.items())
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, bgc, bg_image="bg_pedal.png")),
                ("qlinkBoundsData", qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    for n in SIGNS:
        replacements.append(obj(("key", H(n)), ("value", ["+", "-"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    # bank 1 = the three knobs, bank 2 = the rest of the pedal (its switches), then the tray (user's order, 2026-12-09)
    face = [["Feed", "Wet", "Dry", None], ["Feed Pol", "Wet Pol", "Engage", None],
            ["Slot 1", "Slot 2", "Slot 3", "Loop Delay"], ["Amount 1", "Amount 2", "Amount 3", "Loop Tone"]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    # Program mode: the same banks as the face; the two touch-only controls take the free fourth knobs
    prog = qmap([["Feed", "Wet", "Dry", "Level"], ["Feed Pol", "Wet Pol", "Engage", "Noise"],
                 ["Slot 1", "Slot 2", "Slot 3", "Loop Delay"], ["Amount 1", "Amount 2", "Amount 3", "Loop Tone"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Feed": 64, "Wet": 64, "Dry": 64, "Feed Pol": 0, "Wet Pol": 0, "Engage": 1, "Slot 1": 1, "Amount 1": 50,
        "Slot 2": 2, "Amount 2": 50, "Slot 3": 3, "Amount 3": 60, "Loop Delay": 60, "Loop Tone": 64, "Noise": 1}
DEMO_TEXT = {"Level": "+0.0 dB", "Feed": "50 %", "Wet": "-7.7 dB", "Dry": "-7.7 dB", "Slot 1": "Fuzz", "Amount 1": "22 dB",
             "Slot 2": "Phaser", "Amount 2": "1.0 Hz", "Slot 3": "Reverb", "Amount 3": "47 %", "Loop Delay": "6.0 ms",
             "Loop Tone": "Flat"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS or p in SIGNS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, rects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "face":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * (FACE_FR - 1))), FACE_FR), (wd["x"], wd["y"]))
        elif k == "knob":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * (KNOB_FR - 1))), KNOB_FR), (wd["x"] + wd["kx"], wd["y"] + wd["ky"]))
            txt = DEMO_TEXT.get(p, str(DEMO.get(p, "")))
            tracked(d, (wd["x"] + wd["cw"] / 2.0, wd["y"] + VAL_Y + VAL_H / 2.0), txt, vf, rgba(VALUE), track=0.4)
        else:
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
    for q in (rects or ()):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for p in ("Feed", "Wet", "Dry"):
        save("face_%s.png" % p.lower(), face_pointer_strip(p))
    for name in ("Feed", "Wet"):
        save("tog_%s_off.png" % name.lower(), toggle_patch(name, 0))
        save("tog_%s_on.png" % name.lower(), toggle_patch(name, 1))
    save("meter_on.png", meter_img(True))
    save("meter_off.png", meter_img(False))
    x, y, w, h = fs_box()
    save("stomp_clear.png", Image.new("RGBA", (w, h), (0, 0, 0, 0)))
    save("knob_deck.png", knob_strip(KNOB, KNOB_FR, skirt=0.40, tip=1.22, line_col=OLIVE, white_line=True))
    for p in STATE:
        save("deck_%s_on.png" % p.lower().replace(" ", "_"), switch_img(p, True))
        save("deck_%s_off.png" % p.lower().replace(" ", "_"), switch_img(p, False))
    save("pill_noise_on.png", pill_button("NOISE FLOOR", True, 96, 32, OUT_LINE))
    save("pill_noise_off.png", pill_button("NOISE FLOOR", False, 96, 32, OUT_LINE))

    bg_pedal = draw_page()
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui()) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        wg = face_widgets() + deck_layout()
        render_preview(bg_pedal, wg, assets, qrects()).convert("RGB").save(os.path.join(a.preview, "Bipolar Feedback - PEDAL.png"))
        render_preview(bg_pedal, wg, assets, None).convert("RGB").save(os.path.join(a.preview, "Bipolar Feedback - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Bipolar Feedback - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
