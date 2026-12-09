"""bent_spec.py - Bipolar Feedback's BENT page: the loop board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on this board).

The board: a JFET input / return preamp pair, a tray multiplexer (U3), a 4-bit converter (U1) that was never meant to be
in the loop, a limiter / output amp (U4) with a bias trimpot, a vactrol gate (VTL1), a loop-time pot (RV1), the SND / RTN
jack pads, a balance pot between the two sides. The bends:
  COIL     a pot spliced into the loop's timing line           -> the loop time wobbles
  GNAW     a lead clipped onto the 4-bit converter's pins      -> the fed-back signal is bit-crushed
  HISS     body contacts on the RTN jack pad                   -> a dirty jack: a noise floor inside the loop (drones start)
  SKIN     a trimpot on the limiter's bias pin                 -> lopsided clipping, even harmonics
  SHED     hot glue and a loose lead round the vactrol gate    -> the return drops out at random
  TWIST    a croc lead from one side's output to the other's   -> each side feeds the other
  ROUTE    three jumpers on the tray multiplexer               -> Stock / Reverse (slot 3 first) / Pair (slots 2 and 3 in parallel)
  BEND     the toggle that switches all of it in (down = the stock pedal)
Olive solder mask, an ouroboros (a snake eating its own tail) in the copper, REV GC-53.

Q-Links in COLUMNS (the house direction): left column (bank 1) Coil, Gnaw, Hiss, Skin; right column (bank 2)
Shed, Twist, Route, BEND. The two-column layout is registered here at import (the Lost Hertz way), so bent_board.py stays
identical to MoodRing's master. The olive mask and the ouroboros are registered here too.
"""

import math

import bent_board as bb

# ---- Bipolar Feedback's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("olive", dict(sub=(30, 34, 12), pour=(100, 114, 44), hi=(120, 134, 58), hi2=(158, 174, 86),
                                  hatch=(148, 166, 78), panel=(20, 24, 8), line=(240, 244, 220),
                                  dim=(222, 230, 192), edge=(24, 28, 8), bevel=(128, 144, 64)))

_mascot_mask = bb.mascot_mask


def _ouroboros_mask(kind, x, y, s=1.0):
    """A snake in a ring, swallowing its own tail: thick head at the upper right, the tail tapering into its mouth."""
    if kind != "ouroboros":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []
    cx, cy, R = 130.0, 130.0, 92.0

    def T(px, py):
        return (x + px * s, y + py * s)

    def circ(px, py, r, fill=255):
        ax, ay = T(px, py)
        bb._ell(d, ax, ay, r * s, r * s, fill)

    def at(deg, rad=R):
        a = math.radians(deg)
        return cx + rad * math.cos(a), cy + rad * math.sin(a)

    n = 150
    for i in range(n + 1):                       # the body: a ring that thins from the neck to the tail tip
        u = i / n
        px, py = at(-48 + 316 * u)
        circ(px, py, 10.5 - 8.5 * u ** 1.3)
    hx, hy = at(-52)                             # the head and snout, mouth towards the tail
    circ(hx, hy, 25.0)
    sx, sy = at(-72, R + 1)
    circ(sx, sy, 18.0)
    px_, py_ = at(-86, R + 3)
    circ(px_, py_, 9.0)
    ex, ey = at(-44, R + 6)
    circ(ex, ey, 5.5, 0)                         # an eye, cut out
    mx, my = at(-79, R + 4)
    circ(mx, my, 2.2, 0)                         # the tail tip going in
    for k in range(1, 24):                       # belly scales, cut out as small notches along the inside of the ring
        ux, uy = at(-48 + 322 * k / 24.0, R - 9 + 5 * (k / 24.0))
        circ(ux, uy, 1.6, 0)
    for k in range(3):                           # gold on the head: two nostril dots and a stripe
        dots.append((T(*at(-74 + 2 * k, R + 5))[0], T(*at(-74 + 2 * k, R + 5))[1], 1.2 * s))
    extras.append((bb.bezier(T(*at(-30, R + 8)), T(*at(20, R + 14)), T(*at(70, R + 14)), T(*at(110, R + 8)), 30), 2.0))
    extras.append((bb.bezier(T(*at(150, R + 10)), T(*at(190, R + 14)), T(*at(235, R + 14)), T(*at(258, R + 6)), 30), 2.0))
    return m, extras, dots


