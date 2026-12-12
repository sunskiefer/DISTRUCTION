// DISTRUCTION -- modulator glue (RANDOM). Calls Mutable Instruments' Marbles DSP (MIT, Copyright (c) Emilie Gillet; third_party/mutable)
// through glue written for DISTRUCTION from the library's own interfaces (not from VCV's GPL module code).
#include "mods.h"

#include <math.h>
#include <string.h>
#include <new>

#include "marbles/random/random_generator.h"
#include "marbles/random/random_stream.h"
#include "marbles/random/t_generator.h"
#include "marbles/random/x_y_generator.h"

namespace mods {

static inline float clamp01(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static inline float clampb(float x) { return x < -1 ? -1 : x > 1 ? 1 : x; }
static const float SYNC_B[13] = {0, 32, 16, 8, 4, 2, 1, 0.5f, 0.25f, 0.125f, 2 / 3.0f, 1 / 3.0f, 1 / 6.0f};

// ------------------------------------------------------------------------------------------------ RANDOM (Marbles)
struct RandomImpl {
  marbles::RandomGenerator rg;
  marbles::RandomStream rs;
  marbles::TGenerator t;
  marbles::XYGenerator xy;
  float ext[CR], master[CR], slave0[CR], slave1[CR];
  bool gates[CR * 2];
  float xyo[CR * 4];
  stmlib::GateFlags noclk[CR];
};

// six scales of DISTRUCTION's own (degrees in semitones, with weights for how often Steps lands on them)
static void load_scales(marbles::XYGenerator &xy) {
  struct S { int n; float cents[8]; uint8_t w[8]; };
  static const S SC[6] = {
      {7, {0, 200, 400, 500, 700, 900, 1100}, {255, 16, 128, 32, 192, 64, 8}},         // major
      {7, {0, 200, 300, 500, 700, 800, 1000}, {255, 16, 128, 32, 192, 64, 8}},         // minor
      {5, {0, 200, 400, 700, 900}, {255, 64, 192, 128, 32}},                           // pentatonic
      {7, {0, 120, 270, 540, 670, 785, 950}, {255, 32, 128, 64, 192, 16, 96}},         // pelog
      {7, {0, 100, 400, 500, 700, 800, 1100}, {255, 32, 160, 64, 192, 48, 16}},        // bhairav
      {7, {0, 100, 400, 600, 700, 800, 1100}, {255, 32, 160, 48, 192, 64, 16}},        // shri
  };
  for (int s = 0; s < 6; s++) {
    marbles::Scale sc;
    sc.Init();
    sc.base_interval = 1.0f;
    sc.num_degrees = SC[s].n;
    for (int d = 0; d < SC[s].n; d++) { sc.degree[d].voltage = SC[s].cents[d] / 1200.0f; sc.degree[d].weight = SC[s].w[d]; }
    xy.LoadScale(s, sc);
    xy.LoadScale(3, s, sc);          // Y too, so its quantizer never reads an empty table
  }
}

void Random::init(float sr, uint32_t seed) {
  void *m = operator new(sizeof(RandomImpl));
  impl = new (m) RandomImpl();
  RandomImpl &R = *impl;
  R.rg.Init(seed);
  R.rs.Init(&R.rg);
  R.t.Init(&R.rs, sr);
  R.xy.Init(&R.rs, sr);
  load_scales(R.xy);
  for (int i = 0; i < CR; i++) R.noclk[i] = stmlib::GATE_FLAG_LOW;
}

void Random::destroy() {
  if (impl) { impl->~RandomImpl(); operator delete(impl); impl = nullptr; }
}

void Random::process(const RandomIn &in) {
  RandomImpl &R = *impl;
  static const marbles::TGeneratorModel TM[3] = {marbles::T_GENERATOR_MODEL_COMPLEMENTARY_BERNOULLI,
                                                 marbles::T_GENERATOR_MODEL_CLUSTERS, marbles::T_GENERATOR_MODEL_DRUMS};
  static const marbles::TGeneratorRange TR[3] = {marbles::T_GENERATOR_RANGE_0_25X, marbles::T_GENERATOR_RANGE_1X,
                                                 marbles::T_GENERATOR_RANGE_4X};
  static const float RBASE[3] = {0.5f, 2.0f, 8.0f};
  static const int YDIV[12][2] = {{1, 64}, {1, 48}, {1, 32}, {1, 24}, {1, 16}, {1, 12}, {1, 8}, {1, 6}, {1, 4}, {1, 3},
                                   {1, 2}, {1, 1}};
  int tr = in.t_range < 0 ? 0 : in.t_range > 2 ? 2 : in.t_range;
  float rate_st = (clamp01(in.rate) - 0.5f) * 96.0f;
  if (in.sync > 0 && in.sync < 13 && in.bpm > 1.0f) {        // SYNC: the T clock at the song tempo's division
    float hz = in.bpm / 60.0f / SYNC_B[in.sync];
    rate_st = 12.0f * log2f(hz / RBASE[tr]);
  }
  R.t.set_model(TM[in.t_mode < 0 ? 0 : in.t_mode > 2 ? 2 : in.t_mode]);
  R.t.set_range(TR[tr]);
  R.t.set_rate(rate_st);
  R.t.set_bias(clamp01(in.t_bias));
  R.t.set_jitter(clamp01(in.jitter));
  R.t.set_deja_vu(in.t_dv ? clamp01(in.deja_vu) : 0.0f);
  int len = 1 + (int)(clamp01(in.length) * 15.99f);
  R.t.set_length(len);
  R.t.set_pulse_width_mean(0.5f);
  R.t.set_pulse_width_std(0.0f);
  marbles::Ramps ramps;
  ramps.external = R.ext; ramps.master = R.master; ramps.slave[0] = R.slave0; ramps.slave[1] = R.slave1;
  R.t.Process(false, R.noclk, ramps, R.gates, CR);
  marbles::GroupSettings x, y;
  x.control_mode = (marbles::ControlMode)(in.x_mode < 0 ? 0 : in.x_mode > 2 ? 2 : in.x_mode);
  x.voltage_range = (marbles::VoltageRange)(in.x_range < 0 ? 0 : in.x_range > 2 ? 2 : in.x_range);
  x.register_mode = false;
  x.register_value = 0.0f;
  x.spread = clamp01(in.spread);
  x.bias = clamp01(in.x_bias);
  x.steps = clamp01(in.steps);
  x.deja_vu = in.x_dv ? clamp01(in.deja_vu) : 0.0f;
  x.scale_index = in.scale < 0 ? 0 : in.scale > 5 ? 5 : in.scale;
  x.length = len;
  x.ratio.p = 1; x.ratio.q = 1;
  y = x;
  y.control_mode = marbles::CONTROL_MODE_IDENTICAL;
  y.voltage_range = marbles::VOLTAGE_RANGE_FULL;
  y.spread = 0.5f; y.bias = 0.5f; y.steps = 0.0f;
  int yd = in.y_div < 0 ? 0 : in.y_div > 11 ? 11 : in.y_div;
  y.ratio.p = YDIV[yd][0]; y.ratio.q = YDIV[yd][1];
  ramps.external = R.ext; ramps.master = R.master; ramps.slave[0] = R.slave0; ramps.slave[1] = R.slave1;
  R.xy.Process(marbles::CLOCK_SOURCE_INTERNAL_T1_T2_T3, x, y, R.noclk, ramps, R.xyo, CR);
  bool t1 = false, t3 = false, t2 = false;
  for (int i = 0; i < CR; i++) { t1 |= R.gates[i * 2]; t3 |= R.gates[i * 2 + 1]; t2 |= R.master[i] < 0.5f; }
  out[0] = t1 ? 1.0f : 0.0f;
  out[1] = t2 ? 1.0f : 0.0f;
  out[2] = t3 ? 1.0f : 0.0f;
  const float *v = &R.xyo[(CR - 1) * 4];
  out[3] = clampb(v[3] / 5.0f);                               // Y: -5..+5 V -> -1..+1
  out[4] = clampb(v[0] / 5.0f);                               // X1..X3: the X RANGE's volts, /5
  out[5] = clampb(v[1] / 5.0f);
  out[6] = clampb(v[2] / 5.0f);
}

}  // namespace mods
