// bipolar_engine.h - Bipolar Feedback DSP: an active feedback loop with an internal "tray" of loop devices, modelled on
// the Hors d'Oeuvre? pedal's block diagram (its SND / RTN jacks become our three slots).
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel; the two channels run side by side, mono-compatible):
//
//   IN ---------------------------------------------------------------> DRY gain ------------------+
//    |                                                                                              |
//    +--> (+ no-input noise floor) --> SEND = in + FEED(+/-) * loop return --> loop limiter -->     |
//         TRAY: slot 1 -> slot 2 -> slot 3 (Off / Fuzz / Phaser / Reverb / Delay / Pitch / Ring /    |
//         Filter / Tape / Crush) --> RETURN r --+--> WET gain (+/-) -> (DC block) ------------------+--> + --> LEVEL
//                                               |                                                       -> output limiter
//                                               +--> loop TONE tilt -> DC block -> LOOP DELAY (1-50 ms) --> back to SEND
//
// - The loop delay and the tone sit only in the feedback path, so with FEED at minimum the wet is the tray's output
//   with no delay at all: a clean wire (slot 1 = Off) nulls against DRY when WET is "-" (the "difference trick").
// - Safety (non-negotiable): a soft limiter (knee + rational roll-off, asymptote 1.0) on the send, one on the return, a
//   DC blocker in the loop, an output limiter with an asymptote of 0.93 (about -0.6 dBFS), non-finite / huge samples
//   flush the whole engine, and every device is bounded. Self-oscillation (drones) is wanted; runaway is not.
// - BENT: six bends and a re-patch switch, all gated by the Bend master: with Bend off (or every bend at zero) the stock
//   path is bit-identical.
//
// Realtime: all buffers are allocated once in the constructor (sized for 96 kHz); prepare() only sets the rate. No
// allocation, locks or I/O in process(). Control work (coefficients) every kBlk samples.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace bpf {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 16;                       // control-rate step (samples)
constexpr int kRingA = 65536;                  // general ring: delay / pitch / tape (1.3 s at 48 kHz, 0.68 s at 96 kHz)
constexpr int kCombLen = 8192;                 // reverb comb rings
constexpr int kApLen = 2048;                   // reverb all-pass rings
constexpr int kMemSize = kRingA + 4 * kCombLen + 2 * kApLen;
constexpr int kFbRing = 8192;                  // the loop-delay ring (50 ms x 1.4 at 96 kHz = 6720)

enum Dev { kOff, kFuzz, kPhaser, kReverb, kDelay, kPitch, kRing, kFilter, kTape, kCrush, kNumDev };
inline const char* devName(int i)
{
    static const char* n[kNumDev] = { "Off", "Fuzz", "Phaser", "Reverb", "Delay", "Pitch", "Ring", "Filter", "Tape", "Crush" };
    return n[i < 0 ? 0 : (i >= kNumDev ? kNumDev - 1 : i)];
}

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float levelGain(float v) { v = clamp127(v); return v <= 64.0f ? std::pow(v / 64.0f, 1.6f) : 1.0f + (v - 64.0f) / 63.0f; }
// DRY and WET: unity at 100 (about 2 o'clock), +6 dB at the top, a squared taper below
inline float dryWetGain(float v) { v = clamp127(v); return v <= 100.0f ? (v / 100.0f) * (v / 100.0f) : 1.0f + (v - 100.0f) / 27.0f; }
// FEED: the return level sent back into SND (the loop gain before the tray's own gain)
constexpr float kFeedMax = 1.45f;
inline float feedGain(float v) { v = clamp127(v); return v <= 0.0f ? 0.0f : kFeedMax * std::pow(v / 127.0f, 2.2f); }
inline float loopDelayMs(float v) { return 1.0f * std::pow(50.0f, clamp127(v) / 127.0f); }                 // 1 .. 50 ms
inline float toneTilt(float v) { return (clamp127(v) - 64.0f) / 63.0f; }                                    // -1 dark .. +1 bright
constexpr float kNoiseAmp = 3.0e-5f;                                                                       // about -90 dBFS

