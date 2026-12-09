// DSP tests for src/bipolar_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
//
// Measures the core effect (DRY / WET unity points, WET - polarity, the difference trick's null depth, the FEED level
// where a fuzz loop starts to oscillate, oscillation pitch against the loop delay, device behaviour), checks Bend Off
// bit-exactness and mono compatibility, renders every factory program, stresses the loop at maximum FEED for 60 s with
// and without input (finite, under 0.95, no DC) and times three slots on.
#include "bipolar_map.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <string>
#include <functional>
#include <vector>

using namespace bpf;
using bpp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    Run() { e.prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) a[k] = f(i + k);
            e.set(g(i));
            e.process(a.data(), a.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    void feed(int n, const std::function<float(int)>& f, const Settings& s) { feed(n, f, [&](int) { return s; }); }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to && i < (int)L.size(); ++i) { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    double mean() const { double s = 0; for (size_t i = 0; i < L.size(); ++i) s += L[i]; return s / std::max<size_t>(1, L.size()); }
    bool finite() const
    {
        for (size_t i = 0; i < L.size(); ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) return false;
        return true;
    }
};

static Settings base()
{
    Settings s = bpp::toSettings(kDef);
    s.feed = 0; s.dry = 0; s.wet = 100;
    for (int k = 0; k < 3; ++k) s.type[k] = kOff;
    return s;
}
static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static std::function<float(int)> silence() { return [](int) { return 0.0f; }; }
static float noiseAt(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }
static std::function<float(int)> pluck(float amp = 0.45f)
{
    return [=](int i) {
        static const float notes[4] = { 110.0f, 146.83f, 196.0f, 130.81f };
        const int per = (int)FS / 2;
        const int n = i / per;
        const float t = (float)(i % per) / FS;
        float ph = std::fmod(notes[n & 3] * t, 1.0f);
        return amp * (2.0f * ph - 1.0f) * std::exp(-t * 5.0f);
    };
}
static double db(double x) { return 20.0 * std::log10(x + 1e-12); }
// frequency of a tone by upward zero crossings
static double freqOf(const std::vector<float>& x, int from, int to)
{
    int zc = 0; int first = -1, last = -1;
    for (int i = from + 1; i < to; ++i)
        if (x[(size_t)i - 1] < 0.0f && x[(size_t)i] >= 0.0f) { if (first < 0) first = i; last = i; ++zc; }
    if (zc < 3) return 0.0;
    return (double)(zc - 1) * FS / (double)(last - first);
}
static double goertzel(const std::vector<float>& x, int from, int to, double hz)
{
    double re = 0, im = 0;
    for (int i = from; i < to; ++i) { const double ph = 2.0 * 3.14159265358979 * hz * i / FS; re += x[(size_t)i] * std::cos(ph); im += x[(size_t)i] * std::sin(ph); }
    return std::sqrt(re * re + im * im) / (to - from);
}
static double peakHz(const std::vector<float>& x, int from, int to, double lo, double hi)
{
    double best = 0, bh = 0;
    for (double h = lo; h <= hi; h += 1.0) { const double g = goertzel(x, from, to, h); if (g > best) { best = g; bh = h; } }
    return bh;
}
static bool same(const Run& a, const Run& b)
{
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) return false;
    return true;
}

