// DISTRUCTION -- modulator glue (TIDAL). Calls Mutable Instruments' Tides 2 DSP (MIT, Copyright (c) Emilie Gillet; third_party/mutable)
// through glue written for DISTRUCTION from the library's own interface (not from VCV's GPL module code).
#include "mods.h"

#include <math.h>
#include <string.h>
#include <new>

#include "tides2/poly_slope_generator.h"

namespace mods {

static inline float clamp01(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static inline float clampb(float x) { return x < -1 ? -1 : x > 1 ? 1 : x; }
static const float SYNC_B[13] = {0, 32, 16, 8, 4, 2, 1, 0.5f, 0.25f, 0.125f, 2 / 3.0f, 1 / 3.0f, 1 / 6.0f};

// ------------------------------------------------------------------------------------------------ TIDAL (Tides 2)
struct TidalImpl {
  tides2::PolySlopeGenerator gen;
  stmlib::GateFlags flags[CR];
  stmlib::GateFlags prev = stmlib::GATE_FLAG_LOW;
  tides2::PolySlopeGenerator::OutputSample o[CR];
  float sr;
  bool clk_prev = false;
  int clk_count = 0, clk_period = 0;
};

void Tidal::init(float sr) {
  void *m = operator new(sizeof(TidalImpl));
  impl = new (m) TidalImpl();
  impl->gen.Init();
  impl->sr = sr;
}

void Tidal::destroy() {
  if (impl) { impl->~TidalImpl(); operator delete(impl); impl = nullptr; }
}

void Tidal::process(const TidalIn &in) {
  TidalImpl &T = *impl;
  static const float ROOT[3] = {0.125f, 2.0f, 130.81f};     // LOW, MED (control rates) and HIGH (audio) roots, Hz
  int range = in.range < 0 ? 0 : in.range > 2 ? 2 : in.range;
  float st = (clamp01(in.freq) - 0.5f) * 96.0f + in.voct * 60.0f;
  float hz = ROOT[range] * powf(2.0f, st / 12.0f);
  if (in.clock) {                                           // CLOCK patched: its period sets the frequency
    for (int i = 0; i < CR; i++) {
      bool hi = in.clock[i] > 0.5f;
      T.clk_count++;
      if (hi && !T.clk_prev) { if (T.clk_count > 8 && T.clk_count < (int)(T.sr * 20)) T.clk_period = T.clk_count; T.clk_count = 0; }
      T.clk_prev = hi;
    }
    if (T.clk_period > 0) hz = T.sr / T.clk_period;
  } else if (in.sync > 0 && in.sync < 13 && in.bpm > 1.0f) {
    hz = in.bpm / 60.0f / SYNC_B[in.sync];
  }
  float f = hz / T.sr;
  if (f > 0.25f) f = 0.25f;
  for (int i = 0; i < CR; i++) {
    bool g = in.trig && in.trig[i] > 0.5f;
    T.flags[i] = stmlib::ExtractGateFlags(T.prev, g);
    T.prev = T.flags[i];
  }
  static const tides2::RampMode RM[3] = {tides2::RAMP_MODE_AD, tides2::RAMP_MODE_LOOPING, tides2::RAMP_MODE_AR};
  int rm = in.ramp < 0 ? 0 : in.ramp > 2 ? 2 : in.ramp;
  int om = in.output < 0 ? 0 : in.output > 3 ? 3 : in.output;
  T.gen.Render(RM[rm], (tides2::OutputMode)om, range == 2 ? tides2::RANGE_AUDIO : tides2::RANGE_CONTROL, f,
               clamp01(in.slope), clamp01(in.shape), clamp01(in.smooth), clamp01(in.shift), T.flags, nullptr, T.o, CR);
  // Tides 2 writes its outputs as +/-1 (bipolar shapes) or 0..1 (gates, envelopes): taken as they are, then clamped
  for (int c = 0; c < 4; c++) out[c] = clampb(T.o[CR - 1].channel[c]);
}

}  // namespace mods