// device character maps (shared with the value text)
inline float fuzzGain(float a) { return 2.0f * std::pow(30.0f, clamp127(a) / 127.0f); }                      // 2 .. 60
inline float phaserHz(float a) { return 0.1f * std::pow(80.0f, clamp127(a) / 127.0f); }                      // 0.1 .. 8 Hz
inline float reverbFb(float a) { return 0.70f + 0.25f * clamp127(a) / 127.0f; }                              // comb feedback
inline float delayMs(float a) { return 30.0f + 470.0f * clamp127(a) / 127.0f; }                              // 30 .. 500 ms
inline float pitchRatio(float a) { return std::pow(2.0f, (clamp127(a) - 64.0f) / 64.0f); }                   // 0.5 .. 2
inline float ringHz(float a) { return 30.0f * std::pow(100.0f, clamp127(a) / 127.0f); }                      // 30 .. 3000 Hz
inline float filterHz(float a) { return 80.0f * std::pow(75.0f, clamp127(a) / 127.0f); }                     // 80 .. 6000 Hz
inline float tapeDepthMs(float a) { return 3.0f * clamp127(a) / 127.0f; }                                    // wow depth
inline float crushBits(float a) { return 12.0f - 8.0f * clamp127(a) / 127.0f; }                              // 12 .. 4 bits
inline int crushHold(float a) { return 1 + (int)(clamp127(a) / 127.0f * 23.0f); }                           // 1 .. 24 samples

struct Settings
{
    float level = 64, feed = 40, wet = 70, dry = 100;
    bool feedNeg = false, wetNeg = false, engage = true;
    int type[3] = { kFuzz, kPhaser, kReverb };
    float amt[3] = { 50, 50, 60 };
    float loopDelay = 60, loopTone = 64;
    bool noise = true;
    bool bend = false;
    float bCoil = 0, bGnaw = 0, bHiss = 0, bSkin = 0, bShed = 0, bTwist = 0;
    int bGen = 0;                  // 0 stock, 1 reverse (slot 3 -> 1), 2 pair (slots 2 and 3 in parallel)
};

// soft limiter: linear below the knee, a rational roll-off to the ceiling above (continuous slope, never exceeds ceil)
inline float softLimit(float x, float knee, float ceil)
{
    const float a = std::fabs(x);
    if (a <= knee) return x;
    const float span = ceil - knee;
    const float u = (a - knee) / span;
    const float y = knee + span * u / (1.0f + u);
    return x < 0.0f ? -y : y;
}
inline float satp(float x) { return x / (1.0f + std::fabs(x)); }
inline float fastSin(float ph)           // ph in [0,1): a parabola refined once; about 0.1 % error
{
    float x = ph * 2.0f - 1.0f;
    float y = 4.0f * x * (1.0f - std::fabs(x));
    y = 0.225f * (y * std::fabs(y) - y) + y;
    return -y;
}

// ------------------------------------------------------------------------------------------------------------------
// one loop device (one channel's state): which kind it is decided by `type`
// ------------------------------------------------------------------------------------------------------------------
class Device
{
public:
    Device() : mem_(kMemSize, 0.0f) {}

    void setRate(float fs) { fs_ = fs; }

    void clear()
    {
        std::fill(mem_.begin(), mem_.end(), 0.0f);
        w_ = 0; hp_ = lp_ = 0.0f; for (float& z : z_) z = 0.0f;
        for (float& v : cl_) v = 0.0f;
        ic1_ = ic2_ = 0.0f; ph_ = 0.0f; ph2_ = 0.0f; hold_ = 0; held_ = 0.0f; pw_ = 0.0f; dl_ = 0.0f; fbv_ = 0.0f;
        for (int k = 0; k < 4; ++k) ci_[k] = 0;
        for (int k = 0; k < 2; ++k) ai_[k] = 0;
    }

