// DISTRUCTION -- the three modulators behind the LFO, TIDAL and RANDOM pages.
//   LFO:    own code, with the controls of PlateauXXL's LFO page (Freq, S&H, PW, Smooth, Offset, Scale, Wave, Sync,
//           Slow) and all six waves on jacks.
//   TIDAL:  Mutable Instruments Tides 2's PolySlopeGenerator (MIT, Emilie Gillet), driven by glue written here.
//   RANDOM: Mutable Instruments Marbles' T and X/Y generators (MIT, Emilie Gillet), driven by glue written here.
// They run at a control rate of 44100 / CR Hz; every output is -1..+1 (0..+1 for gates).
#pragma once
#include <stdint.h>

namespace mods {

enum { CR = 8 };                                   // samples per control step

struct LfoIn {
  float freq, sample, pw, smooth, offset, scale;   // knobs 0..1, CV already added
  int wave, sync, slow;
  bool reset;                                      // a rising edge on RESET
  float bpm;                                       // the song tempo (0 = none)
  bool playing;
  double ppq;                                      // song position in beats (-1 = none)
};

struct Lfo {
  double ph = 0;
  float held[6] = {0}, out[7] = {0}, sm[7] = {0};
  int last_q = -1;
  uint32_t rnd = 0x1234567u;
  void process(const LfoIn &in, float sr);
};

struct TidalIn {
  float freq, shape, slope, smooth, shift;          // 0..1 with CV
  float voct;                                        // -1..1 (= -5..+5 V)
  int range, output, ramp, sync;
  const float *trig;                                 // CR gate samples (0 / 1), or null
  const float *clock;                                // CR samples, or null when CLOCK is not patched
  float bpm;
};

struct TidalImpl;
struct Tidal {
  TidalImpl *impl = nullptr;
  float out[4] = {0};
  void init(float sr);
  void destroy();
  void process(const TidalIn &in);
};

struct RandomIn {
  float rate, t_bias, jitter, deja_vu, length, spread, x_bias, steps;   // 0..1 with CV
  int t_mode, t_range, y_div, x_mode, x_range, scale, sync, t_dv, x_dv;
  float bpm;
};

struct RandomImpl;
struct Random {
  RandomImpl *impl = nullptr;
  float out[7] = {0};                                // T1 T2 T3 Y X1 X2 X3
  void init(float sr, uint32_t seed);
  void destroy();
  void process(const RandomIn &in);
};

}  // namespace mods
