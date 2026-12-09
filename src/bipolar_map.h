// bipolar_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "bipolar_engine.h"
#include "bipolar_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace bpp {

using bpf::kOff; using bpf::kFuzz; using bpf::kPhaser; using bpf::kReverb; using bpf::kDelay; using bpf::kPitch;
using bpf::kRing; using bpf::kFilter; using bpf::kTape; using bpf::kCrush;

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                                  // Level: unity
    40, 44, 100,                         // Feed (below the oscillation onset), Wet, Dry (unity at 2 o'clock)
    0, 0, 1,                             // Feed +, Wet +, Engage on
    kFuzz, 50, kPhaser, 50, kReverb, 60, // the tray: Fuzz -> Phaser -> Reverb (the maker's example chain)
    60, 64, 1,                           // Loop Delay (~6 ms), Loop Tone flat, Noise floor on
    0, 0, 0, 0, 0, 0, 0, 0,              // BENT
};

inline bpf::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    bpf::Settings s;
    s.level = v[kLevel]; s.feed = v[kFeed]; s.wet = v[kWet]; s.dry = v[kDry];
    s.feedNeg = b(kFeedPol); s.wetNeg = b(kWetPol); s.engage = b(kEngage);
    s.type[0] = std::clamp(i(kSlot1), 0, bpf::kNumDev - 1); s.amt[0] = v[kAmt1];
    s.type[1] = std::clamp(i(kSlot2), 0, bpf::kNumDev - 1); s.amt[1] = v[kAmt2];
    s.type[2] = std::clamp(i(kSlot3), 0, bpf::kNumDev - 1); s.amt[2] = v[kAmt3];
    s.loopDelay = v[kLoopDelay]; s.loopTone = v[kLoopTone]; s.noise = b(kNoise);
    s.bend = b(kBend);
    s.bCoil = v[kBCoil]; s.bGnaw = v[kBGnaw]; s.bHiss = v[kBHiss]; s.bSkin = v[kBSkin]; s.bShed = v[kBShed];
    s.bTwist = v[kBTwist];
    s.bGen = std::clamp(i(kBRoute), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The self-oscillating ones ("Drone: ...", "Bent: Venom Drone")
// come last before the other Bent ones and are exempt from the level check.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Difference", { { kSlot1, kFilter }, { kAmt1, 66 }, { kSlot2, kOff }, { kSlot3, kOff }, { kFeed, 0 }, { kWetPol, 1 }, { kWet, 100 }, { kDry, 100 } } },
        { "Ghost Octave", { { kSlot1, kPitch }, { kAmt1, 127 }, { kSlot2, kOff }, { kSlot3, kReverb }, { kAmt3, 50 }, { kFeed, 55 }, { kWet, 80 }, { kDry, 100 } } },
        { "Negative Phaser", { { kSlot1, kPhaser }, { kAmt1, 60 }, { kSlot2, kOff }, { kSlot3, kOff }, { kFeed, 62 }, { kFeedPol, 1 }, { kWet, 60 }, { kDry, 100 } } },
        { "Bloom", { { kSlot1, kReverb }, { kAmt1, 100 }, { kSlot2, kOff }, { kSlot3, kOff }, { kFeed, 56 }, { kWet, 44 }, { kLoopDelay, 90 } } },
        { "Octave Spiral", { { kSlot1, kPitch }, { kAmt1, 127 }, { kSlot2, kDelay }, { kAmt2, 40 }, { kSlot3, kOff }, { kFeed, 70 }, { kWet, 75 } } },
        { "Ring Loop", { { kSlot1, kRing }, { kAmt1, 45 }, { kSlot2, kDelay }, { kAmt2, 30 }, { kSlot3, kOff }, { kFeed, 70 }, { kWet, 80 } } },
        { "Tape Rot", { { kSlot1, kTape }, { kAmt1, 100 }, { kSlot2, kDelay }, { kAmt2, 60 }, { kSlot3, kCrush }, { kAmt3, 25 }, { kFeed, 70 }, { kLoopTone, 40 } } },
        { "Slap Fuzz", { { kSlot1, kFuzz }, { kAmt1, 70 }, { kSlot2, kDelay }, { kAmt2, 8 }, { kSlot3, kOff }, { kFeed, 45 }, { kWet, 60 } } },
        { "Tin Can", { { kSlot1, kFilter }, { kAmt1, 60 }, { kSlot2, kCrush }, { kAmt2, 40 }, { kSlot3, kOff }, { kFeed, 60 }, { kWet, 80 }, { kLoopDelay, 30 } } },
        { "Wet Blanket", { { kSlot1, kReverb }, { kAmt1, 90 }, { kSlot2, kTape }, { kAmt2, 50 }, { kSlot3, kPhaser }, { kAmt3, 20 }, { kFeed, 60 }, { kWet, 90 }, { kDry, 80 } } },
        { "Shimmer Cellar", { { kSlot1, kPitch }, { kAmt1, 127 }, { kSlot2, kReverb }, { kAmt2, 100 }, { kSlot3, kOff }, { kFeed, 60 }, { kWet, 85 } } },
        { "Drone: Fuzz Loop", { { kSlot1, kFuzz }, { kAmt1, 80 }, { kSlot2, kFilter }, { kAmt2, 60 }, { kSlot3, kReverb }, { kAmt3, 70 }, { kFeed, 100 }, { kWet, 56 }, { kDry, 30 } } },
        { "Drone: Cathedral", { { kSlot1, kFuzz }, { kAmt1, 40 }, { kSlot2, kReverb }, { kAmt2, 100 }, { kSlot3, kFilter }, { kAmt3, 55 }, { kFeed, 105 }, { kWet, 90 }, { kDry, 30 } } },
        { "Drone: Feral", { { kSlot1, kFuzz }, { kAmt1, 100 }, { kSlot2, kRing }, { kAmt2, 30 }, { kSlot3, kDelay }, { kAmt3, 20 }, { kFeed, 127 }, { kWet, 80 }, { kDry, 20 } } },
        { "Bent: Gnawed", { { kBend, 1 }, { kBGnaw, 90 }, { kSlot1, kDelay }, { kAmt1, 50 }, { kSlot2, kOff }, { kSlot3, kOff }, { kFeed, 70 }, { kWet, 56 } } },
        { "Bent: Shedding", { { kBend, 1 }, { kBShed, 90 }, { kSlot1, kReverb }, { kAmt1, 80 }, { kSlot2, kOff }, { kSlot3, kOff }, { kFeed, 85 }, { kWet, 80 } } },
        { "Bent: Coil", { { kBend, 1 }, { kBCoil, 100 }, { kSlot1, kDelay }, { kAmt1, 20 }, { kSlot2, kPhaser }, { kAmt2, 40 }, { kSlot3, kOff }, { kFeed, 70 }, { kWet, 52 } } },
        { "Bent: Tangled", { { kBend, 1 }, { kBRoute, 2 }, { kBTwist, 80 }, { kSlot1, kFuzz }, { kAmt1, 40 }, { kSlot2, kDelay }, { kAmt2, 40 }, { kSlot3, kReverb }, { kAmt3, 60 }, { kFeed, 55 }, { kWet, 70 } } },
        { "Bent: Venom", { { kBend, 1 }, { kBHiss, 80 }, { kBSkin, 60 }, { kSlot1, kFuzz }, { kAmt1, 60 }, { kSlot2, kFilter }, { kAmt2, 50 }, { kSlot3, kOff }, { kFeed, 110 }, { kWet, 80 }, { kDry, 40 } } },
    };
    return p;
}

}  // namespace bpp