    // called every kBlk samples: derive the coefficients from the amount
    void control(int type, float amt, float lfoPhaseOffset, float chunkSec)
    {
        if (type != type_) { type_ = type; clear(); }
        amt_ = amt;
        const float fs = fs_;
        switch (type_)
        {
            case kFuzz:
                g_ = fuzzGain(amt);
                a_hp_ = 1.0f - std::exp(-2.0f * kPi * 90.0f / fs);
                a_lp_ = 1.0f - std::exp(-2.0f * kPi * 4500.0f / fs);
                break;
            case kPhaser:
            {
                ph_ += phaserHz(amt) * chunkSec; ph_ -= std::floor(ph_);
                float p = ph_ + lfoPhaseOffset; p -= std::floor(p);
                const float tri = p < 0.5f ? 4.0f * p - 1.0f : 3.0f - 4.0f * p;           // -1 .. 1
                const float fc = 280.0f * std::exp2(1.0f + 2.2f * (0.5f + 0.5f * tri) * 1.5f);   // ~ 560 Hz .. 5 kHz
                const float t = std::tan(kPi * std::min(fc, 0.45f * fs) / fs);
                apc_ = (t - 1.0f) / (t + 1.0f);
                break;
            }
            case kReverb:
                fb_ = reverbFb(amt);
                damp_ = 0.30f;
                outScale_ = 0.55f * std::sqrt(std::max(0.02f, 1.0f - fb_ * fb_));
                for (int k = 0; k < 4; ++k) cLen_[k] = std::min(kCombLen - 2, (int)(kBaseComb[k] * fs / 48000.0f));
                for (int k = 0; k < 2; ++k) aLen_[k] = std::min(kApLen - 2, (int)(kBaseAp[k] * fs / 48000.0f));
                break;
            case kDelay:
                dly_ = std::min((float)(kRingA - 8), delayMs(amt) * 0.001f * fs);
                a_lp_ = 1.0f - std::exp(-2.0f * kPi * 3200.0f / fs);
                break;
            case kPitch:
                ratio_ = pitchRatio(amt);
                win_ = std::min(kRingA / 4.0f, 0.040f * fs);
                break;
            case kRing:
                ringInc_ = ringHz(amt) / fs;
                break;
            case kFilter:
            {
                fcSm_ += 0.35f * (filterHz(amt) - fcSm_);
                const float g = std::tan(kPi * std::min(fcSm_, 0.45f * fs) / fs);
                k_ = 1.0f / 6.0f;
                f1_ = 1.0f / (1.0f + g * (g + k_)); f2_ = g * f1_; f3_ = g * f2_;
                break;
            }
            case kTape:
            {
                ph_ += 0.8f * chunkSec; ph_ -= std::floor(ph_);
                ph2_ += 6.3f * chunkSec; ph2_ -= std::floor(ph2_);
                const float wow = fastSin(ph_) * 0.8f + fastSin(ph2_) * 0.2f;
                dl_ = (4.0f + tapeDepthMs(amt) * wow + 3.0f) * 0.001f * fs;
                sat_ = 1.0f + 3.0f * amt / 127.0f;
                a_lp_ = 1.0f - std::exp(-2.0f * kPi * (7000.0f - 4000.0f * amt / 127.0f) / fs);
                break;
            }
            case kCrush:
                hn_ = crushHold(amt);
                lev_ = std::exp2(crushBits(amt) - 1.0f);
                break;
            default: break;
        }
    }