int main()
{
    std::printf("== Bipolar Feedback DSP tests (fs %.0f)\n", FS);

    // ---- 1. unity points and polarity ---------------------------------------------------------------------------
    {
        Settings s = base(); s.wet = 0; s.dry = 100;
        Run r; r.feed((int)FS, sine(440, 0.3f), s);
        const double g = db(r.rms((int)(0.3 * FS), (int)FS) / (0.3 / std::sqrt(2.0)));
        std::printf("-- DRY at 2 o'clock (100): %+.2f dB\n", g);
        CHECK(std::fabs(g) < 0.5, "DRY unity point %.2f dB", g);
        s = base(); s.dry = 0; s.wet = 100;
        Run w; w.feed((int)FS, sine(440, 0.3f), s);
        const double gw = db(w.rms((int)(0.3 * FS), (int)FS) / (0.3 / std::sqrt(2.0)));
        std::printf("-- WET at 2 o'clock (100), slots off: %+.2f dB\n", gw);
        CHECK(std::fabs(gw) < 0.5, "WET unity point %.2f dB", gw);
        s.wetNeg = true;
        Run wn; wn.feed((int)FS, sine(440, 0.3f), s);
        double corr = 0, e1 = 0, e2 = 0;
        for (int i = (int)(0.3 * FS); i < (int)FS; ++i) { const double a = sine(440, 0.3f)(i); corr += a * wn.L[(size_t)i]; e1 += a * a; e2 += (double)wn.L[(size_t)i] * wn.L[(size_t)i]; }
        std::printf("-- WET - polarity: correlation with the input %.3f\n", corr / std::sqrt(e1 * e2));
        CHECK(corr / std::sqrt(e1 * e2) < -0.99, "WET - must invert the phase");
    }

    // ---- 2. the difference trick: a clean wire, WET - and DRY matched --------------------------------------------
    {
        for (int pass = 0; pass < 2; ++pass)
        {
            Settings s = base(); s.dry = 100; s.wet = 100; s.wetNeg = true; s.noise = pass == 1;
            Run r; r.feed((int)(2 * FS), sine(440, 0.3f), s);
            const double inr = 0.3 / std::sqrt(2.0);
            const double nul = db(r.rms((int)(1.0 * FS), (int)(2 * FS)) / inr);
            std::printf("-- difference trick (all slots Off, WET - = DRY, noise floor %s): null %.1f dB\n", pass ? "on" : "off", nul);
            CHECK(nul < -45.0, "null depth %.1f dB", nul);
        }
        // a band-pass in the loop at the input's pitch: the fundamental goes
        Settings s = base(); s.dry = 100; s.wet = 100; s.wetNeg = true; s.type[0] = kFilter;
        float bestAmt = 0, bestDb = 0;
        for (float a = 40; a <= 100; a += 0.5f)
        {
            s.amt[0] = a;
            Run r; r.feed((int)(1.0 * FS), sine(440, 0.3f), s);
            const double lv = db(r.rms((int)(0.5 * FS), (int)FS) / (0.3 / std::sqrt(2.0)));
            if (a == 40 || lv < bestDb) { bestDb = (float)lv; bestAmt = a; }
        }
        std::printf("-- difference with a band-pass in the loop: the 440 Hz fundamental drops to %.1f dB at Amount %.1f (%.0f Hz)\n", bestDb, bestAmt, filterHz(bestAmt));
        CHECK(bestDb < -18.0, "the filter must remove the fundamental (%.1f dB)", bestDb);
    }

    // ---- 3. oscillation onset of a fuzz loop, and the pitch against the loop delay ---------------------------------
    {
        Settings s = base(); s.dry = 0; s.wet = 100; s.type[0] = kFuzz; s.amt[0] = 50;
        int onset = -1;
        std::printf("-- fuzz loop (slot 1 = Fuzz 50, no input, noise floor on): FEED -> output level after 4 s\n   ");
        for (int f = 0; f <= 127; f += 8)
        {
            s.feed = (float)f;
            Run r; r.feed((int)(4 * FS), silence(), s);
            const double lv = db(r.rms((int)(3 * FS), (int)(4 * FS)));
            std::printf("%d:%.0f  ", f, lv);
            if (onset < 0 && lv > -40.0) onset = f;
        }
        std::printf("\n   self-oscillation starts at FEED %d (of 127)\n", onset);
        CHECK(onset >= 56 && onset <= 104, "the fuzz loop should start to oscillate around noon..2 o'clock (%d)", onset);
        s.feed = 120;
        const float dl[] = { 20, 45, 70, 100 };
        double prev = 1e9;
        for (float d : dl)
        {
            s.loopDelay = d;
            Run r; r.feed((int)(4 * FS), silence(), s);
            const double f0 = freqOf(r.L, (int)(2 * FS), (int)(4 * FS));
            std::printf("-- loop delay %.1f ms: oscillation at %.0f Hz (1/delay = %.0f Hz)\n", loopDelayMs(d), f0, 1000.0 / loopDelayMs(d));
            CHECK(f0 > 0.0, "the loop must oscillate with no input at FEED 120");
            CHECK(std::fabs(f0 - prev) > 0.0 || prev > 1e8, "the pitch should follow the loop delay");
            prev = f0;
        }
    }

    // ---- 4. devices: pitch ratio, delay time ---------------------------------------------------------------------
    {
        Settings s = base(); s.type[0] = kPitch; s.amt[0] = 127;
        Run r; r.feed((int)(2 * FS), sine(440, 0.3f), s);
        const double f2 = peakHz(r.L, (int)(1 * FS), (int)(2 * FS), 700, 1000);
        s.amt[0] = 0;
        Run r2; r2.feed((int)(2 * FS), sine(440, 0.3f), s);
        const double f05 = peakHz(r2.L, (int)(1 * FS), (int)(2 * FS), 150, 350);
        std::printf("-- Pitch device: 440 Hz at Amount 127 -> %.1f Hz (x2), at 0 -> %.1f Hz (x0.5)\n", f2, f05);
        CHECK(std::fabs(f2 - 880.0) < 25.0 && std::fabs(f05 - 220.0) < 6.0, "pitch ratios");
        s = base(); s.type[0] = kDelay; s.amt[0] = 64;
        Run d; d.feed((int)FS, [](int i) { return i == 100 ? 0.5f : 0.0f; }, s);
        int first = -1;
        for (int i = 400; i < (int)FS; ++i) if (std::fabs(d.L[(size_t)i]) > 0.1f) { first = i; break; }
        const double ms = (first - 100) / (double)FS * 1000.0;
        std::printf("-- Delay device at Amount 64: first echo after %.0f ms (expect %.0f)\n", ms, delayMs(64));
        CHECK(std::fabs(ms - delayMs(64)) < 3.0, "delay time");
    }

    // ---- 5. Bend Off bit-identical; mono compatible -----------------------------------------------------------------
    {
        Settings s = bpp::toSettings(kDef);
        Run a; a.feed((int)(3 * FS), pluck(), s);
        Settings t = s; t.bCoil = 90; t.bGnaw = 90; t.bHiss = 90; t.bSkin = 90; t.bShed = 90; t.bTwist = 90; t.bGen = 2;   // bend knobs up, Bend still off
        Run b; b.feed((int)(3 * FS), pluck(), t);
        CHECK(same(a, b), "Bend Off must be bit-identical");
        Settings u = s; u.bend = true;          // Bend on with every bend at zero
        Run c; c.feed((int)(3 * FS), pluck(), u);
        CHECK(same(a, c), "Bend on with every bend at zero must be bit-identical");
        bool mono = true;
        for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != a.R[i]) mono = false;
        CHECK(mono, "a mono input must stay identical on both sides");
        std::printf("-- Bend Off bit-identical: %s; mono in = mono out: %s\n", same(a, b) && same(a, c) ? "yes" : "NO", mono ? "yes" : "NO");
    }

    // ---- 6. Init: level against bypass, not oscillating --------------------------------------------------------------
    {
        Settings s = bpp::toSettings(kDef);
        Run r; r.feed((int)(8 * FS), pluck(), s);
        double ei = 0, eo = 0;
        for (int i = (int)FS; i < (int)(8 * FS); ++i) { const double x = pluck()(i); ei += x * x; eo += (double)r.L[(size_t)i] * r.L[(size_t)i]; }
        const double dbl = 10.0 * std::log10(eo / ei);
        std::printf("-- Init on a plucked saw: %+.2f dB against the input (RMS), peak %.2f\n", dbl, r.peak());
        CHECK(std::fabs(dbl) < 2.5, "Init level");
        Run q; q.feed((int)(4 * FS), silence(), s);
        std::printf("   Init with no input: %.0f dBFS (must stay quiet, not oscillate)\n", db(q.rms((int)(3 * FS), (int)(4 * FS))));
        CHECK(q.rms((int)(3 * FS), (int)(4 * FS)) < 0.003f, "Init must not self-oscillate");
    }

    // ---- 7. every factory program -------------------------------------------------------------------------------------
    {
        std::printf("-- factory programs (plucked saw, then silence): rms dB, peak\n");
        for (const bpp::ProgDef& pd : bpp::programs())
        {
            float v[bpp::kNumParams];
            for (int i = 0; i < bpp::kNumParams; ++i) v[i] = kDef[i];
            for (const bpp::KV& x : pd.kv) v[x.p] = x.v;
            Settings s = bpp::toSettings(v);
            Run r; r.feed((int)(8 * FS), pluck(), s);
            Run q; q.feed((int)(8 * FS), silence(), s);
            const bool drone = std::string(pd.name).find("Drone") != std::string::npos || std::string(pd.name) == "Bent: Venom Drone";
            std::printf("   %-18s %6.1f dB  peak %.2f   (no input: %6.1f dB)\n", pd.name, db(r.rms((int)FS, (int)(8 * FS))), r.peak(), db(q.rms((int)(4 * FS), (int)(8 * FS))));
            CHECK(r.finite() && r.peak() < 0.95f, "%s: finite and under 0.95", pd.name);
            CHECK(r.rms((int)FS, (int)(8 * FS)) > 0.01f, "%s: not silent", pd.name);
            if (drone) CHECK(q.rms((int)(4 * FS), (int)(8 * FS)) > 0.01f, "%s: a drone must start with no input", pd.name);
        }
    }

    // ---- 8. the loop at maximum FEED: 60 s, every device alone in all three slots, both signs, with and without input,
    //         bends at maximum
    {
        double worstPeak = 0, worstDc = 0;
        int runs = 0;
        for (int t = 1; t < kNumDev; ++t)
            for (int neg = 0; neg < 2; ++neg)
                for (int withIn = 0; withIn < 2; ++withIn)
                {
                    Settings s = base(); s.dry = 100; s.wet = 127; s.feed = 127; s.feedNeg = neg == 1; s.loopDelay = (t * 17) % 127;
                    for (int k = 0; k < 3; ++k) { s.type[k] = t; s.amt[k] = 127; }
                    if (t == kFilter) { s.amt[0] = 60; s.amt[1] = 75; s.amt[2] = 90; }
                    const bool bent = (t % 2 == 0);
                    if (bent) { s.bend = true; s.bCoil = s.bGnaw = s.bHiss = s.bSkin = s.bShed = s.bTwist = 127; s.bGen = t % 3; }
                    const int secs = (t == kFuzz || t == kReverb || t == kPhaser) ? 60 : 20;
                    Run r; r.feed((int)(secs * FS), withIn ? pluck(0.9f) : silence(), s);
                    const double pk = r.peak(), dc = std::fabs(r.mean());
                    worstPeak = std::max(worstPeak, pk); worstDc = std::max(worstDc, dc);
                    ++runs;
                    CHECK(r.finite() && pk < 0.95, "max FEED, device %s x3, neg %d, input %d: peak %.3f", devName(t), neg, withIn, pk);
                    CHECK(dc < 0.05, "max FEED, device %s x3, neg %d, input %d: DC %.4f", devName(t), neg, withIn, dc);
                    CHECK(!r.e.tripped(), "max FEED, device %s: the safety flush must not be needed", devName(t));
                }
        std::printf("-- max FEED stress, %d runs (every device x3 slots, both signs, with / without input, bends at max): worst peak %.3f, worst |DC| %.5f\n", runs, worstPeak, worstDc);
        // the mixed worst case, 60 s
        Settings s = base(); s.dry = 100; s.wet = 127; s.feed = 127; s.loopDelay = 5;
        s.type[0] = kFuzz; s.amt[0] = 127; s.type[1] = kFilter; s.amt[1] = 70; s.type[2] = kReverb; s.amt[2] = 127;
        for (int withIn = 0; withIn < 2; ++withIn)
        {
            Run r; r.feed((int)(60 * FS), withIn ? pluck(0.9f) : silence(), s);
            std::printf("   Fuzz + Filter + Reverb, FEED max, 60 s %s: peak %.3f, mean %.6f\n", withIn ? "with input" : "no input", r.peak(), r.mean());
            CHECK(r.finite() && r.peak() < 0.95, "60 s mixed worst case: peak %.3f", r.peak());
        }
    }

    // ---- 9. random parameter stress ---------------------------------------------------------------------------------
    {
        uint32_t rs = 12345;
        auto rnd = [&]() { rs = rs * 1664525u + 1013904223u; return (float)(rs >> 8) / 16777216.0f; };
        Run r;
        r.feed((int)(30 * FS), [&](int i) { return 0.5f * noiseAt(i) * (((i / 24000) & 1) ? 1.0f : 0.1f); }, [&](int i) {
            static Settings s = bpp::toSettings(kDef);
            if (i % 2048 == 0)
            {
                float v[bpp::kNumParams];
                for (int k = 0; k < bpp::kNumParams; ++k) v[k] = kDef[k];
                v[bpp::kFeed] = rnd() * 127; v[bpp::kWet] = rnd() * 127; v[bpp::kDry] = rnd() * 127; v[bpp::kLevel] = rnd() * 127;
                v[bpp::kFeedPol] = rnd() > 0.5f; v[bpp::kWetPol] = rnd() > 0.5f; v[bpp::kEngage] = rnd() > 0.1f;
                for (int k = 0; k < 3; ++k) { v[bpp::kSlot1 + 2 * k] = (float)(int)(rnd() * 9.99f); v[bpp::kAmt1 + 2 * k] = rnd() * 127; }
                v[bpp::kLoopDelay] = rnd() * 127; v[bpp::kLoopTone] = rnd() * 127; v[bpp::kNoise] = rnd() > 0.5f;
                v[bpp::kBend] = rnd() > 0.5f; v[bpp::kBCoil] = rnd() * 127; v[bpp::kBGnaw] = rnd() * 127; v[bpp::kBHiss] = rnd() * 127;
                v[bpp::kBSkin] = rnd() * 127; v[bpp::kBShed] = rnd() * 127; v[bpp::kBTwist] = rnd() * 127; v[bpp::kBRoute] = (float)(int)(rnd() * 2.99f);
                s = bpp::toSettings(v);
            }
            return s;
        });
        std::printf("-- 30 s random parameter stress: peak %.3f, finite %s\n", r.peak(), r.finite() ? "yes" : "NO");
        CHECK(r.finite() && r.peak() < 0.95f, "random stress");
    }

    // ---- 10. engage: true bypass --------------------------------------------------------------------------------------
    {
        Settings s = bpp::toSettings(kDef); s.engage = false;
        Run r; r.feed((int)FS, pluck(), s);
        bool exact = true;
        for (int i = 0; i < (int)FS; ++i) if (r.L[(size_t)i] != pluck()(i)) exact = false;
        std::printf("-- bypass bit-exact: %s\n", exact ? "yes" : "NO");
        CHECK(exact, "bypass must be bit-exact");
    }

    // ---- 11. CPU --------------------------------------------------------------------------------------------------------
    {
        const char* names[2] = { "Fuzz + Phaser + Reverb (Init)", "Reverb x3, FEED 100, bends on" };
        for (int k = 0; k < 2; ++k)
        {
            Settings s = bpp::toSettings(kDef);
            if (k == 1) { for (int j = 0; j < 3; ++j) { s.type[j] = kReverb; s.amt[j] = 100; } s.feed = 100; s.bend = true; s.bCoil = s.bGnaw = s.bShed = s.bTwist = 100; }
            Run r;
            const auto t0 = std::chrono::steady_clock::now();
            r.feed((int)(20 * FS), pluck(), s);
            const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::printf("-- CPU on this PC, %s: %.2f %% of one core (20 s rendered in %.2f s)\n", names[k], sec / 20.0 * 100.0, sec);
        }
    }

    if (fails) { std::printf("\n%d FAILED\n", fails); return 1; }
    std::printf("\nall DSP tests passed\n");
    return 0;
}
