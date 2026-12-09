// bipolar_params.h - Bipolar Feedback parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal has no MIDI, no presets and no expression input, so there is no CC map. Every knob parameter is
// 0..127; the value text on the screen shows the real unit (ms, %, dB-ish).

#pragma once

namespace bpp {

enum P
{
    kLevel,                                      // our output level (the real box has none). Parameter 0 is nudged by the host on load.
    // --- the pedal face, in the photo's order: FEED, WET, DRY, the two +/- toggles, the footswitch ----------------------
    kFeed, kWet, kDry,                           // the three knobs (FEED is the large one)
    kFeedPol, kWetPol,                           // the +/- mini toggles under FEED and WET (false = "+", true = "-")
    kEngage,                                     // the footswitch (true bypass)
    // --- ours: the tray (what the real box sends out to) and the loop --------------------------------------------------
    kSlot1, kAmt1, kSlot2, kAmt2, kSlot3, kAmt3, // three loop devices in series: which one, and its one character knob
    kLoopDelay,                                  // the cable-and-pedals latency in the loop (1-50 ms): the pitch of oscillations
    kLoopTone,                                   // a tilt in the feedback path
    kNoise,                                      // the tiny noise floor that lets the loop start with no input (drones)
    // --- BENT page: circuit bends on the loop board, all inert while Bend is down -----------------------------------------
    kBCoil, kBGnaw, kBHiss, kBSkin, kBShed, kBTwist, kBRoute, kBend,
    kNumParams
};

}  // namespace bpp