    inline float run(float x)
    {
        switch (type_)
        {
            case kFuzz:
            {
                hp_ += a_hp_ * (x - hp_);
                const float xh = x - hp_;
                const float y = 0.38f * (satp(g_ * xh + 0.22f) - 0.1803f);               // 0.22 / 1.22 = the static bias, removed
                lp_ += a_lp_ * (y - lp_);
                return lp_;
            }
            case kPhaser:
            {
                float s = x + 0.35f * fbv_;
                for (int k = 0; k < 4; ++k)
                {
                    const float y = -apc_ * s + z_[k];
                    z_[k] = s + apc_ * y;
                    s = y;
                }
                fbv_ = s;
                return 0.5f * (x + s);
            }
            case kReverb:
            {
                float sum = 0.0f;
                for (int k = 0; k < 4; ++k)
                {
                    float* b = &mem_[(size_t)kRingA + (size_t)k * kCombLen];
                    int& i = ci_[k];
                    const float y = b[i];
                    cl_[k] += (1.0f - damp_) * (y - cl_[k]);
                    b[i] = x + fb_ * cl_[k];
                    if (++i >= cLen_[k]) i = 0;
                    sum += y;
                }
                float s = sum * outScale_;
                for (int k = 0; k < 2; ++k)
                {
                    float* b = &mem_[(size_t)kRingA + 4u * kCombLen + (size_t)k * kApLen];
                    int& i = ai_[k];
                    const float y = b[i];
                    const float u = s + 0.5f * y;
                    b[i] = u;
                    s = y - 0.5f * u;
                    if (++i >= aLen_[k]) i = 0;
                }
                return 0.6f * x + 0.6f * s;
            }
            case kDelay:
            {
                const float d = readLin(dly_);
                lp_ += a_lp_ * (d - lp_);
                write(x + 0.38f * lp_);
                return 0.7f * x + 0.6f * d;
            }
            case kPitch:
            {
                write(x);
                pw_ += (1.0f - ratio_) / win_;
                pw_ -= std::floor(pw_);
                const float pa = pw_;
                float pb = pa + 0.5f; pb -= std::floor(pb);
                const float wa = pa < 0.5f ? 2.0f * pa : 2.0f - 2.0f * pa;
                const float s = wa * readLin(4.0f + pa * win_) + (1.0f - wa) * readLin(4.0f + pb * win_);
                return 0.45f * x + 0.75f * s;
            }
            case kRing:
            {
                ph_ += ringInc_; ph_ -= std::floor(ph_);
                return 0.45f * x + 0.9f * x * fastSin(ph_);
            }
            case kFilter:
            {
                const float v3 = x - ic2_;
                const float v1 = f1_ * ic1_ + f2_ * v3;
                const float v2 = ic2_ + f2_ * ic1_ + f3_ * v3;
                ic1_ = 2.0f * v1 - ic1_;
                ic2_ = 2.0f * v2 - ic2_;
                return k_ * v1;                                  // a pure band-pass, peak gain 1 at the centre (so WET - and DRY remove it)
            }
            case kTape:
            {
                write(x);
                const float d = readLin(dl_);
                const float sat = satp2(d * sat_) / sat_ * (1.0f + 0.5f * amt_ / 127.0f);
                lp_ += a_lp_ * (sat - lp_);
                return lp_;
            }
            case kCrush:
            {
                if (--hold_ <= 0) { hold_ = hn_; held_ = std::round(x * lev_) / lev_; }
                return 0.3f * x + 0.8f * held_;
            }
            default: return x;
        }
    }

private:
    static constexpr float kBaseComb[4] = { 1429.0f, 1699.0f, 1931.0f, 2143.0f };
    static constexpr float kBaseAp[2] = { 347.0f, 113.0f };

    static inline float satp2(float x) { const float a = std::fabs(x); return x / (1.0f + a * (0.6f + 0.4f * a) ); }   // soft saturation
    inline void write(float v) { mem_[(size_t)w_] = v; w_ = (w_ + 1) & (kRingA - 1); }
    inline float readLin(float delay) const       // delay in samples from the newest sample written
    {
        float p = (float)w_ - 1.0f - delay;
        while (p < 0.0f) p += (float)kRingA;
        const int i = (int)p;
        const float t = p - (float)i;
        const float a = mem_[(size_t)(i & (kRingA - 1))], b = mem_[(size_t)((i + 1) & (kRingA - 1))];
        return a + (b - a) * t;
    }

