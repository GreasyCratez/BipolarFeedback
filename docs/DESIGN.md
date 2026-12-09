# Bipolar Feedback: design notes

Modelled on the **Fairfield Circuitry Hors d'Oeuvre?** (model code HD001), an "active feedback loop" box. Our own code,
numbers and behaviour only: no text, artwork or code of the original.

## Sources (read 2026-12-09)

- The maker's specification sheet (`briefs/BipolarFeedback-ref/HD-specs.pdf`; its text layer is almost empty: FEED, WET,
  DRY, "-  +", FUZZ PHASER REVERB, 9V / OUT / IN / RTN / SND, and the caution "Caution should be exercised with FEED
  settings higher than its minimum. Strong oscillations will occur."). The block-diagram reading below is ours.
- The brief's description of the box (IN -> JFET preamp -> DRY; SND = input + return x FEED; RTN JFET preamp -> WET with
  a +/- toggle; FEED with its own +/- toggle; uses: positive / negative feedback loops, dry with an effected chain, no-input
  drones, removing the fundamental, phase inversion).
- Product photos (`photo_front.jpg`, straight top view; `photo_gut.jpg`), reference only, never shipped.

## What the pedal is

Five jacks (9V, RTN, SND, OUT, IN), three knobs (FEED, WET, DRY), two mini toggles (+ / - under FEED and under WET), a
footswitch (true bypass), an LED. No MIDI, no expression input, no presets, no dip switches, no tap tempo: so no MIDI page,
no CC map, no preset slots.

## How Bipolar Feedback maps it

