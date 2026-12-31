# Bipolar Feedback

![BipolarFeedback](docs/screenshots/bipolar-feedback.png)

An active feedback loop for Akai MPC standalones: **FEED** sends the loop's return back into its own send (positive or
negative), **WET** and **DRY** mix the loop with the dry signal (WET with a phase switch), so you get squeals and
self-oscillating loops, **no-input drones**, and the **difference trick** that removes the fundamental. Modelled on the
Hors d'Oeuvre? pedal by Fairfield Circuitry (a GreasyCratez recreation: our own code, no brand, logo or text of the
original anywhere in the plugin). The real box sends out to an external chain of pedals; the MPC has no send / return, so
ours is an internal **tray** of three loop devices you pick, plus a loop delay, a loop tone, a noise floor and a BENT page
of circuit bends.

- uid `BpFb`, version 0.2.1, effect (stereo in / stereo out), BENT rev GC-53 (olive board, an ouroboros in the copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on. On the MPC Sample it runs as Knob FX (see below).
- Status: 0.2.1 (2026-12-16): BENT Skin now works at normal levels (asymmetric clipping with a DC blocker; before it only added a DC offset). Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.
- Status: 0.2.0 (2026-12-14): skin only: the pedal as a 3D object on a wooden table (see Look). Q-Links byte-identical to 0.1.3.
- Earlier: 0.1.2 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged), released on GitHub 2026-12-10; tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.
- Earlier: 0.1.1 built and tested offline 2026-12-09 (new Q-Link banks on PEDAL, see below); not installed on any MPC.
  0.1.0 was installed on the Key 61 (2026-12-09).

## Controls

The pedal's own: three knobs, two +/- toggles, the footswitch. Ours: the tray, the loop settings, the noise floor, level.