    std::vector<float> mem_;
    int type_ = kOff;
    float fs_ = 48000.0f, amt_ = 0.0f;
    int w_ = 0;
    // fuzz / delay / tape / reverb damping
    float hp_ = 0, lp_ = 0, a_hp_ = 0, a_lp_ = 0, g_ = 1;
    // phaser
    float z_[4] = { 0, 0, 0, 0 }, apc_ = 0, fbv_ = 0, ph_ = 0, ph2_ = 0;
    // reverb
    float cl_[4] = { 0, 0, 0, 0 }, fb_ = 0.8f, damp_ = 0.3f, outScale_ = 0.3f;
    int ci_[4] = { 0, 0, 0, 0 }, ai_[2] = { 0, 0 }, cLen_[4] = { 1429, 1699, 1931, 2143 }, aLen_[2] = { 347, 113 };
    // delay / tape / pitch
    float dly_ = 4800, dl_ = 300, sat_ = 1, ratio_ = 1, win_ = 1920, pw_ = 0;
    // ring
    float ringInc_ = 0.01f;
    // filter
    float ic1_ = 0, ic2_ = 0, f1_ = 0, f2_ = 0, f3_ = 0, k_ = 0.1667f, fcSm_ = 1000.0f;
    // crush
    int hold_ = 0, hn_ = 1;
    float held_ = 0, lev_ = 2048.0f;
};

// ------------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    Engine() : fbBuf_{ std::vector<float>(kFbRing, 0.0f), std::vector<float>(kFbRing, 0.0f) } { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs < 8000.0f ? 8000.0f : fs;
        chunkSec_ = (float)kBlk / fs_;
        cByp_ = 1.0f / (0.004f * fs_);
        cGain_ = 1.0f - std::exp(-1.0f / (0.015f * fs_));
        cDelay_ = 1.0f - std::exp(-1.0f / (0.04f * fs_));
        cGate_ = 1.0f - std::exp(-1.0f / (0.012f * fs_));
        aToneLp_ = 1.0f - std::exp(-2.0f * kPi * 1200.0f / fs_);
        rDc_ = 1.0f - 2.0f * kPi * 14.0f / fs_;
        rWetDc_ = 1.0f - 2.0f * kPi * 1.5f / fs_;
        rSkDc_ = 1.0f - 2.0f * kPi * 20.0f / fs_;
        for (auto& row : dev_) for (auto& d : row) d.setRate(fs_);
        reset();
    }

    void reset()
    {
        for (auto& row : dev_) for (auto& d : row) d.clear();
        for (auto& b : fbBuf_) std::fill(b.begin(), b.end(), 0.0f);
        fbW_ = 0;
        for (int c = 0; c < 2; ++c)
        {
            rd_[c] = 0.0f; toneLp_[c] = 0.0f; dcX_[c] = dcY_[c] = 0.0f; wdcX_[c] = wdcY_[c] = 0.0f; odcX_[c] = odcY_[c] = 0.0f; skDcX_[c] = skDcY_[c] = 0.0f; gnawHold_[c] = 0.0f;
        }
        noiseS_ = 0x1234ABCDu; shedS_ = 0x9E3779B9u; shedHold_ = 0; shedGate_ = 1.0f; shedTgt_ = 1.0f; coilPh_ = 0.0f;
        gnawCnt_ = 0; first_ = true; bad_ = false;
        for (int k = 0; k < 3; ++k) { slotType_[k] = -1; }
    }

    void set(const Settings& s)
    {
        s_ = s;
        tgtLvl_ = levelGain(s.level);
        tgtDry_ = dryWetGain(s.dry);
        tgtWet_ = dryWetGain(s.wet) * (s.wetNeg ? -1.0f : 1.0f);
        tgtFeed_ = feedGain(s.feed) * (s.feedNeg ? -1.0f : 1.0f);
        tgtDelay_ = std::min(0.7f * (float)kFbRing, loopDelayMs(s.loopDelay) * 0.001f * fs_);
        tgtByp_ = s.engage ? 0.0f : 1.0f;
        if (first_)
        {
            lvl_ = tgtLvl_; dry_ = tgtDry_; wet_ = tgtWet_; feed_ = tgtFeed_; delay_ = tgtDelay_; byp_ = tgtByp_;
            first_ = false;
        }
    }

    float feedNow() const { return feed_; }
    bool tripped() const { return everBad_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            control();
            for (int k = 0; k < m; ++k) sample(inL[i + k], inR[i + k], outL[i + k], outR[i + k]);
            if (bad_) { reset(); everBad_ = true; for (int k = 0; k < m; ++k) { outL[i + k] = 0.0f; outR[i + k] = 0.0f; } }
            i += m;
        }
    }