| Pedal | Bipolar Feedback |
|---|---|
| IN, JFET preamp, DRY | the input at the output through the DRY law: unity at value 100 (2 o'clock), +6 dB at 127, squared taper below. The preamp is unity (our reading) |
| SND = input + return x FEED | `send = in + FEED x (+/-) x return(delayed, toned, DC-blocked)`; FEED law `1.45 x (v/127)^2.2` (0 at minimum), the sign from the FEED toggle |
| external chain on SND / RTN (the maker's example: FUZZ, PHASER, REVERB) | **the tray**: slots 1-3 in series, each Off / Fuzz / Phaser / Reverb / Delay / Pitch / Ring / Filter / Tape / Crush with one Amount knob. Init is Fuzz -> Phaser -> Reverb |
| RTN JFET preamp, WET | the tray's output at the output through the WET law (the DRY law), x -1 with the WET toggle. **No loop delay or tone on this path**, so with FEED at minimum, slot 1 Off and WET "-" = DRY the output nulls |
| cable and pedal latency | **LOOP DELAY** (ours): 1 to 50 ms, in the feedback path only |
| (none) | **LOOP TONE** (ours): a one-pole tilt (1.2 kHz pivot) on the fed-back signal only |
| input noise of the analogue loop | **NOISE FLOOR** (ours, default on): 3e-5 (-90 dBFS) white noise added to the send, shared by both channels, so a drone can start with no input |
| footswitch | ENGAGE: 4 ms crossfade to a bit-exact bypass (the loop keeps running while bypassed) |
| mono | stereo in / out: two identical loops side by side, so a mono input stays mono-identical (tested) |

### Tray devices (all our reading; each is small and cheap, three of them run inside the loop)

- **Fuzz**: 90 Hz high-pass, a rational soft clip `x/(1+|x|)` with a 0.22 bias (static offset removed), 4.5 kHz low-pass.
  Gain 2 to 60 (6 to 36 dB) with Amount; the output is scaled to 0.38 so the loop does not saturate before FEED does.
- **Phaser**: four first-order all-passes, a triangle LFO 0.1 to 8 Hz sweeping about 560 Hz to 5.5 kHz, 0.35 feedback,
  output = (dry + all-passed) / 2.
- **Reverb**: Schroeder, four damped comb filters (29.8, 35.4, 40.2, 44.6 ms) and two all-passes; Amount = comb feedback
  0.70 to 0.95, output normalised by sqrt(1 - fb^2), 0.6 dry + 0.6 wet so the signal always passes.
- **Delay**: 30 to 500 ms, 0.38 feedback through a 3.2 kHz low-pass, 0.7 dry + 0.6 echo.
- **Pitch**: two-tap delay-line pitch shifter (40 ms window, triangle crossfade), ratio 2^((v-64)/64) = x0.5 to x2, noon =
  unison, 0.45 dry + 0.75 shifted.
- **Ring**: a sine carrier 30 Hz to 3 kHz, 0.45 dry + 0.9 ring.
- **Filter**: a TPT state-variable band-pass, Q 6, 80 Hz to 6 kHz, a **pure band-pass** (peak gain 1) so that WET "-" with DRY
  removes exactly that band (the difference trick).
- **Tape**: a 3-7 ms delay with wow (0.8 Hz) and flutter (6.3 Hz) up to 3 ms, tanh-like saturation, a low-pass that darkens
  with Amount.
- **Crush**: bits 12 to 4 and a sample hold of 1 to 24 samples.

### Safety (the brief's non-negotiables)

1. A soft limiter on the send (linear to 0.6, a rational roll-off to an asymptote of 1.0) and one on the return.
2. A one-pole DC blocker (14 Hz) in the feedback path, a 1.5 Hz one on the wet output (slow enough to keep the null deep).
3. An output limiter (linear to 0.7, asymptote 0.93, about -0.6 dBFS), a 1.5 Hz DC blocker after it (a clipped lopsided wave
   has a mean) and a second, gentler limiter, so no output sample can exceed 0.93.
4. Any non-finite or |x| >= 16 value inside the loop sets a flag and the engine is cleared and silenced for that block
   (never needed in the tests).
5. Every device is bounded by construction (loop gains of comb / delay / phaser stay below 1; ring and filter lose energy).

## Onset of oscillation

FEED law `1.45 x (v/127)^2.2`. A Fuzz loop (Fuzz 50) with the noise floor on and no input starts to sing at FEED 88 (about
2 o'clock; nothing but the noise floor, -86 dBFS, below 80) and settles at -17 dBFS rms. Init keeps FEED at 40.

## The difference trick

Measured: DRY 100, WET 100 "-", FEED minimum, all slots Off: null -49.3 dB against the input at 440 Hz (the limit is the 1.5 Hz
DC blocker's phase lead; the noise floor is at -90 dB). With a band-pass at 438 Hz in slot 1 the 440 Hz tone falls by 25 dB.

## BENT (REV GC-53, olive board, an ouroboros in the copper)

Eight appended parameters, inert while Bend is down (bit-identical, tested, also with Bend on and every bend at zero): they
use the same noise generator only when Hiss is above zero, and every branch is guarded by its own amount.
- Coil: the loop time wobbles (+-35 % at 0.35 Hz; the right side opposite).
- Gnaw: the fed-back signal is quantised to 12 down to 3 bits (a blend of dry and crushed).
- Hiss: a noise floor inside the loop up to about -70 dBFS (it nucleates drones).
- Skin: +0.3 x amount of bias on the send before the limiter (lopsided clipping, even harmonics, removed by the DC blocker).
- Shed: a random gate on the return (20-200 ms holds, up to 70 % closed), smoothed.
- Twist: the feedback of each side is blended with the other side's (cross-feedback).
- Route: Stock / Reverse (slot 3 runs first) / Pair (slot 1, then slots 2 and 3 in parallel x0.7).
The board art (`tools/bent_spec.py`): JFET pair, tray multiplexer, a 4-bit converter that was never meant to be there, a
limiter with a bias trimpot, a vactrol gate, a loop-time pot, a balance pot, three jumpers; an ouroboros in the copper pour.

## Face (Step 2 of the pedal-face process): photo against ours

Photo `briefs/BipolarFeedback-ref/photo_front.jpg` (straight top view, greyscale product shot).

| Part | Real pedal | Ours |
|---|---|---|
| Enclosure | landscape stone-washed aluminium box, 1.29 : 1, small corner radius, a darker bottom / right wall | the same ratio (752 x 584 px), radius 12, mottled grain at three scales, a darker bottom edge, mid-grey like the photo |
| FEED | large black knob, dark flat top, knurled ring with a bright rim, a teardrop tip at the pointer, a white line on the tip | the same: skirt 163 px, dark top, 96 knurl teeth, bright rim lit from the top left, a tip 1.42 x the skirt, a white line (64 frames) |
| WET, DRY | the same, medium (about 0.67 x), no white line | 110 px skirt, no line |
| Toggles | chrome mini toggles under FEED and under WET, a white hex nut, lever pointing at "+" in the photo; "+" left and "-" right stamped | the same, drawn lit (nut facets, washer, a dark shaft with a chrome ball); "+" and "-" stamped; touch it to flip |
| Lettering | black hand-stamped capitals, uneven baseline and spacing: FEED WET DRY, maker line bottom left, code bottom right | Barlow Semi Condensed with per-letter jitter; GREASYCRATEZ bottom left, BIPOLAR FEEDBACK small on the same line (above it until 0.1.1), BPFB 1209 bottom right |
| LED | small domed clear LED with concentric grooves, lower centre | the same, lit lime (our accent) when engaged |
| Footswitch | chrome hex nut, a ring, a flat pale cap, a notch at the top | the same, with a pressed state |
| Jacks | five on the top edge: a black DC barrel and four chrome 1/4" sockets | drawn the same, not live |
| Artwork | none | none (the spin is the stamps only, like Puddlez) |

Spin: only the stamps (maker, name, code). The tray is the outboard "OURS: THE TRAY (what the real box sends out to)",
dark olive with lime lines, numbered 1-2-3 with a chain line, LOOP, OUT.

Q-Links (Key 61, vertical), since 0.1.1 (the user, 2026-12-09: "have feed wet and dry on first qpage. then put the rest
on the second page for the pedal page"): bank A = FEED, WET, DRY; bank B = FEED +/-, WET +/-, ENGAGE; C = SLOT 1-3, LOOP
DELAY; D = AMOUNT 1-3, LOOP TONE. LEVEL and NOISE are touch only on the screen and stay plugin parameters; Program mode
has the same four banks with LEVEL and NOISE on the free fourth knobs of A and B. (0.1.0: A = FEED, FEED +/-; B = WET,
WET +/-, DRY, ENGAGE, one frame per strip of the pedal. That split the three knobs over two banks.)

Frames for A and B: A is the knob row, B the block under it (toggles, LED, footswitch). The photo leaves 8 rows between
the bottom of the stamped FEED (y 309) and the top of the WET toggle's nut (y 318), and both stay where the photo has
them, so the two frames share that strip (A ends at y 314, B starts at y 313) instead of leaving a gap; the MPC draws
only the active bank's frame. Three things of ours gave way: FEED's value pill moved from under its stamp (where it
reached y 338, below the top of the WET toggle) to the right of it, on the stamp's line, 16 px clear of where the
pointer tip lands at full turn; the WET / DRY pills came up 3 px; the toggle images are cut 4 px closer above the nut;
and the small BIPOLAR FEEDBACK stamp went from above the maker line (B's left edge would have run through it) onto that
line. FEED's value label now lies over the transparent lower-right corner of the knob's 240 px image: drawn correctly
by the SDK's desktop editor, not seen on the MPC yet.

Look-and-fix rounds (compare sheets in `briefs/BipolarFeedback-ref/compare.png`, `compare-crop.png`):
1. first render: knob tip too small and arrow-like, knurl too bright, labels too heavy, "+" too thin, toggles too low,
   jacks like bar codes, body a touch light.
2. tip reshaped (teardrop, 1.42 x the skirt), knurl and rim toned down, top disc lighter, + drawn bold.
3. toggles moved up, labels thinner and rougher, body darker, side wall, jack nuts redrawn with facets.
4. tip base narrowed, white line shortened, outboard column moved so the chain labels clear its frame, stamps moved down
   clear of frame B.
5. 0.1.1, Q-Link banks only (see above): frames A and B redrawn as two rows, FEED's value beside its stamp, name stamp
   onto the maker line. Checked on the framed preview, on renders of FEED at 0 and at 127 with one frame each, and in
   the desktop editor snapshot.
Still different: the photo's knobs are matte with a very fine knurl and the toggle nut is bigger and whiter; the LED is
lit lime here (the photo's is unlit); the value pills (under WET and DRY, beside FEED) are ours (the photo has no readouts); the toggle centres sit lower than the photo's (a rough measure of `photo_crop.jpg`, 2026-12-09: about 0.547 / 0.505 of the box height there, 0.572 / 0.534 here, some 15 px; not changed in 0.1.1, and the WET pill under its stamp needs most of that room); the jacks are
drawn smaller and flatter than the photo's; the photo is a greyscale product shot, ours is tinted only where the
outboard panel is.
