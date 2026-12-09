#!/usr/bin/env python3
"""Bipolar Feedback skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page is the pedal laid out as it sits on the floor (a landscape box, like the photo): stone-washed aluminium,
a large black FEED knob and two medium WET / DRY knobs with pointed tips, the two mini toggles with "+" and "-"
stamped beside them, a domed LED, a chrome footswitch, a row of jacks on the top edge, hand-stamped capitals. No brand,
logo or product name of the real pedal anywhere: our name, GreasyCratez and a model code of our own sit where theirs
would. Things the pedal does not have (the tray of three loop devices, the loop delay and tone, the noise floor, the
output level) go on an outboard panel on the right, labelled as ours.

Two tabs (function keys):
  PEDAL   Q-Link bank A = the three knobs (FEED, WET, DRY), bank B = the switches (FEED +/-, WET +/-, the footswitch),
          outboard strips C (SLOT 1-3 device pick, LOOP DELAY) and D (AMOUNT 1-3, LOOP TONE). Each bank is one Q-Link
          column of the hardware, read top to bottom (the user's order, 2026-12-09: the knobs first, the rest on the
          next bank). On the face A is the knob row and B the block under it. FEED's value sits beside its stamp, not
          under it: under it, it hung lower than the top of the WET toggle and no frame could hold the three knobs.
          LEVEL and NOISE are touch only.
  BENT    the circuit-bent loop board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link
          columns: Coil, Gnaw, Hiss, Skin | Shed, Twist, Route, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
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


# ------------------------------------------------------------------------------------------------------------------
# Palette: stone-washed aluminium, black knobs, stamped black print; olive as the one accent
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (165, 165, 167)
BODY_LO = (148, 149, 151)
PRINT = (26, 26, 28)
PRINT_SOFT = (70, 71, 72)
OLIVE = (196, 214, 92)        # the LED, the outboard panel's lines
OLIVE_DEEP = (118, 134, 44)
OUT_TOP, OUT_BOT = (40, 44, 22), (22, 25, 12)
OUT_LINE = (196, 208, 112)
OUT_TEXT = (244, 247, 228)
BG_TOP, BG_BOT = (30, 33, 20), (13, 15, 8)
W, HT = 1280, 628
SS = 4

# the face: a landscape box with the photo's proportions (622 x 483 in the photo = 1.288)
PED_X, PED_Y, PED_H = 10, 34, 584
PED_W = int(round(PED_H * 622 / 483))        # 752
FOUT_X = 794                                  # the outboard panel
OUT_X, OUT_W = FOUT_X, W - FOUT_X - 10


def bx(fx):
    return int(round(PED_X + fx * PED_W))


def by(fy):
    return int(round(PED_Y + fy * PED_H))


# control positions as fractions of the box (measured on the photo)
FEED_C, FEED_SZ = (bx(0.188), by(0.262)), 240          # the large knob: skirt dia 0.217 of the width
WET_C, WET_SZ = (bx(0.511), by(0.250)), 160
DRY_C, DRY_SZ = (bx(0.794), by(0.246)), 160
SKIRT = 0.343
FEED_TOG = (bx(0.186), by(0.572))
WET_TOG = (bx(0.511), by(0.534))
TOG_W, TOG_H = 124, 62
TOG_TOP, TOG_R = 29, 27.72                     # the nut's centre from the top of the image, and its radius: the image
                                               # is cut close above the nut, so bank A's frame can pass over it
LED_C, LED = (bx(0.598), by(0.789)), 54
FS_C, FS = (bx(0.849), by(0.806)), 112
JACK_X = (0.166, 0.309, 0.494, 0.670, 0.844)
KNOB_FR = 64                                   # film-strip frames (big and medium knobs)
OB_FR = 48
VAL_H = 22

# outboard panel
CX_C, CX_D = 914, 1094
OB_KNOB = 52
OB_CY = (112, 208, 304, 400, 510)
OB_NAME_DY = 10
OB_PILL = 20
OB_PW = 112
NOISE_BOX = (CX_D - 62, OB_CY[4] - 19, 124, 38)
PILL_MID = 26                                  # WET / DRY: the value pill under the stamped name
FEED_LAB_Y = by(0.451)                         # the stamped FEED
FEED_PW = 72
PILL_FEED = FEED_LAB_Y - VAL_H // 2 - (FEED_C[1] + FEED_SZ // 2)     # FEED's value on the line of its stamp (negative: inside the knob box)
FEED_PDX = 110                                 # ... to the right of it: the pill starts 16 px right of where the pointer tip
                                               # lands at full turn (150 degrees, 1.42 x the skirt: x 209, y 288)
SPLIT_Y = WET_TOG[1] - TOG_TOP - 4             # bank B (switches) starts here; bank A (knobs) ends one row lower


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





def label_button(text, on, w, h, colours, size=15):
    """A printed legend that lights up when its position is selected (touch to select)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fg, hi_bg = colours
    fnt = font(FONT_SEMI, size)
    d = ImageDraw.Draw(im)
    if on:
        d.rounded_rectangle([1, 1, w - 2, h - 2], radius=min(w, h) // 2 - 1, fill=rgba(hi_bg, 235))
        col = (255, 255, 255, 255)
    else:
        col = rgba(fg, 255)
    tracked(d, (w / 2, h / 2), text, fnt, col, track=1.2)
    return im


def round_button(size, label, on, colour, ring=HID_LINE, off_fill=(22, 32, 48), off_text=None):
    """Hidden-panel buttons (RAMP, EXP)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else rgba(off_fill),
              outline=rgba(ring), width=int(SS * 2.5))
    fnt = font(FONT_SEMI, int(big * 0.19))
    tracked(d, (c, c), label, fnt, (14, 24, 40, 255) if on else rgba(off_text or ring), track=SS)
    return downsample(im, size, size)


def pill_button(text, on, w, h, colour):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 70), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            ((255, 255, 255, 255) if sum(colour) < 500 else (44, 40, 38, 255)) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)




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


def knob_geom(size, pill_dy, pw, pdx=0):
    """Cell of a knob and its value readout, relative to the knob's centre x and the top of its box:
    (left, width, height, knob x in the cell, value x in the cell, value y in the cell). The value is centred under the
    knob unless pdx moves it sideways; pill_dy < 0 lifts it into the knob's own box (FEED)."""
    base = size if size > 100 else max(size + 60, 124)
    left = min(-(base // 2), pdx - pw // 2)
    right = max(base - base // 2, pdx - pw // 2 + pw)
    return left, right - left, max(size, size + pill_dy + VAL_H), -(size // 2) - left, pdx - pw // 2 - left, size + pill_dy


def wd_geom(wd):
    return knob_geom(wd["size"], wd["pill"], wd["pw"], wd.get("pdx", 0))


def knob_cell_def(strip, size, vcol, pill_dy, pw, frames, pdx=0):
    """Knob + value readout in one cell (the printed name is in the background)."""
    _, w, h, kx, px, py = knob_geom(size, pill_dy, pw, pdx)
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 21.0), "%d %d %d %d" % (px, py - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("menu overlay"), children, "00000000")


cell_defs_size = {}


def cell_name(wd):
    return ("knob_%s_%d_%d_%d" % (wd["strip"].split(".")[0], wd["size"], abs(wd["pill"]), wd["pw"])
            + ("_x%d" % wd["pdx"] if wd.get("pdx") else "") + ("_dark" if wd["vcol"] == OUT_TEXT else ""))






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


def led_strip(size, colours):
    """The dome LED: a chrome bezel and a lens with fine concentric grooves per frame (None = unlit, pale)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([c - big * 0.40, c - big * 0.35, c + big * 0.44, c + big * 0.48], fill=(0, 0, 0, 120))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.025)))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.49, c - big * 0.49, c + big * 0.49, c + big * 0.49], fill=rgba(col, 120))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.09)))
        im = Image.alpha_composite(im, chrome(big, big * 0.385, c, c, (248, 248, 250), (110, 110, 118)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.385, c - big * 0.385, c + big * 0.385, c + big * 0.385], outline=(70, 70, 78, 255), width=int(SS * 1.4))
        lens_r = big * 0.31
        lens_c = col if col else (214, 218, 208)
        lens = radial(big, mix(lens_c, (255, 255, 255), 0.35 if col else 0.2), mix(lens_c, (40, 44, 30), 0.35), centre=(0.44, 0.40), power=0.9)
        im.paste(lens, (0, 0), circle_mask(big, lens_r, c, c))
        d = ImageDraw.Draw(im)
        for k in range(1, 7):                                   # the concentric grooves of the dome
            rr = lens_r * k / 7.0
            d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(40, 48, 20, 90) if col else (90, 94, 84, 120), width=max(1, int(SS * 0.7)))
        d.ellipse([c - lens_r, c - lens_r, c + lens_r, c + lens_r], outline=(90, 96, 80, 255), width=int(SS * 1.1))
        d.ellipse([c - lens_r * 0.7, c - lens_r * 0.82, c - lens_r * 0.1, c - lens_r * 0.34], fill=(255, 255, 255, 160))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pill_button(text, on, w, h, colour):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 38), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            ((30, 34, 12, 255)) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)


def jacks(im):
    """The five jacks on the top edge (9V, RTN, SND, OUT, IN, as the photo): a black DC barrel and four chrome 1/4"
    sockets seen from the side (threaded barrel, ring, hex nut), drawn before the box so its edge covers their feet."""
    k = 3
    for i, fx in enumerate(JACK_X):
        cx = bx(fx)
        w, h = (80, 36) if i == 0 else (88, 40)
        lay = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if i == 0:
            d.rounded_rectangle([5 * k, 8 * k, (w - 5) * k, (h - 1) * k], radius=9 * k, fill=(22, 22, 24, 255))
            d.rounded_rectangle([5 * k, 8 * k, (w - 5) * k, 15 * k], radius=5 * k, fill=(84, 84, 90, 255))
            d.ellipse([w * k / 2 - 13 * k, 9 * k, w * k / 2 + 13 * k, 23 * k], fill=(6, 6, 7, 255), outline=(150, 150, 156, 255), width=k)
        else:
            # hex nut seen edge-on: three facets of different light
            nx0, nx1, ny0, ny1 = 4 * k, (w - 4) * k, 16 * k, (h - 1) * k
            facets = ((0.0, 0.22, (150, 150, 158), (96, 96, 104)), (0.22, 0.78, (252, 252, 252), (170, 170, 178)), (0.78, 1.0, (130, 130, 138), (84, 84, 92)))
            for f0, f1, c0, c1 in facets:
                x0, x1 = nx0 + (nx1 - nx0) * f0, nx0 + (nx1 - nx0) * f1
                g = linear(int(x1 - x0) + 1, ny1 - ny0, c0, c1, 90).convert("RGBA")
                lay.paste(g, (int(x0), ny0))
            d = ImageDraw.Draw(lay)
            d.rectangle([nx0, ny0, nx1, ny1], outline=(70, 70, 78, 255), width=k)
            for f in (0.22, 0.78):
                xx = nx0 + (nx1 - nx0) * f
                d.line([(xx, ny0), (xx, ny1)], fill=(60, 60, 68, 220), width=k)
            # the washer and the threaded barrel above it
            d.rounded_rectangle([(w * 0.26) * k, 11 * k, (w * 0.74) * k, 17 * k], radius=2 * k, fill=(214, 214, 220, 255), outline=(80, 80, 88, 255), width=k)
            for t in range(6):
                xx = (w * 0.34 + t * w * 0.064) * k
                d.line([(xx, 4 * k), (xx + 2 * k, 11 * k)], fill=(100, 100, 108, 200), width=k)
            d.rounded_rectangle([(w * 0.32) * k, 3 * k, (w * 0.68) * k, 12 * k], radius=2 * k, outline=(90, 90, 98, 255), width=k)
        im.alpha_composite(downsample(lay, w, h), (cx - w // 2, PED_Y - h + 14))


def rounded_box(im, x0, y0, w, h, top, bot, outline, radius=26, shadow=True, grain=False):
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 130))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    body = linear(w, h, top, bot, 90).convert("RGBA")
    if grain:
        body = stone_wash(body)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 220), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 60), width=1)


def stone_wash(img, seed=11):
    """A stone-washed aluminium finish: a fine mottled grain at three scales, very low contrast."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = img.size
    base = np.asarray(img.convert("RGB"), dtype=np.float32)
    acc = np.zeros((h, w), dtype=np.float32)
    for radius, amp in ((0.8, 3.4), (2.5, 3.2), (9.0, 2.6)):
        n = Image.fromarray(np.clip(rng.normal(128, 50, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius))
        a = np.asarray(n, dtype=np.float32)
        acc += amp * (a - a.mean()) / (a.std() + 1e-6)
    # short brushed flecks
    fl = np.zeros((h, w), dtype=np.float32)
    for _ in range(int(w * h / 260)):
        x, y, ln = int(rng.integers(0, w)), int(rng.integers(0, h)), int(rng.integers(3, 9))
        fl[y, x:x + ln] += float(rng.choice((-3.0, 3.0)))
    out = base + (acc + fl)[:, :, None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def stamped(d, xy, text, fnt, fill, seed, track=2.0, anchor="mm", ghost=True):
    """Hand-stamped capitals: each letter a little off the baseline and the spacing, as if struck one at a time."""
    rnd = random.Random(seed)
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y0 = xy[1] - (asc + desc) / 2 + desc * 0.35
    for ch, w_ in zip(text, widths):
        dx, dy = rnd.uniform(-1.4, 1.4), rnd.uniform(-1.9, 1.9)
        if ghost:
            d.text((x + dx + 1, y0 + dy + 1), ch, font=fnt, fill=(255, 255, 255, 80))      # the lit edge of the stamp
        d.text((x + dx, y0 + dy), ch, font=fnt, fill=rgba(fill, int(rnd.uniform(215, 255))))
        x += w_ + track + rnd.uniform(-0.8, 1.2)


def draw_pedal(im):
    jacks(im)
    rounded_box(im, PED_X, PED_Y, PED_W, PED_H, BODY_HI, BODY_LO, (96, 98, 100), radius=12, grain=True)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([PED_X + 1, PED_Y + PED_H - 9, PED_X + PED_W - 2, PED_Y + PED_H - 1], radius=6, outline=None, fill=(40, 40, 44, 70))
    lab = font(FONT_SEMI, 27)
    stamped(d, (FEED_C[0] + 2, FEED_LAB_Y), "FEED", lab, PRINT, seed=101, track=5.0)
    stamped(d, (WET_C[0] + 2, by(0.406)), "WET", lab, PRINT, seed=102, track=5.0)
    stamped(d, (DRY_C[0] + 2, by(0.393)), "DRY", lab, PRINT, seed=103, track=5.0)
    # the + and - stamped either side of each toggle
    for tx, ty, seed in ((FEED_TOG[0], FEED_TOG[1], 110), (WET_TOG[0], WET_TOG[1], 120)):
        rnd = random.Random(seed + 1)
        px_, py_ = tx - 54, ty + rnd.uniform(-1, 1)
        d.rounded_rectangle([px_ - 11 + 1, py_ - 2 + 1, px_ + 11 + 1, py_ + 2.5 + 1], radius=1.2, fill=(255, 255, 255, 80))
        d.rounded_rectangle([px_ - 2.5 + 1, py_ - 11 + 1, px_ + 2 + 1, py_ + 11 + 1], radius=1.2, fill=(255, 255, 255, 80))
        d.rounded_rectangle([px_ - 11, py_ - 2, px_ + 11, py_ + 2.5], radius=1.2, fill=rgba(PRINT, 238))
        d.rounded_rectangle([px_ - 2.5, py_ - 11, px_ + 2, py_ + 11], radius=1.2, fill=rgba(PRINT, 238))
        x0, x1, yy = tx + 46, tx + 68, ty + rnd.uniform(-1, 1)
        d.rounded_rectangle([x0 + 1, yy - 2 + 1, x1 + 1, yy + 2.5 + 1], radius=1.2, fill=(255, 255, 255, 80))
        d.rounded_rectangle([x0, yy - 2, x1, yy + 2.5], radius=1.2, fill=rgba(PRINT, 238))
    # bottom left: our maker line (and our name small above it); bottom right: the model code
    # (our name sits on the same line, between the two: above the maker line it ran under the left edge of bank B's frame)
    x_l, x_r, big_f = bx(0.036), bx(0.905), font(FONT_SEMI, 26)
    stamped(d, (x_l + 0.0, by(0.952)), "GREASYCRATEZ", big_f, PRINT, seed=3, track=4.2, anchor="lm")
    stamped(d, (x_r, by(0.952)), "BPFB 1209", big_f, PRINT, seed=9, track=4.2, anchor="rm")
    mid = (x_l + text_width("GREASYCRATEZ", big_f, 4.2) + x_r - text_width("BPFB 1209", big_f, 4.2)) / 2
    stamped(d, (mid, by(0.952) + 2), "BIPOLAR FEEDBACK", font(FONT_SEMI, 19), PRINT_SOFT, seed=5, track=4.4)


def draw_outboard(im, active=False):
    rounded_box(im, OUT_X, PED_Y - 20, OUT_W, PED_H + 20 - 6, OUT_TOP, OUT_BOT, OUT_LINE, radius=22)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (OUT_X + 20, 49), "OURS: THE TRAY", font(FONT_SEMI, 19), rgba(OUT_LINE), track=4, anchor="lm")
    tracked(d, (OUT_X + 20, 71), "what the real box sends out to", font(FONT_MED, 14), rgba(OUT_LINE, 180), track=1.0, anchor="lm")
    d.line([(OUT_X + 20, 80), (OUT_X + OUT_W - 20, 80)], fill=rgba(OUT_LINE, 80), width=1)
    lab = font(FONT_SEMI, 17)
    names = (("SLOT 1", "AMOUNT 1"), ("SLOT 2", "AMOUNT 2"), ("SLOT 3", "AMOUNT 3"), ("LOOP DELAY", "LOOP TONE"), ("LEVEL", ""))
    for r, cy in enumerate(OB_CY):
        ny = cy + OB_KNOB // 2 + OB_NAME_DY
        tracked(d, (CX_C, ny), names[r][0], lab, rgba(OUT_TEXT), track=2)
        if names[r][1]:
            tracked(d, (CX_D, ny), names[r][1], lab, rgba(OUT_TEXT), track=2)
    # the chain: numbered dots down the left edge, joined by a line
    gx = OUT_X + 24
    d.line([(gx, OB_CY[0]), (gx, OB_CY[2] + 22)], fill=rgba(OUT_LINE, 120), width=2)
    for r in range(3):
        d.ellipse([gx - 13, OB_CY[r] - 13, gx + 13, OB_CY[r] + 13], fill=rgba(OUT_TOP), outline=rgba(OUT_LINE), width=2)
        tracked(d, (gx, OB_CY[r]), str(r + 1), font(FONT_SEMI, 17), rgba(OUT_TEXT), track=0)
    d.polygon([(gx - 7, OB_CY[2] + 26), (gx + 7, OB_CY[2] + 26), (gx, OB_CY[2] + 38)], fill=rgba(OUT_LINE, 160))
    tracked(d, (gx, OB_CY[3]), "LOOP", font(FONT_MED, 12), rgba(OUT_LINE, 190), track=1)
    tracked(d, (gx, OB_CY[4]), "OUT", font(FONT_MED, 12), rgba(OUT_LINE, 190), track=1)
    d.line([(OUT_X + 50, OB_CY[3] + 86), (OUT_X + OUT_W - 20, OB_CY[3] + 86)], fill=rgba(OUT_LINE, 60), width=1)
    tracked(d, (OUT_X + OUT_W / 2, 596), "1 > 2 > 3 IS THE CHAIN THE LOOP RUNS THROUGH", font(FONT_MED, 12), rgba(OUT_LINE, 170), track=1.2)


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_pedal(im)
    draw_outboard(im)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def pedal_widgets():
    wg = []
    # bank A: the three knobs. Bank B: the switches under them (the two +/- toggles, the footswitch).
    wg.append(dict(kind="knob", param="Feed", cx=FEED_C[0], cy=FEED_C[1], size=FEED_SZ, strip="knob_feed.png", frames=KNOB_FR, pill=PILL_FEED,
                   pw=FEED_PW, pdx=FEED_PDX, vcol=PRINT, col="A"))
    wg.append(dict(kind="toggle", param="Feed Pol", cx=FEED_TOG[0], cy=FEED_TOG[1], w=TOG_W, h=TOG_H, img="tog_feed", col="B"))
    wg.append(dict(kind="knob", param="Wet", cx=WET_C[0], cy=WET_C[1], size=WET_SZ, strip="knob_mid.png", frames=KNOB_FR, pill=PILL_MID,
                   pw=108, vcol=PRINT, col="A"))
    wg.append(dict(kind="toggle", param="Wet Pol", cx=WET_TOG[0], cy=WET_TOG[1], w=TOG_W, h=TOG_H, img="tog_wet", col="B"))
    wg.append(dict(kind="knob", param="Dry", cx=DRY_C[0], cy=DRY_C[1], size=DRY_SZ, strip="knob_mid.png", frames=KNOB_FR, pill=PILL_MID,
                   pw=108, vcol=PRINT, col="A"))
    wg.append(dict(kind="led", param="Engage", cx=LED_C[0], cy=LED_C[1], size=LED, strip="led_dome.png", frames=2, col=""))
    wg.append(dict(kind="stomp", param="Engage", cx=FS_C[0], cy=FS_C[1], size=FS, col="B"))
    for r, (pt_, pa_) in enumerate((("Slot 1", "Amount 1"), ("Slot 2", "Amount 2"), ("Slot 3", "Amount 3"), ("Loop Delay", "Loop Tone"))):
        wg.append(dict(kind="knob", param=pt_, cx=CX_C, cy=OB_CY[r], size=OB_KNOB, strip="knob_ob.png", frames=OB_FR,
                       pill=OB_PILL, pw=OB_PW, vcol=OUT_TEXT, col="C"))
        wg.append(dict(kind="knob", param=pa_, cx=CX_D, cy=OB_CY[r], size=OB_KNOB, strip="knob_ob.png", frames=OB_FR,
                       pill=OB_PILL, pw=OB_PW, vcol=OUT_TEXT, col="D"))
    wg.append(dict(kind="knob", param="Level", cx=CX_C, cy=OB_CY[4], size=OB_KNOB, strip="knob_ob.png", frames=OB_FR, pill=OB_PILL,
                   pw=OB_PW, vcol=OUT_TEXT, col=""))
    wg.append(dict(kind="pill", param="Noise", idx=1, n=1, x=NOISE_BOX[0], y=NOISE_BOX[1], w=NOISE_BOX[2], h=NOISE_BOX[3], img="pill_noise",
                   text="NOISE FLOOR", col=""))
    return wg


def build_tui(widgets, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff1c1816"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = cell_name(wd)
            cw, chh = cell_defs_size[name]
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] + wd_geom(wd)[0], wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k == "pill":
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "toggle":
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - wd["w"] // 2, wd["cy"] - TOG_TOP, wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff1c1816", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff1c1816", bg_image="bg_bent.png")),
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


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        left, cw, chh = wd_geom(wd)[:3]
        return wd["cx"] + left, wd["cy"] - wd["size"] // 2, cw, chh
    if k in ("stomp", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    if k == "toggle":
        return wd["cx"] - wd["w"] // 2, wd["cy"] - TOG_TOP, wd["w"], wd["h"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_box(col, gap=8):
    boxes = [widget_box(wd) for wd in pedal_widgets() if wd.get("col") == col]
    return [min(b[0] for b in boxes) - gap, min(b[1] for b in boxes) - gap,
            max(b[0] + b[2] for b in boxes) + gap, max(b[1] + b[3] for b in boxes) + gap]


def pedal_qrects():
    """One frame per Q-Link bank. A (the knob row) and B (the switches under it) meet in the 8 rows between the
    stamped FEED and the top of the WET toggle's nut (the photo fixes both), so their edges share that strip instead
    of leaving a gap; the MPC only ever draws the active bank's frame. B's left edge stands off a little more, clear
    of the stamped "+". C and D are the outboard columns."""
    a, b, c, d = (column_box(k) for k in "ABCD")
    if a[3] - 8 > SPLIT_Y - 3:
        sys.exit("make_skin: the knob row (to y %d) does not clear the switch row (from y %d)" % (a[3] - 8, SPLIT_Y))
    a[3] = SPLIT_Y + 1
    b[1] = SPLIT_Y
    b[0] -= 6
    return ["%d %d %d %d" % (r[0], r[1], r[2] - r[0], r[3] - r[1]) for r in (a, b, c, d)]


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


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"] + wd.get("pdx", 0), py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "pill":
            on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "toggle":
            on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["cx"] - wd["w"] // 2, wd["cy"] - TOG_TOP))
        elif k == "stomp":
            s = wd["size"]
            im.alpha_composite(assets["stomp_on.png" if norm_of(p) >= 0.5 else "stomp_off.png"], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    for q in (qrects or []):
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

    save("knob_feed.png", knob_strip(FEED_SZ, KNOB_FR, white_line=True))
    save("knob_mid.png", knob_strip(WET_SZ, KNOB_FR))
    save("knob_ob.png", knob_strip(OB_KNOB, OB_FR, skirt=0.40, tip=1.22, line_col=OLIVE, white_line=True))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_dome.png", led_strip(LED, [None, OLIVE]))
    for nm in ("tog_feed", "tog_wet"):
        save(nm + "_off.png", toggle_img(TOG_W, TOG_H, False))
        save(nm + "_on.png", toggle_img(TOG_W, TOG_H, True))
    for wd in pedal_widgets():
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"], OUT_LINE))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], OUT_LINE))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal = draw_pedal_tab()
    # Value pills are printed into the background (an Image widget under the value label was not drawn on the MPC)
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            dark = wd["vcol"] == OUT_TEXT
            pill = pill_img(wd["pw"], (255, 255, 255, 26) if dark else (255, 255, 255, 75))
            bg_pedal.alpha_composite(pill, (wd["cx"] + wd.get("pdx", 0) - wd["pw"] // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"], wd["frames"], wd.get("pdx", 0))
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
    tui = build_tui(pedal_widgets(), cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Bipolar Feedback - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Bipolar Feedback - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Bipolar Feedback - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
