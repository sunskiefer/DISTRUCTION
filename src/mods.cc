// DISTRUCTION -- modulator glue (LFO). Own code.
#include "mods.h"

#include <math.h>
#include <string.h>
#include <new>


namespace mods {

static inline float clamp01(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static inline float clampb(float x) { return x < -1 ? -1 : x > 1 ? 1 : x; }
static const float SYNC_B[13] = {0, 32, 16, 8, 4, 2, 1, 0.5f, 0.25f, 0.125f, 2 / 3.0f, 1 / 3.0f, 1 / 6.0f};

// ------------------------------------------------------------------------------------------------ LFO
void Lfo::process(const LfoIn &in, float sr) {
  float dt = (float)CR / sr;
  float hz = 0.05f * powf(2.0f, clamp01(in.freq) * 10.0f);         // 0.05 .. 51 Hz
  if (in.slow) hz *= 0.1f;
  bool synced = in.sync > 0 && in.sync < 13 && in.bpm > 1.0f;
  if (synced) hz = in.bpm / 60.0f / SYNC_B[in.sync];
  if (in.reset) ph = 0;
  if (synced && in.playing && in.ppq >= 0) {                        // locked to the song position while it plays
    double p = in.ppq / SYNC_B[in.sync];
    ph = p - floor(p);
  } else {
    ph += hz * dt;
    ph -= floor(ph);
  }
  float p = (float)ph;
  float pw = 0.02f + 0.96f * clamp01(in.pw);
  float w[6];
  w[0] = sinf(6.2831853f * p);
  w[1] = p < 0.5f ? 4.0f * p - 1.0f : 3.0f - 4.0f * p;
  w[2] = 2.0f * p - 1.0f;
  w[3] = 1.0f - 2.0f * p;
  w[4] = p < pw ? 1.0f : -1.0f;
  w[5] = sinf(6.2831853f * (floorf(p * 8.0f) + 0.5f) / 8.0f);      // stepped: an 8-step staircase of the sine
  // S&H: above zero, the waves are sampled n times per cycle (2 .. 64) and held
  if (in.sample > 0.01f) {
    int n = 2 + (int)((1.0f - clamp01(in.sample)) * 62.0f);
    int q = (int)(p * n);
    if (q != last_q) { last_q = q; for (int i = 0; i < 6; i++) held[i] = w[i]; }
    for (int i = 0; i < 6; i++) w[i] = held[i];
  } else {
    last_q = -1;
  }
  float off = clamp01(in.offset) * 2.0f - 1.0f, sc = clamp01(in.scale);
  // Smooth: a slew of up to half a cycle
  float k = 1.0f;
  if (in.smooth > 0.001f) {
    float tau = clamp01(in.smooth) * 0.5f / (hz > 0.01f ? hz : 0.01f);
    k = 1.0f - expf(-dt / (tau + 1e-5f));
  }
  for (int i = 0; i < 6; i++) {
    float v = clampb(w[i] * sc + off);
    sm[i] += k * (v - sm[i]);
    out[i] = sm[i];
  }
  out[6] = out[in.wave < 0 ? 0 : in.wave > 5 ? 5 : in.wave];
}

}  // namespace mods
