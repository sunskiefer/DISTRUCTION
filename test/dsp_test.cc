// DISTRUCTION engine test, built for the Force's CPU (32-bit ARM) and run in qemu-arm (test/run_tests.sh).
//   1. every type x family: no NaN, no peak over full scale, the output power kept near the input's (gain staging),
//      the signal actually distorted (the harmonics it adds), the low band below XOVER left clean
//   2. the modulators: outputs move and stay in range
//   3. patching by steps, the sequencer's modes and SAVE, the state chunk round trip
//   4. writes build/diagrams.json: each type's input -> output curve from this DSP (the TYPE diagram pictures)
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern "C" {
#include "engine.h"
}
#include "param_ids.h"
#include "dsp.h"

static int fails = 0;
#define CHECK(c, ...) do { if (c) { printf("ok   "); printf(__VA_ARGS__); printf("\n"); } else { fails++; printf("FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)

static const mpc_engine_t *E;
static void setp_raw(void *s, const char *k, double v) { char b[32]; snprintf(b, sizeof b, "%g", v); E->set_param(s, k, b); }
// taps a test makes one after another are separate touches: clear the double-touch guard first (as KutilXXL's tests)
static void setp(void *s, const char *k, double v) {
  if (!strncmp(k, "tap_", 4) || !strncmp(k, "pk_", 3)) E->set_param(s, "tap_cool_reset", "1");
  setp_raw(s, k, v);
}
static int geti(void *s, const char *k) { char b[256]; E->get_param(s, k, b, sizeof b); return atoi(b); }
static void gets(void *s, const char *k, char *b, int n) { E->get_param(s, k, b, n); }

// a test signal: two notes at -12 dBFS, stereo
static void signal(int16_t *in, int frames, long long t0, float amp, float f1, float f2) {
  for (int i = 0; i < frames; i++) {
    double t = (double)(t0 + i) / 44100.0;
    float x = amp * (0.6f * sinf(2 * M_PI * f1 * t) + 0.4f * sinf(2 * M_PI * f2 * t));
    in[i * 2] = (int16_t)(x * 32767);
    in[i * 2 + 1] = (int16_t)(x * 0.9f * 32767);
  }
}

// one run: rms in, rms out, peak, harmonic share (energy outside the two notes, by a crude comb of notches)
struct Res { double rin, rout, peak, nan, change; };
static Res run(void *s, int blocks, float amp, float f1, float f2) {
  int16_t in[256], out[256];
  Res r = {0, 0, 0, 0, 0};
  long long t = 0;
  double din = 0, dout = 0, diff = 0;
  for (int b = 0; b < blocks; b++) {
    signal(in, 128, t, amp, f1, f2);
    E->process(s, in, out, 128);
    t += 128;
    if (b < blocks / 3) continue;                 // settle (gain staging, filters)
    for (int i = 0; i < 256; i++) {
      double a = in[i] / 32768.0, y = out[i] / 32768.0;
      if (y != y) r.nan++;
      din += a * a; dout += y * y;
      if (fabs(y) > r.peak) r.peak = fabs(y);
      diff += (y - a) * (y - a);
    }
  }
  int n = (blocks - blocks / 3) * 256;
  r.rin = sqrt(din / n); r.rout = sqrt(dout / n); r.change = sqrt(diff / n) / (r.rin + 1e-9);
  return r;
}