private:
    void control()
    {
        const bool bd = s_.bend;
        for (int k = 0; k < 3; ++k)
        {
            int slot = k;
            if (bd && s_.bGen == 1) slot = 2 - k;          // backwards: the tray runs slot 3 first
            order_[k] = slot;
        }
        // device controls: device j runs the type / amount of slot order_[j]
        for (int j = 0; j < 3; ++j)
        {
            const int sl = order_[j];
            for (int c = 0; c < 2; ++c) dev_[c][j].control(s_.type[sl], s_.amt[sl], 0.0f, chunkSec_);
        }
        bGnaw_ = bd ? clamp127(s_.bGnaw) / 127.0f : 0.0f;
        bHiss_ = bd ? clamp127(s_.bHiss) / 127.0f : 0.0f;
        bSkin_ = bd ? clamp127(s_.bSkin) / 127.0f : 0.0f;
        bShed_ = bd ? clamp127(s_.bShed) / 127.0f : 0.0f;
        bTwist_ = bd ? clamp127(s_.bTwist) / 127.0f : 0.0f;
        bCoil_ = bd ? clamp127(s_.bCoil) / 127.0f : 0.0f;
        pair_ = bd && s_.bGen == 2;
        tone_ = toneTilt(s_.loopTone);
        if (bCoil_ > 0.0f) { coilPh_ += 0.35f * chunkSec_; coilPh_ -= std::floor(coilPh_); }
        if (bShed_ > 0.0f)
        {
            if (--shedHold_ <= 0)
            {
                shedS_ ^= shedS_ << 13; shedS_ ^= shedS_ >> 17; shedS_ ^= shedS_ << 5;
                const float u = (float)(shedS_ >> 8) * (1.0f / 16777216.0f);
                shedTgt_ = u < bShed_ * 0.7f ? 0.0f : 1.0f;
                shedHold_ = (int)((0.02f + 0.18f * (float)((shedS_ >> 3) & 255) / 255.0f) / chunkSec_);
            }
        }
        else { shedTgt_ = 1.0f; }
    }

    inline float rnd()
    {
        noiseS_ ^= noiseS_ << 13; noiseS_ ^= noiseS_ >> 17; noiseS_ ^= noiseS_ << 5;
        return (float)(int32_t)noiseS_ * (1.0f / 2147483648.0f);
    }

    inline float chain(int c, float s)
    {
        Device* d = dev_[c];
        if (pair_)
        {
            const float t1 = d[0].run(s);
            return 0.7f * (d[1].run(t1) + d[2].run(t1));
        }
        float t = d[0].run(s);
        t = d[1].run(t);
        return d[2].run(t);
    }

    inline void sample(float inL, float inR, float& outL, float& outR)
    {
        // smoothing of the gains (per sample, shared by both channels)
        lvl_ += cGain_ * (tgtLvl_ - lvl_);
        dry_ += cGain_ * (tgtDry_ - dry_);
        wet_ += cGain_ * (tgtWet_ - wet_);
        feed_ += cGain_ * (tgtFeed_ - feed_);
        delay_ += cDelay_ * (tgtDelay_ - delay_);
        if (byp_ < tgtByp_) byp_ = std::min(tgtByp_, byp_ + cByp_);
        else if (byp_ > tgtByp_) byp_ = std::max(tgtByp_, byp_ - cByp_);
        shedGate_ += cGate_ * (shedTgt_ - shedGate_);

        const float in[2] = { inL, inR };
        float out[2];
        const float nz = s_.noise ? kNoiseAmp : 0.0f;
        const float n1 = (nz > 0.0f ? nz * rnd() : 0.0f);                                          // one noise sample for both sides (mono stays mono)
        const float n2 = (bHiss_ > 0.0f ? rnd() : 0.0f);
        const float hz = bHiss_ > 0.0f ? 3.0e-4f * bHiss_ * bHiss_ + 3.0e-6f * bHiss_ : 0.0f;     // up to about -70 dBFS
        float rNew[2];
        for (int c = 0; c < 2; ++c)
        {
            const float x = in[c];
            float fbv = rd_[c];
            if (bTwist_ > 0.0f) fbv += bTwist_ * (rd_[1 - c] - rd_[c]);
            float snd = x + feed_ * fbv;
            if (nz > 0.0f) snd += n1;
            if (hz > 0.0f) snd += hz * n2;
            if (bSkin_ > 0.0f)
            {   // Skin: lopsided clipping. The positive half gets up to 3x gain and the negative half is eased,
                // so the limiter clips one side much harder (even harmonics) at normal levels. A 20 Hz DC
                // blocker then removes the mean the lopsided clip leaves. Skin 0 skips all of this.
                snd *= snd > 0.0f ? 1.0f + 2.0f * bSkin_ : 1.0f - 0.4f * bSkin_;
                snd = softLimit(snd, 0.6f, 1.0f);
                const float sy = snd - skDcX_[c] + rSkDc_ * skDcY_[c];
                skDcX_[c] = snd; skDcY_[c] = sy;
                snd = sy;
            }
            else
            {
                skDcX_[c] = skDcY_[c] = 0.0f;
                snd = softLimit(snd, 0.6f, 1.0f);
            }
            if (!(std::fabs(snd) < 16.0f)) { bad_ = true; snd = 0.0f; }
            float r = chain(c, snd);
            r = softLimit(r, 0.6f, 1.0f);
            if (!(std::fabs(r) < 16.0f)) { bad_ = true; r = 0.0f; }
            rNew[c] = r;

            // WET out: DC block at 1.5 Hz (keeps the difference trick deep)
            const float wy = r - wdcX_[c] + rWetDc_ * wdcY_[c];
            wdcX_[c] = r; wdcY_[c] = wy + 1e-20f; wdcY_[c] -= 1e-20f;
            float o = x * dry_ + wy * wet_;
            o *= lvl_;
            o = softLimit(o, 0.7f, 0.93f);
            {   // a clipped lopsided wave has a mean: take it out (1.5 Hz), then a second, gentler limiter keeps the 0.93 ceiling
                const float oy = o - odcX_[c] + rWetDc_ * odcY_[c];
                odcX_[c] = o; odcY_[c] = oy;
                o = softLimit(oy, 0.8f, 0.93f);
            }
            out[c] = byp_ >= 1.0f ? x : (byp_ <= 0.0f ? o : o * (1.0f - byp_) + x * byp_);
        }
        outL = out[0]; outR = out[1];
        // feedback path: tone tilt, gnaw (BENT), DC block, shed gate (BENT), loop delay (with coil wobble)
        for (int c = 0; c < 2; ++c)
        {
            float r = rNew[c];
            if (tone_ != 0.0f)
            {
                toneLp_[c] += aToneLp_ * (r - toneLp_[c]);
                const float hi = r - toneLp_[c];
                if (tone_ > 0.0f) r = toneLp_[c] * (1.0f - 0.5f * tone_) + hi * (1.0f + tone_);     // brighter
                else r = toneLp_[c] + hi * (1.0f + 0.8f * tone_);                                    // darker
            }
            if (bGnaw_ > 0.0f)
            {
                const float bits = 12.0f - 9.0f * bGnaw_;
                const float lev = std::exp2(bits - 1.0f);
                const float q = std::round(r * lev) / lev;
                r += bGnaw_ * (q - r);
            }
            const float dy = r - dcX_[c] + rDc_ * dcY_[c];
            dcX_[c] = r; dcY_[c] = dy;
            r = dy;
            if (bShed_ > 0.0f) r *= shedGate_;
            fbBuf_[c][(size_t)fbW_] = r;
        }
        float d = delay_;
        if (bCoil_ > 0.0f) d *= 1.0f + 0.35f * bCoil_ * fastSin(coilPh_);
        d = std::max(2.0f, std::min(d, (float)kFbRing - 4.0f));
        for (int c = 0; c < 2; ++c)
        {
            float dd = d;
            if (bCoil_ > 0.0f && c == 1) dd = delay_ * (1.0f - 0.35f * bCoil_ * fastSin(coilPh_));
            float p = (float)fbW_ - dd;
            while (p < 0.0f) p += (float)kFbRing;
            const int ip = (int)p;
            const float t = p - (float)ip;
            const float a = fbBuf_[c][(size_t)(ip & (kFbRing - 1))], b = fbBuf_[c][(size_t)((ip + 1) & (kFbRing - 1))];
            rd_[c] = a + (b - a) * t;
        }
        fbW_ = (fbW_ + 1) & (kFbRing - 1);
    }

    Settings s_;
    float fs_ = 48000.0f, chunkSec_ = 0.0003f, cByp_ = 0.005f, cGain_ = 0.001f, cDelay_ = 0.0005f, cGate_ = 0.002f;
    float aToneLp_ = 0.1f, rDc_ = 0.998f, rWetDc_ = 0.9998f, rSkDc_ = 0.997f;
    float skDcX_[2] = { 0, 0 }, skDcY_[2] = { 0, 0 };
    Device dev_[2][3];
    std::vector<float> fbBuf_[2];
    int fbW_ = 0;
    float rd_[2] = { 0, 0 }, toneLp_[2] = { 0, 0 }, dcX_[2] = { 0, 0 }, dcY_[2] = { 0, 0 }, wdcX_[2] = { 0, 0 }, wdcY_[2] = { 0, 0 }, odcX_[2] = { 0, 0 }, odcY_[2] = { 0, 0 };
    float gnawHold_[2] = { 0, 0 };
    int gnawCnt_ = 0;
    float lvl_ = 1, dry_ = 1, wet_ = 0.5f, feed_ = 0, delay_ = 300, byp_ = 0;
    float tgtLvl_ = 1, tgtDry_ = 1, tgtWet_ = 0.5f, tgtFeed_ = 0, tgtDelay_ = 300, tgtByp_ = 0;
    float tone_ = 0;
    float bGnaw_ = 0, bHiss_ = 0, bSkin_ = 0, bShed_ = 0, bTwist_ = 0, bCoil_ = 0;
    bool pair_ = false;
    int order_[3] = { 0, 1, 2 }, slotType_[3] = { -1, -1, -1 };
    uint32_t noiseS_ = 0x1234ABCDu, shedS_ = 1u;
    int shedHold_ = 0;
    float shedGate_ = 1, shedTgt_ = 1, coilPh_ = 0;
    bool first_ = true, bad_ = false, everBad_ = false;
};

}  // namespace bpf
