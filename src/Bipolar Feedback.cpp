// Bipolar Feedback.cpp - Bipolar Feedback: an active feedback loop with an internal tray of loop devices, an insert effect
// for standalone MPCs, modelled on the Hors d'Oeuvre? pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/bipolar_engine.h (signal flow in its header), the parameter list in src/bipolar_params.h, the
// defaults / settings map / factory programs in src/bipolar_map.h (shared with the tests). This file feeds the engine
// and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): the plugin never calls the host (the exception: a short report after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The footswitch LED is drawn by the
// skin straight from the Engage parameter.
//
// MIDI: the MPC gives effects no MIDI and the real pedal has none, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "bipolar_engine.h"
#include "bipolar_map.h"
#include "bipolar_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace bpp;

class BipolarFeedback : public mpc::Plugin
{
public:
    BipolarFeedback() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        const std::vector<std::string> devs = { "Off", "Fuzz", "Phaser", "Reverb", "Delay", "Pitch", "Ring", "Filter", "Tape", "Crush" };
        knob("level", "Level", kLevel);
        // pedal face
        knob("feed", "Feed", kFeed);
        knob("wet", "Wet", kWet);
        knob("dry", "Dry", kDry);
        sw("feedpol", "Feed Pol", kFeedPol);
        sw("wetpol", "Wet Pol", kWetPol);
        sw("engage", "Engage", kEngage);
        // ours: the tray and the loop
        addParam(choiceParam("slot1", "Slot 1", devs, (int)kDef[kSlot1]));
        knob("amt1", "Amount 1", kAmt1);
        addParam(choiceParam("slot2", "Slot 2", devs, (int)kDef[kSlot2]));
        knob("amt2", "Amount 2", kAmt2);
        addParam(choiceParam("slot3", "Slot 3", devs, (int)kDef[kSlot3]));
        knob("amt3", "Amount 3", kAmt3);
        knob("loopdelay", "Loop Delay", kLoopDelay);
        knob("looptone", "Loop Tone", kLoopTone);
        sw("noise", "Noise", kNoise);
        // BENT page: circuit bends on the loop board. Plugin-only; inert while Bend is down.
        knob("b_coil", "Coil", kBCoil);      // a coil of cable in the loop: the loop time wobbles
        knob("b_gnaw", "Gnaw", kBGnaw);      // a mouse in the cable: the fed-back signal is bit-crushed
        knob("b_hiss", "Hiss", kBHiss);      // a dirty jack: a noise floor inside the loop, which nucleates drones
        knob("b_skin", "Skin", kBSkin);      // a biased limiter: lopsided clipping, even harmonics
        knob("b_shed", "Shed", kBShed);      // a loose plug: the return drops out at random
        knob("b_twist", "Twist", kBTwist);   // crossed cables: each side feeds the other
        addParam(choiceParam("b_route", "Route", { "Stock", "Reverse", "Pair" }, 0));   // the tray's patching
        addParam(boolParam("b_bend", "Bend", false));                                     // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Bipolar Feedback: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        engine_.set(toSettings(v));

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto db = [&](float g) {
            if (std::fabs(g) < 0.001f) { out = "Off"; return; }
            std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)std::fabs(g))); out = buf; };
        switch (index)
        {
            case kLevel: db(bpf::levelGain(v)); return true;
            case kWet: case kDry: db(bpf::dryWetGain(v)); return true;
            case kFeed:
                if (iv <= 0) { out = "Min"; return true; }
                out = pct(v); return true;
            case kAmt1: case kAmt2: case kAmt3:
            {
                const int slot = index == kAmt1 ? kSlot1 : (index == kAmt2 ? kSlot2 : kSlot3);
                const int t = std::clamp((int)std::lround(param(slot).toPlain(getNormalised(slot))), 0, bpf::kNumDev - 1);
                switch (t)
                {
                    case bpf::kOff: out = "-"; return true;
                    case bpf::kFuzz: std::snprintf(buf, sizeof buf, "%.0f dB", 20.0 * std::log10((double)bpf::fuzzGain(v))); break;
                    case bpf::kPhaser: std::snprintf(buf, sizeof buf, "%.2f Hz", (double)bpf::phaserHz(v)); break;
                    case bpf::kReverb: std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround((bpf::reverbFb(v) - 0.70f) / 0.25f * 100.0f)); break;
                    case bpf::kDelay: std::snprintf(buf, sizeof buf, "%.0f ms", (double)bpf::delayMs(v)); break;
                    case bpf::kPitch: std::snprintf(buf, sizeof buf, "%+.0f st", 12.0 * std::log2((double)bpf::pitchRatio(v))); break;
                    case bpf::kRing: std::snprintf(buf, sizeof buf, "%.0f Hz", (double)bpf::ringHz(v)); break;
                    case bpf::kFilter: std::snprintf(buf, sizeof buf, "%.0f Hz", (double)bpf::filterHz(v)); break;
                    case bpf::kTape: std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 127.0f * 100.0f)); break;
                    default: std::snprintf(buf, sizeof buf, "%.0f bit", (double)bpf::crushBits(v)); break;
                }
                out = buf; return true;
            }
            case kLoopDelay:
                std::snprintf(buf, sizeof buf, "%.1f ms", (double)bpf::loopDelayMs(v)); out = buf; return true;
            case kLoopTone:
            {
                const float t = bpf::toneTilt(v);
                if (std::fabs(t) < 0.03f) { out = "Flat"; return true; }
                std::snprintf(buf, sizeof buf, "%s %d %%", t < 0 ? "Dark" : "Bright", (int)std::lround(std::fabs(t) * 100.0f));
                out = buf; return true;
            }
            case kBCoil: case kBGnaw: case kBHiss: case kBSkin: case kBShed: case kBTwist:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Bipolar Feedback";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('B', 'p', 'F', 'b');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    bpf::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(BipolarFeedback)