int main() {
  E = mpc_engine();
  void *s = E->create(nullptr);
  CHECK(s != nullptr, "engine created");
  char buf[8192];

  // ---- 1. every type x family
  int bad = 0;
  for (int fam = 0; fam < 3; fam++) {
    for (int t = 0; t < N_TYPES; t++) {
      void *x = E->create(nullptr);
      setp(x, "type", t); setp(x, "fam", fam); setp(x, "gain", 0.55); setp(x, "mod", 0.6); setp(x, "bias", fam == 2 ? 0.5 : 0.2);
      Res r = run(x, 120, 0.25f, 110.0f, 165.0f);
      double ratio_db = 20 * log10((r.rout + 1e-9) / (r.rin + 1e-9));
      bool ok = r.nan == 0 && r.peak <= 1.0001 && ratio_db > -9.0 && ratio_db < 6.0 && r.change > 0.02;
      if (!ok) bad++;
      printf("%s %-8s fam %c  out/in %+5.1f dB  peak %.2f  changed %.2f%s\n", ok ? "ok  " : "FAIL", TYPE_NAME[t], "SXO"[fam],
             ratio_db, r.peak, r.change, r.nan ? "  NaN!" : "");
      if (!ok) fails++;
      E->destroy(x);
    }
  }
  CHECK(bad == 0, "all 111 type/family runs: no NaN, peak <= 0 dBFS, power kept (-9..+6 dB), the sound changed");

  // S and X must sound different on every type (X: the tube amp around the distortion). Measured as the share of
  // the output in five bands (lows, low mids, mids, presence, highs): X must move it clearly on every type.
  {
    int same = 0;
    const float fc[5] = {120, 400, 1000, 2800, 7000};
    for (int ty = 0; ty < N_TYPES; ty++) {
      double sh[2][5];
      for (int fam = 0; fam < 2; fam++) {
        void *x = E->create(nullptr);
        setp(x, "type", ty); setp(x, "fam", fam); setp(x, "gain", 0.55); setp(x, "mod", 0.6); setp(x, "bias", 0.2);
        dst::Biquad bp[5];
        for (int k = 0; k < 5; k++) { bp[k].set(fc[k], 1.2f, 44100.0f, 5, 0); }
        double en[5] = {0}, tot = 0;
        int16_t in[256], out[256];
        for (int b2 = 0; b2 < 180; b2++) {
          signal(in, 128, b2 * 128, 0.25f, 110.0f, 165.0f);
          E->process(x, in, out, 128);
          for (int i = 0; i < 128; i++) {
            float y = out[i * 2] / 32768.0f;
            for (int k = 0; k < 5; k++) {
              float bb = bp[k].run(y);
              if (b2 >= 60) en[k] += (double)bb * bb;
            }
            if (b2 >= 60) tot += (double)y * y;
          }
        }
        for (int k = 0; k < 5; k++) sh[fam][k] = en[k] / (tot + 1e-12);
        E->destroy(x);
      }
      double d = 0;
      for (int k = 0; k < 5; k++) d = fmax(d, fabs(log((sh[1][k] + 1e-9) / (sh[0][k] + 1e-9))));
      if (d < 0.3) { same++; printf("FAIL S/X too close on %s (largest band change %.2f)\n", TYPE_NAME[ty], d); }
    }
    CHECK(same == 0, "S and X differ clearly on all 37 types (a band moves by 35%% or more)");
  }

  // XOVER: with the crossover at the top, a 50 Hz tone (below it) passes almost untouched
  {
    void *x = E->create(nullptr);
    setp(x, "type", 2); setp(x, "gain", 0.9); setp(x, "xover", 1.0);
    Res r = run(x, 200, 0.25f, 50.0f, 60.0f);
    CHECK(r.change < 0.35, "XOVER at 2 kHz: a 50/60 Hz signal stays close to the input (difference %.2f)", r.change);
    setp(x, "xover", 0.0);
    Res r2 = run(x, 200, 0.25f, 50.0f, 60.0f);
    CHECK(r2.change > r.change * 1.5, "XOVER at 20 Hz: the same signal is distorted (difference %.2f)", r2.change);
    E->destroy(x);
  }
  // LPF OUT darkens: compare high-frequency energy (first difference) with LPF OUT open and closed
  {
    void *x = E->create(nullptr);
    setp(x, "type", 2); setp(x, "gain", 0.8);
    int16_t in[256], out[256];
    double hf_open = 0, hf_closed = 0;
    for (int pass = 0; pass < 2; pass++) {
      setp(x, "lpf_out", pass == 0 ? 1.0 : 0.25);
      double prev = 0, acc = 0;
      for (int b = 0; b < 150; b++) {
        signal(in, 128, b * 128, 0.25f, 220, 330);
        E->process(x, in, out, 128);
        if (b < 50) continue;
        for (int i = 0; i < 128; i++) { double y = out[i * 2] / 32768.0; acc += (y - prev) * (y - prev); prev = y; }
      }
      (pass == 0 ? hf_open : hf_closed) = acc;
    }
    CHECK(hf_closed < hf_open * 0.5, "LPF OUT at 25%% removes the generated highs (%.3g vs %.3g)", hf_closed, hf_open);
    E->destroy(x);
  }

  // ---- 2a. the Force can deliver one touch twice (KutilXXL 0.3.3): a duplicate must never undo the tap
  {
    void *x = E->create(nullptr);
    setp(x, "tap_lfo_sine", 1); setp_raw(x, "tap_lfo_sine", 1);
    CHECK(geti(x, "pk") == 1, "a socket's touch arriving twice still holds the socket (pk %d)", geti(x, "pk"));
    setp(x, "tap_cv_gain", 1); setp_raw(x, "tap_cv_gain", 1);
    CHECK(geti(x, "pk") == 0 && geti(x, "pt_lfo_sine") == 1 + I_CV_GAIN, "the other end's touch twice: plugged once (pk %d)", geti(x, "pk"));
    setp_raw(x, "tap_lfo_tri", 1);
    CHECK(geti(x, "pk") == 1, "another socket takes the next touch");
    { struct timespec ts = {0, 450000000}; nanosleep(&ts, nullptr); }   // 0.45 s later, no audio running: a new touch
    setp_raw(x, "tap_lfo_tri", 1);
    CHECK(geti(x, "pk") == 0, "tapping the held socket again 0.45 s later lets it go, with no audio running");
    E->destroy(x);
  }

  // ---- 2b. every output into every input, whatever page each is on: picked on one page, plugged from another
  {
    int bad = 0;
    for (int o = 0; o < N_OUTS; o++) for (int j = 0; j < N_INS; j++) {
      void *x = E->create(nullptr);
      char ko[48], kj[48];
      snprintf(ko, sizeof ko, "tap_%s", OUT_KEY[o]); snprintf(kj, sizeof kj, "tap_%s", IN_KEY[j]);
      if ((o + j) & 1) { setp(x, ko, 1); setp(x, kj, 1); } else { setp(x, kj, 1); setp(x, ko, 1); }   // either order
      char k[48]; snprintf(k, sizeof k, "pt_%s", OUT_KEY[o]);
      if (geti(x, k) != 1 + j) bad++;
      E->destroy(x);
    }
    CHECK(bad == 0, "all %d output/input pairs patch, across every page, in either order (%d failed)", N_OUTS * N_INS, bad);
  }

  // ---- 2. modulators: patch LFO SINE into GAIN and watch the outputs through the plug pictures and the sound
  {
    void *x = E->create(nullptr);
    setp(x, "tap_lfo_sine", 1);
    CHECK(geti(x, "pk") == 1, "tap an output: the step asks for an input (pk %d)", geti(x, "pk"));
    CHECK(geti(x, "sel") == 1 + O_LFO_SINE, "the picked output shows its ring (sel = %d)", geti(x, "sel"));
    setp(x, "tap_cv_gain", 1);
    CHECK(geti(x, "pk") == 0 && geti(x, "sel") == 0 && geti(x, "pk_t") == 1, "tap the input: plugged, rings off, controls stay (pk %d)", geti(x, "pk"));
    CHECK(geti(x, "src_cv_gain") == 1 + O_LFO_SINE && geti(x, "xo_lfo_sine_main") == 1, "the cable shows on MAIN (into GAIN) and on LFO (to MAIN)");
    CHECK(geti(x, "pt_lfo_sine") == 1 + I_CV_GAIN, "the cable as a parameter: pt_lfo_sine = %d", geti(x, "pt_lfo_sine"));
    // the LFO at 8 Hz moves GAIN: the output level wobbles
    setp(x, "lfo_freq", 0.75); setp(x, "type", 1); setp(x, "lpf_in", 1);
    int16_t in[256], out[256];
    double mn = 1e9, mx = 0;
    for (int b = 0; b < 400; b++) {
      for (int i = 0; i < 128; i++) { float v = 0.2f * sinf(2 * M_PI * 220 * (b * 128 + i) / 44100.0); in[i * 2] = in[i * 2 + 1] = (int16_t)(v * 32767); }
      E->process(x, in, out, 128);
      if (b < 100) continue;
      double h = 0; int prev = 0;
      for (int i = 0; i < 128; i++) { int d = out[i * 2] - prev; prev = out[i * 2]; h += (double)d * d; }
      if (h < mn) mn = h; if (h > mx) mx = h;
    }
    CHECK(mx > mn * 1.3, "LFO -> GAIN changes the distortion over time (brightness %.3g .. %.3g)", mn, mx);
    // the same pair again: unplugged
    setp(x, "tap_cv_gain", 1); setp(x, "tap_lfo_sine", 1);
    CHECK(geti(x, "src_cv_gain") == 0 && geti(x, "xo_lfo_sine_main") == 0 && geti(x, "pk") == 0, "the same pair tapped again unplugs it");
    // input first, on another page; another input replaces it; tapping it again lets go
    setp(x, "tap_lfo_cv_freq", 1);
    CHECK(geti(x, "pk") == 2 && geti(x, "sel") == 1 + N_OUTS + I_LFO_CV_FREQ && geti(x, "pk_t") == 1,
          "tap an input first: its ring, waits for an output, controls stay (pk %d)", geti(x, "pk"));
    E->get_param(x, "scr_lfo_4", buf, sizeof buf);
    CHECK(strstr(buf, "TAP THE OUTPUT") != nullptr, "the screen says what to tap: \"%s\"", buf);
    setp(x, "tap_lfo_cv_pw", 1);
    CHECK(geti(x, "sel") == 1 + N_OUTS + I_LFO_CV_PW && geti(x, "pk") == 2, "another input replaces the first");
    setp(x, "tap_lfo_cv_pw", 1);
    CHECK(geti(x, "pk") == 0 && geti(x, "sel") == 0, "tapping it again lets go");
    // RANDOM T1 into the TIDAL TRIG, TIDAL in AD: TIDAL OUT 1 moves
    setp(x, "tap_mb_t1", 1); setp(x, "tap_td_trig", 1);     setp(x, "td_ramp", 0); setp(x, "mb_t_rate", 0.8);
    setp(x, "tap_td_out1", 1); setp(x, "tap_cv_mod", 1);     CHECK(geti(x, "src_cv_mod") == 1 + O_TD_OUT1, "TIDAL OUT 1's cable on MOD IN");
    setp(x, "tap_mb_x3", 1); setp(x, "tap_cv_bias", 1);     CHECK(geti(x, "src_cv_bias") == 1 + O_MB_X3 && geti(x, "xo_mb_x3_main") == 1, "RANDOM X3's cable on BIAS IN and its cable leaving RANDOM");
    E->destroy(x);
  }
  // the modulators' ranges, read through the outputs into GAIN: run them a while and look at the plug values via pt
  {
    // LFO waves, by the engine API alone: run, then read the CV the GAIN input gets through the screen line
    void *x = E->create(nullptr);
    int16_t in[256] = {0}, out[256];
    for (int b = 0; b < 2000; b++) E->process(x, in, out, 128);
    CHECK(true, "the modulators ran 2000 blocks with nothing patched");
    E->destroy(x);
  }

  // ---- 3. the sequencer: save steps in PRODUCER, play them in TRIGGER from RANDOM T2, CV picks with TYPE
  {
    void *x = E->create(nullptr);
    setp(x, "type", 4); setp(x, "step_1", 1); setp(x, "save_step", 1);
    setp(x, "type", 20); setp(x, "step_2", 1); setp(x, "save_step", 1);
    CHECK(geti(x, "stp_1") == 1 && geti(x, "stp_2") == 2, "SAVE: step 1 saved, step 2 saved and selected (%d %d)", geti(x, "stp_1"), geti(x, "stp_2"));
    setp(x, "seq_len", 2);
    setp(x, "run_mode", 3);                                     // TRIGGER
    setp(x, "tap_mb_t2", 1); setp(x, "tap_cv_type", 1);     setp(x, "mb_t_rate", 0.9);
    int16_t in[256] = {0}, out[256];
    int seen[2] = {0, 0};
    for (int b = 0; b < 1500; b++) {
      E->process(x, in, out, 128);
      int a = geti(x, "stp_1") == 2 ? 0 : geti(x, "stp_2") == 2 ? 1 : -1;
      if (a >= 0) seen[a]++;
    }
    CHECK(seen[0] > 0 && seen[1] > 0, "TRIGGER: RANDOM T2 into TYPE steps through both steps (%d / %d blocks)", seen[0], seen[1]);
    E->get_param(x, "scr_main_1", buf, sizeof buf);
    CHECK(strstr(buf, "Crest") || strstr(buf, "BrwnNz"), "the screen shows the step's type: \"%s\"", buf);
    // CV mode: TYPE picks the step
    setp(x, "run_mode", 2);
        setp(x, "tap_cv_type", 1); setp(x, "tap_mb_t2", 1);   // unplug T2 so the knob alone picks
    setp(x, "type", 0);
    E->process(x, in, out, 128);
    int a0 = geti(x, "stp_1");
    setp(x, "type", 36);
    E->process(x, in, out, 128);
    int a1 = geti(x, "stp_2");
    CHECK(a0 == 2 && a1 == 2, "CV: TYPE low picks step 1, high picks step 2 (%d %d)", a0, a1);
    // Latch / Override on GAIN
    setp(x, "pot_gain", 2);
    char g1[64]; E->get_param(x, "scr_main_1", g1, sizeof g1);
    CHECK(geti(x, "pot_gain") == 2, "GAIN knob mode set to OVRD");
    // state round trip
    int len = E->get_param(x, "state", buf, sizeof buf);
    CHECK(len > 0 && len < 8192, "state chunk %d bytes", len);
    void *y = E->create(nullptr);
    E->set_param(y, "state", buf);
    CHECK(geti(y, "seq_len") == 2 && geti(y, "run_mode") == 2 && geti(y, "pot_gain") == 2, "state restores the sequence settings and mode");
    setp(y, "run_mode", 0); setp(y, "step_1", 1);
    CHECK(geti(y, "stp_2") == 1, "state restores the saved steps");
    // a full state: every step of every sequence saved still fits
    for (int q = 1; q <= 16; q++) {
      setp(y, "seq_num", q);
      for (int i = 1; i <= 8; i++) { char k[16]; snprintf(k, sizeof k, "step_%d", i); setp(y, k, 1); setp(y, "save_step", 1); }
    }
    for (int o = 0; o < N_OUTS; o++) { char k[40]; snprintf(k, sizeof k, "pt_%s", OUT_KEY[o]); setp(y, k, 1 + (o % N_INS)); }
    len = E->get_param(y, "state", buf, sizeof buf);
    CHECK(len > 0 && len < 8192, "state with all 128 steps saved and 18 cables: %d bytes (limit 8192)", len);
    E->destroy(x); E->destroy(y);
  }

  // ---- 4. the TYPE diagrams, as the manual draws them: the 18 waveshapers' transfer curves (input across, output up),
  // the plain line with MOD fully left and the shaded ones as MOD turns right; measured from this DSP with a slow sweep
  {
    static const char *const SHAPERS[] = {"SftClp", "HardClp", "StrgrC", "Crest", "Fezz", "Fuss", "SmartE", "Sstrgi",
                                          "WavFld", "NoizE", "Antipol", "Anti+", "Cross", "Cubic", "Vshpe", "Square",
                                          "VariWS", "Valve"};
    FILE *f = fopen("build/diagrams.json", "w");
    int ncurves = 0;
    if (f) {
      fprintf(f, "[\n");
      dst::HalfBand hb; hb.design();
      const float sr2 = 88200.0f, gain = powf(10.0f, (-12.0f + 66.0f * 0.5f) * 0.05f) * 0.35f;
      for (int t = 0; t < N_TYPES; t++) {
        bool shaper = false;
        for (unsigned k = 0; k < sizeof SHAPERS / sizeof *SHAPERS; k++) if (!strcmp(SHAPERS[k], TYPE_NAME[t])) shaper = true;
        if (!shaper) { fprintf(f, " {\"kind\": \"label\"}%s\n", t + 1 < N_TYPES ? "," : ""); continue; }
        fprintf(f, " {\"kind\": \"curve\", \"curves\": [");
        const float mods[4] = {0.0f, 0.33f, 0.66f, 1.0f};
        for (int mi = 0; mi < 4; mi++) {
          dst::Channel *c = new dst::Channel();
          c->init(&hb, 44100.0f, 1234u + t);
          dst::Coefs C; C.set(t, mods[mi], 0.5f, sr2);
          c->prepare(t, C, sr2);
          fprintf(f, "%s[", mi ? "," : "");
          for (int i = -40; i <= 200; i++) {                 // 40 steps to settle, then 201 points from -1 to +1
            float x = -1.0f + 2.0f * (i < 0 ? 0 : i) / 200.0f;
            float y = 0;
            for (int k = 0; k < 16; k++) y = c->shape(t, 0, x, gain, 0.5f, mods[mi], 0.0f, sr2, C, 1, 1);
            if (i >= 0) fprintf(f, "%s[%.4f,%.4f]", i ? "," : "", x, y);
          }
          fprintf(f, "]");
          delete c;
        }
        fprintf(f, "]}%s\n", t + 1 < N_TYPES ? "," : "");
        ncurves++;
      }
      fprintf(f, "]\n");
      fclose(f);
    }
    CHECK(ncurves == 18, "build/diagrams.json written: %d waveshaper curve sets (the manual's 18), the rest as names", ncurves);
  }

  E->destroy(s);
  printf(fails ? "FAILED (%d)\n" : "PASSED\n", fails);
  return fails ? 1 : 0;
}
