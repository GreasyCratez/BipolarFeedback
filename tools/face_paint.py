"""The Bipolar Feedback face print (0.2.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Stone-washed aluminium with hand-stamped black capitals, after the real pedal's layout (briefs/BipolarFeedback-ref,
never shipped): FEED / WET / DRY under the knobs, a "+" and a "-" either side of each toggle, our maker mark bottom
left, our name in the middle, a model code of our own bottom right. The Greasy.wtf mark is the one on the left.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 3                                                # texture pixels per face unit
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
ALU = (168, 169, 171)                                # the stone-washed top (the 3D box uses the same colour)
INK = (22, 22, 24)


def font(size):
    return ImageFont.truetype(FONT_SEMI, int(round(size * K)))


def stone_wash(w, h, seed=11):
    """Mottled grain at three scales plus short brushed flecks, low contrast, as a luminance offset."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    for radius, amp in ((0.9, 3.0), (3.0, 3.6), (11.0, 3.2), (34.0, 2.6)):
        n = Image.fromarray(np.clip(rng.normal(128, 50, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius))
        a = np.asarray(n, np.float32)
        acc += amp * (a - a.mean()) / (a.std() + 1e-6)
    fl = np.zeros((h, w), np.float32)
    for _ in range(int(w * h / 420)):
        x, y, ln = int(rng.integers(0, w)), int(rng.integers(0, h)), int(rng.integers(4, 14))
        fl[y, x:x + ln] += float(rng.choice((-3.0, 3.0)))
    return acc + fl


class Ink:
    def __init__(self):
        self.m = Image.new("L", (G.FW * K, G.FH * K), 0)
        self.d = ImageDraw.Draw(self.m)

    def stamped(self, xy, text, size, seed, track=2.0, anchor="mm"):
        """Hand-stamped capitals: each letter a little off the baseline and the spacing, as if struck one at a time."""
        rnd = random.Random(seed)
        fnt = font(size)
        widths = [self.d.textlength(ch, font=fnt) for ch in text]
        total = sum(widths) + track * K * (len(text) - 1)
        x = xy[0] * K - total / 2 if anchor[0] == "m" else (xy[0] * K - total if anchor[0] == "r" else xy[0] * K)
        asc, desc = fnt.getmetrics()
        y0 = xy[1] * K - (asc + desc) / 2 + desc * 0.35
        for ch, w_ in zip(text, widths):
            dx, dy = rnd.uniform(-1.3, 1.3) * K, rnd.uniform(-1.7, 1.7) * K
            self.d.text((x + dx, y0 + dy), ch, font=fnt, fill=int(rnd.uniform(222, 255)))
            x += w_ + (track + rnd.uniform(-0.7, 1.0)) * K
        return total / K

    def bar(self, x0, y0, x1, y1, r=1.1):
        self.d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=r * K, fill=245)

    def plus(self, u, v, half=11.0, t=2.4):
        self.bar(u - half, v - t / 2, u + half, v + t / 2)
        self.bar(u - t / 2, v - half, u + t / 2, v + half)

    def minus(self, u, v, half=11.0, t=2.4):
        self.bar(u - half, v - t / 2, u + half, v + t / 2)

    def mark(self, x, y, width):
        m = gc_mark.mask(int(width * K))
        self.m.paste(Image.new("L", m.size, 250), (int(x * K), int(y * K)), m)


def paint():
    ink = Ink()
    for name, (cx, _) in (("FEED", (G.FEED[0], 0)), ("WET", (G.WET[0], 0)), ("DRY", (G.DRY[0], 0))):
        ink.stamped((cx + 1, G.LABEL_V[name.title()]), name, 27, seed=100 + len(name), track=5.0)
    for name, (tu, tv) in G.TOGGLES.items():
        ink.plus(tu - 46, tv)
        ink.minus(tu + 46, tv)
    # bottom line: our mark, our name, our model code
    mw = 140
    mh = mw / gc_mark.ASPECT
    ink.mark(34, G.BASE_V - mh / 2 - 1, mw)
    ink.stamped((G.FW - 40, G.BASE_V), "BPFB 1209", 26, seed=9, track=4.2, anchor="rm")
    ink.stamped(((34 + mw + G.FW - 40 - 150) / 2 + 6, G.BASE_V + 2), "BIPOLAR FEEDBACK", 19, seed=5, track=4.4)
    mask = np.asarray(ink.m.filter(ImageFilter.GaussianBlur(0.5)), np.float32) / 255.0

    w, h = G.FW * K, G.FH * K
    grain = stone_wash(w, h)
    # a touch of lightness falloff towards the front edge, as a bead-blasted top does
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    base = np.array(ALU, np.float32)[None, None, :] + (grain + 3.0 * (0.5 - v))[:, :, None]
    ink_c = np.array(INK, np.float32)[None, None, :] + grain[:, :, None] * 0.25
    out = base * (1 - mask[..., None] * 0.97) + ink_c * (mask[..., None] * 0.97)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    out = os.path.join(HERE, "chassis")
    os.makedirs(out, exist_ok=True)
    img = paint()
    img.save(os.path.join(out, "face.png"), optimize=True)
    print("face.png %dx%d" % img.size)