bb.mascot_mask = _ouroboros_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U3 = (470, 100)          # tray multiplexer
U1 = (700, 100)          # the 4-bit converter
U4 = (870, 232)          # limiter / output amp
Q1 = (470, 214)          # input JFET pair (drawn as a small chip)
RV1 = (420, 318)         # COIL pot spliced into the loop's timing line
U2 = (600, 330)          # the return JFET preamp
CAPS = ((730, 330), (790, 330))      # loop caps
CONTACTS = ((730, 292), (790, 292))  # HISS body contacts on the RTN pad
VGG = (850, 100)         # SKIN trimpot on the limiter's bias pin
VTL = (640, 460)         # the vactrol gate
U5 = (800, 460)          # gate driver
BALPOT = (880, 360)      # the balance pot TWIST is clipped to
JMP = (460, 450)         # tray jumpers (ROUTE)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["TRAY MUX", "4053"], print_size=13)
    bb.silk_text(d, (U3[0] - 70, U3[1] - 40), "U3", 14)
    bb.dip(d, U1[0], U1[1], 16, 176, 56, ["4-BIT  ADC", "NOT IN THE BOX"], print_size=14)
    bb.silk_text(d, (U1[0] - 110, U1[1] + 38), "U1", 14)
    bb.dip(d, Q1[0], Q1[1], 8, 90, 38, ["JFET IN", "2N5457"], print_size=12)
    bb.silk_text(d, (Q1[0] - 70, Q1[1] - 30), "Q1", 13)
    bb.ceramic(d, Q1[0] + 74, Q1[1] - 6, 9, "22p")
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 12, RV1[1] + 22), "RV1  LOOP", 13)
    bb.dip(d, U2[0], U2[1], 8, 96, 44, ["JFET RTN", "2N5457"], print_size=13)
    bb.silk_text(d, (U2[0] - 74, U2[1] - 40), "U2", 14)
    for k, c in enumerate(CAPS):
        bb.film_box(d, c[0], c[1], 40, 22, "1u" if k == 0 else "470n")
        bb.silk_text(d, (c[0] - 12, c[1] + 18), "C%d" % (4 + k), 12)
    for c in CONTACTS:
        bb.body_contact(d, c[0], c[1])
    bb.silk_text(d, (CONTACTS[0][0] - 10, CONTACTS[0][1] - 40), "RTN", 12)
    bb.trimpot(d, VGG[0], VGG[1], 26, 120)
    bb.silk_text(d, (VGG[0] - 14, VGG[1] + 20), "BIAS", 12)
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["LIMIT", "TL072"], print_size=13)
    bb.silk_text(d, (U4[0] + 54, U4[1] - 6), "U4", 14)
    bb.ldr(d, VTL[0], VTL[1], 18)
    bb.led(d, VTL[0] - 44, VTL[1], 9, (170, 200, 60))
    bb.silk_text(d, (VTL[0] - 34, VTL[1] + 26), "VTL1  GATE", 12)
    bb.dip(d, U5[0], U5[1], 8, 90, 38, ["GATE", "TL072"], print_size=13)
    bb.silk_text(d, (U5[0] + 54, U5[1] - 6), "U5", 14)
    bb.pot(d, BALPOT[0], BALPOT[1], 22, "L / R")
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 44, JMP[1] + 16), "JP1  STOCK REV PAIR", 12)
    bb.film_box(d, 560, 540, 34, 18, "100n")
    bb.silk_text(d, (556, 564), "C7", 12)
    bb.resistor(d, 380, 450, 540)
    bb.silk_text(d, (410, 516), "R9", 13)
    bb.resistor(d, 700, 770, 540)