| Strip | Controls |
|---|---|
| A | FEED (the large knob) and its +/- toggle |
| B | WET and its +/- toggle, DRY, the footswitch (ENGAGE, true bypass) with its LED |
| C (ours) | SLOT 1, SLOT 2, SLOT 3 (which device), LOOP DELAY |
| D (ours) | AMOUNT 1, AMOUNT 2, AMOUNT 3 (each device's one character knob), LOOP TONE |
| (ours, touch only) | NOISE FLOOR button, LEVEL (parameter 0) |

- **DRY** the input to the output, unity at about 2 o'clock (value 100), +6 dB at the top. **WET** the loop's return to
  the output, the same law, with the **+/- toggle**: "-" inverts the wet's phase. **FEED** the return level sent back into
  SND: minimum is off; "Strong oscillations will occur" above it, as on the box. Its own **+/- toggle** picks positive or
  negative feedback.
- **The difference trick:** DRY at unity and WET at unity with WET "-": output = input minus return. With all three slots
  Off (a clean wire) it nulls (-49 dB measured); with a filter in the loop it removes the filter's band, so the
  fundamental goes (a band-pass on 440 Hz takes the 440 Hz tone down by 25 dB); with a pitch device it leaves only what
  changed.
- **The tray** (ours): up to three devices in series, slot 1 first. Off / **Fuzz** (gain 6 to 36 dB) / **Phaser** (4-stage,
  0.1 to 8 Hz) / **Reverb** (size) / **Delay** (30 to 500 ms) / **Pitch** (x0.5 to x2, noon = unison) / **Ring** (30 Hz to
  3 kHz carrier) / **Filter** (resonant band-pass, 80 Hz to 6 kHz) / **Tape** (wow and saturation) / **Crush** (12 to 4 bits
  and sample hold). The maker's own example chain is Fuzz -> Phaser -> Reverb: that is Init.
- **LOOP DELAY** (ours) 1 to 50 ms, the cable-and-pedals latency in the feedback path only: it sets the pitch that
  oscillations favour. **LOOP TONE** (ours) a tilt of the fed-back signal (dark / flat / bright). **NOISE FLOOR** (ours,
  default on) a -90 dBFS noise that lets a loop start by itself with no input, as the analogue box does.
- Safety: a soft limiter on the send and on the return, a DC blocker in the loop, an output limiter that never passes
  0.93, and a flush if anything ever goes non-finite. Self-oscillation is wanted; runaway is not (tested for 60 s).

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **BENT**. Each Q-Link bank is one column of the four knobs, read top to bottom. On PEDAL the
three knobs come first and the rest of the pedal is on the next bank (since 0.1.1):

| Bank | Q-Links | Controls | Frame on the screen |
|---|---|---|---|
| 1 | 13, 9, 5 | FEED, WET, DRY | the knob row |
| 2 | 14, 10, 6 | FEED +/-, WET +/-, ENGAGE | the switches under it |
| 3 | 15, 11, 7, 3 | SLOT 1, SLOT 2, SLOT 3, LOOP DELAY | tray, left column |
| 4 | 16, 12, 8, 4 | AMOUNT 1, AMOUNT 2, AMOUNT 3, LOOP TONE | tray, right column |

The fourth knob of banks 1 and 2 is free on the screen. LEVEL and NOISE FLOOR are touch only there; in Program mode
they take those two free knobs (bank 1: FEED, WET, DRY, LEVEL; bank 2: FEED +/-, WET +/-, ENGAGE, NOISE; banks 3 and 4
as above).

BENT: two columns, 13 / 9 / 5 / 1 = Coil, Gnaw, Hiss, Skin; 14 / 10 / 6 / 2 = Shed, Twist, Route, BEND.

## BENT (REV GC-53)

All inert while BEND is down (bit-identical to the stock plugin, tested, also with BEND up and every bend at zero).
Coil: the loop time wobbles. Gnaw: the fed-back signal is bit-crushed. Hiss: a noise floor inside the loop (a dirty jack),
which starts drones. Skin: a bias in the limiter, lopsided clipping and even harmonics. Shed: the return drops out at
random (a loose plug). Twist: each side feeds the other (crossed cables). Route: Stock, Reverse (slot 3 runs first) or
Pair (slots 2 and 3 in parallel).

## Programs (21)

Init (Fuzz -> Phaser -> Reverb, FEED below the oscillation onset), Difference (a filter notch: WET "-"), Ghost Octave,
Negative Phaser, Bloom, Octave Spiral, Ring Loop, Tape Rot, Slap Fuzz, Tin Can, Wet Blanket, Shimmer Cellar, then three
drones that start with no input (**Drone: Fuzz Loop, Drone: Cathedral, Drone: Feral**), then five "Bent:" programs
(Gnawed, Shedding, Coil, Tangled, and **Venom Drone**, which also oscillates). The four drone programs are exempt from the
level-match rule (they are self-oscillating; their loudness is set by the limiter); every other program is within
-5 .. +4 dB of bypass.

## MPC Sample (Knob FX)

shortName `BIPOLAR FB`. On the MPC Sample there is no screen: these six are the whole pedal; everything else stays at
program 0's value (tray Fuzz -> Phaser -> Reverb, Loop Delay 6 ms, Loop Tone flat, noise floor on).

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Feed: the loop gain | Dry |
| 2 | Amt 1: the first device's character (fuzz gain) | Feed +/-: positive or negative feedback |
| 3 | Wet | Wet +/-: the phase of the wet |

Program 0 on the MPC Sample: engaged, audible (DRY at unity, a fuzzed, phased, reverbed wet), FEED below the oscillation
onset so it does not howl by itself: turn FEED up to about 70 % and the loop begins to sing. Nothing waits for a footswitch.

## How it works, and what is measured

See `docs/DESIGN.md`. Measured offline by `tests/dsp_test.cpp` (48 kHz):
- DRY and WET at value 100: 0.00 dB against the input (+/- 0.5 required); WET "-" correlates -1.000 with the input.
- Difference trick, three slots Off, WET "-" = DRY: null of -49 dB at 440 Hz (limited by the 1.5 Hz DC blocker on the wet
  path). A band-pass at 438 Hz in the loop: the 440 Hz tone drops by 25 dB.
- A Fuzz loop (slot 1 = Fuzz at 50, nothing else) with no input starts to oscillate at FEED 88 of 127 (about 2 o'clock;
  below FEED 80 it stays at the noise floor, -86 dBFS) and settles at -17 dBFS rms.
- Oscillation pitch moves with LOOP DELAY: 1060 / 990 / 580 / 870 Hz at 1.9 / 4.0 / 8.6 / 21.8 ms. The loop favours
  multiples of 1/delay close to the fuzz's gain peak, so it jumps between modes rather than gliding.
- Pitch device: 440 Hz in gives 880.0 Hz at Amount 127 and 215 Hz at 0 (x0.49: the triangle crossfade and the 40 ms
  window pull the peak a little low). Delay device: first echo at 267 ms for 267 ms asked.
- Init sits at +0.9 dB against bypass on a plucked saw and on a pad (the level_check tool), peak 0.60.
- Worst case at maximum FEED: every device alone in all three slots, both feedback signs, with and without a loud input,
  bends at maximum on some, 20 to 60 s each (36 runs), plus Fuzz + Filter + Reverb for 60 s with and without input: peak
  never above 0.906 (the 0.93 limiter), finite, no safety flush needed. Mean level (DC): under 0.04 at worst (a clipped
  lopsided wave), 0.0004 for the Fuzz + Filter + Reverb case.
- Bypass is bit-exact; a mono input gives identical channels; Bend Off is bit-identical.
- Every program renders finite, under 0.95, not silent; the drone programs start with no input.

## CPU and memory

About 0.5 % of one PC core for Init and 0.8 % for three reverbs with bends on (PC figures; the MPC is slower and has not
been measured). Memory: each of the 6 device instances (3 slots x 2 channels) holds 102400 floats = 400 KB, plus the loop
delay: about 2.5 MB per instance, allocated once in the constructor. Nothing is allocated, locked, logged or read from
disk in `process()`; no threads.

## Not implemented / our reading

- No MIDI, expression input or presets: the pedal has none.
- The spec sheet gives no numbers. The whole tray, its devices, the loop delay and tone, the noise floor and the DRY / WET /
  FEED laws are our reading. The pedal's JFET preamps are not modelled (unity). "Unity at 2 o'clock" is taken as value 100
  of 127; the feedback gain taper (a power of 2.2 up to 1.45) was set so a fuzz loop starts to oscillate near FEED 2 o'clock.
- The pedal is mono; ours runs two identical loops side by side (a stereo input keeps its image; nothing is cross-fed
  unless the Twist bend is on).
- The tray's devices are small, cheap algorithms (a Schroeder reverb, a two-tap delay-line pitch shifter, a 4-stage phaser),
  not copies of any pedal: they are there to give the loop something to do.
- The four drone programs are loud by design; the limiter sets their level.

## Look

0.2.0 (2026-12-14): the pedal as a 3D object (handbook route of Junkz / Howlz 0.2.0). A path-traced plate (Blender, our own
model, `tools/render_pedal.py`; the print is `tools/face_paint.py`) shows the landscape stone-washed aluminium box with
hand-stamped capitals, a large gloss-black FEED knob and two smaller WET / DRY knobs with knurled skirts, two chrome mini
toggles ("+" / "-" stamped either side), a chrome-domed LED, a chrome footswitch and the Greasy.wtf mark bottom left,
standing on a varnished wooden table (procedural planks, warm light, soft shadow). Live on the pedal: the three engraved
pointers, both toggles, the LED (lit while engaged) and the footswitch. The Q-Link columns moved to a dark olive control
deck on the right, in the same four columns and the same order (A knobs, B switches, C tray devices, D tray amounts), with
LEVEL and NOISE FLOOR touch only under A and B. The BENT page is unchanged. Not in the 3D version: the row of five jacks on
the box's back edge (the camera looks at the front and the jacks would be hidden) and the knobs' pointed tip (the knob does
not turn in the render; the pointer is an engraved line). Q-Links.json is byte-identical to 0.1.3; no parameter, binding
or Q-Link order changed.

0.1.0 (flat skin): the face follows the real pedal's photo: a landscape stone-washed aluminium box (1.29 : 1), a large black FEED knob
and two medium WET / DRY knobs with a pointed tip and a knurled skirt (a white line on FEED), two chrome mini toggles with
"+" and "-" stamped either side, a domed LED and a chrome footswitch lower right, five jacks on the top edge (9V, RTN, SND,
OUT, IN), hand-stamped capitals. Our "GREASYCRATEZ" stamp where the maker's name sits (bottom left), "BIPOLAR FEEDBACK"
small beside it, "BPFB 1209" where the model code sits. Our outboard panel (dark olive, lime lines) on the right, labelled
"OURS: THE TRAY (what the real box sends out to)". No maker logo or name anywhere.

0.1.1 (2026-12-09): Q-Link banks on PEDAL reordered: FEED, WET, DRY on the first, the two +/- toggles and the footswitch
on the second (0.1.0 had FEED and its toggle on one, WET, its toggle, DRY and the footswitch on the other). No knob, toggle,
LED, footswitch or stamped name moved. To let one frame hold the three knobs, two things of ours moved: FEED's value
readout sits beside its stamp instead of under it, and the small "BIPOLAR FEEDBACK" stamp went down onto the maker line.
No change to the sound, the parameters or the MPC Sample knobs.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Barlow Black Italic and
Sedgwick Ave (OFL) are used for the skin art (licences in tools/fonts).

## Changes

* **0.2.1** (2026-12-16): BENT Skin is an asymmetric waveshape (positive half clipped harder, then a DC blocker); Skin 0 is unchanged. Tested on the MPC Key 61 (2026-12-17).
* **0.2.0** (2026-12-14): A new 3D pedal skin on a wooden table (the route of Howlz / Junkz) with a control deck for the Q-Link
  columns. Skin only: the sound, parameters, Q-Links and MPC Sample knobs are unchanged. Tested on the MPC Key 61 with 0.2.1 (2026-12-17).
* **0.1.3** (2026-12-12): Picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.2** (2026-12-10): The status LED now glows when the pedal is on and stays dark when it is off, so the
  footswitch's state reads at a glance on the MPC screen. Skin only: sound, parameters and Q-Links unchanged.
* **0.1.1** (2026-12-09): First release: pedal face, a tray of three loop devices, loop delay, tone and noise floor, BENT page.
