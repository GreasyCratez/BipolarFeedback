"""Bipolar Feedback face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 622 wide x 483 tall, origin top left (the top is the back of the box, where the jacks would be), laid out
from the reference photo (briefs/BipolarFeedback-ref, never shipped): a landscape stone-washed aluminium box seen
straight down, three black knobs, two mini toggles, an LED and a footswitch.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 622, 483
PED_W = 4.40                         # inches across
PED_L = PED_W * FH / FW              # 3.42 deep
PED_H = 1.30                         # box height
UNIT = PED_W / FW                    # inches per face unit

FEED = (117, 127)                    # the large knob
WET = (318, 121)
DRY = (494, 119)
FEED_R, MID_R = 66, 44               # knob skirt radius, face units
TOGGLES = {"Feed": (116, 278), "Wet": (318, 260)}
LED = (372, 381)
LED_R = 17
FS = (528, 389)                      # footswitch
LABEL_V = {"Feed": 222, "Wet": 192, "Dry": 190}      # stamped names (v), under each knob
BASE_V = 455                         # the bottom stamp line


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