SPEC = dict(
    mask="olive",
    title="BIPOLAR FEEDBACK",
    rev="REV GC-53",
    mascot=("ouroboros", 540, 133, 0.70),
    seed=53,
    top=[
        dict(kind="knob", param="Coil", name="Coil", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 10),
             path=bb.route_hv(lpad(0), (RV1[0] - 14, RV1[1] + 10))),
        dict(kind="knob", param="Gnaw", name="Gnaw", pad_dx=LPAD, to=(U1[0] - 70, U1[1] - 40),
             path=bb.route_hv(lpad(1), (U1[0] - 70, U1[1] - 40))),
        dict(kind="knob", param="Hiss", name="Hiss", pad_dx=LPAD, to=(CONTACTS[0][0], CONTACTS[0][1] - 12),
             path=bb.route_hv(lpad(2), (CONTACTS[0][0], CONTACTS[0][1] - 12))),
        dict(kind="knob", param="Skin", name="Skin", pad_dx=LPAD, to=(VGG[0] - 14, VGG[1] + 10),
             path=bb.route_hv(lpad(3), (VGG[0] - 14, VGG[1] + 10))),
    ],
    bottom=[
        dict(kind="knob", param="Shed", name="Shed", pad_dx=RPAD, to=(VTL[0] + 20, VTL[1] - 6),
             path=bb.route_hv(rpad(0), (VTL[0] + 20, VTL[1] - 6))),
        dict(kind="knob", param="Twist", name="Twist", pad_dx=RPAD, to=(BALPOT[0] + 20, BALPOT[1]),
             path=bb.route_hv(rpad(1), (BALPOT[0] + 20, BALPOT[1]))),
        dict(kind="seg", param="Route", name="Route", options=["Stock", "Reverse", "Pair"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U3[0] + 48, U3[1]), (U1[0] - 100, U1[1])],                                  # tray -> converter
        [(U1[0] + 88, U1[1] + 12), (U4[0] - 46, U4[1] - 10)],                         # converter -> limiter
        [(Q1[0] + 30, Q1[1]), (U3[0], U3[1] + 36)],                                   # input JFET -> tray
        [(U2[0] + 48, U2[1]), (CAPS[0][0] - 22, CAPS[0][1])],                         # return -> caps
        [(CAPS[1][0] + 22, CAPS[1][1]), (880, 330), (U1[0] + 40, 190), (U1[0] + 40, U1[1] + 40)],   # caps -> converter
        [(U5[0] - 48, U5[1]), (VTL[0] + 20, VTL[1])],                                 # gate driver -> vactrol
        [(VTL[0], VTL[1] - 18), (U2[0], U2[1] + 40)],                                 # vactrol -> return
    ],
    parts=parts,
    tape=[(520, 395, 70, 20, -8, 53)],
    wires=[
        ((VGG[0] - 12, VGG[1] - 6), (800, 60), (740, 60), (U1[0] + 70, U1[1] - 30), (226, 60, 60)),               # SKIN -> bias pin
        ((U5[0] + 40, U5[1] - 10), (900, 430), (900, 400), (BALPOT[0] + 4, BALPOT[1] + 20), (240, 200, 40)),       # TWIST: gate -> balance
        ((RV1[0] + 12, RV1[1] - 10), (440, 270), (456, 250), (Q1[0] - 20, Q1[1] + 8), (60, 160, 236)),            # COIL pot -> input
    ],
    leads=[((U4[0] + 40, U4[1] + 10), (U1[0] - 90, U1[1] + 26), 20, 160, (220, 40, 40), 50)],                    # GNAW: a croc lead on the converter
    glue=[(VTL[0], VTL[1], 40, 30)],
    kapton=[(JMP[0] + 6, JMP[1] - 30, 56, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (360, 360, "wobble the loop", 19, -3),
        (740, 256, "dirty the jack", 19, 3),
        (560, 40, "bite the signal", 19, -3),
        (910, 150, "lean on it", 19, 4),
        (700, 410, "loose plug", 19, -4),
        (906, 292, "cross them", 19, 3),
        (440, 490, "re-patch the tray", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(840, 395),
    legend=(360, 570),
)

PRODUCT = "Bipolar Feedback"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Coil": (0.4, "40 %"), "Gnaw": (0.25, "25 %"), "Hiss": (0.0, "Off"), "Skin": (0.35, "35 %"),
        "Shed": (0.5, "50 %"), "Twist": (0.15, "15 %"), "Route": (1, ""), "Bend": (1, "")}
