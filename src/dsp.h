// DISTRUCTION -- the distortion engine, written from the Ohmicide Eurorack manual (firmware 1.1.2):
//   Functions: XOVER -> LPF IN -> BIAS / GAIN -> TYPE (37) x FAM (S / X / O) with MOD -> DC removal -> LPF OUT ->
//              automatic gain staging (output power = input power), true stereo, the low band left unprocessed.
//   References: each distortion's curve, what MOD does, which types use MOD and BIAS.
// Own code (PolyForm Noncommercial 1.0.0); no Ohm Force code. Runs at 44.1 kHz (the MPC engine contract), with the
// distortion itself at 2x oversampling.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

namespace dst {

static const float PI = 3.14159265358979f;
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float sgn(float x) { return x < 0.0f ? -1.0f : 1.0f; }
static inline float ftanh(float x) {           // fast tanh (Pade 3/2), clamped: exact sign, |err| < 2.5e-2
  if (x > 3.0f) return 1.0f;
  if (x < -3.0f) return -1.0f;
  float x2 = x * x;
  return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}
static inline float fsin(float x) {            // fast sine, any x: range-reduced, 7th order, |err| < 2e-4
  x *= 0.15915494f;                            // turns
  x -= floorf(x + 0.5f);                       // -0.5 .. 0.5
  x *= 6.28318531f;                            // -pi .. pi
  if (x > 1.57079633f) x = 3.14159265f - x;
  else if (x < -1.57079633f) x = -3.14159265f - x;
  float x2 = x * x;
  return x * (1.0f - x2 * (0.16666667f - x2 * (0.00833333f - x2 * 0.00019841f)));
}
static inline float fcos(float x) { return fsin(x + 1.57079633f); }
static inline float soft(float x) { float y = ftanh(x); return y; }

struct Rng {
  uint32_t s = 0x9e3779b9u;
  inline uint32_t u() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
  inline float bi() { return (float)(int32_t)u() * (1.0f / 2147483648.0f); }   // -1..1
  inline float uni() { return (u() >> 8) * (1.0f / 16777216.0f); }               // 0..1
};

// RBJ biquad, transposed direct form II
struct Biquad {
  float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
  void lp(float f, float q, float sr) { set(f, q, sr, 0); }
  void hp(float f, float q, float sr) { set(f, q, sr, 1); }
  void set(float f, float q, float sr, int kind, float gain_db = 0) {
    f = clampf(f, 5.0f, sr * 0.49f);
    float w = 2 * PI * f / sr, c = cosf(w), s = sinf(w), al = s / (2 * q);
    float A = powf(10.0f, gain_db / 40.0f);
    float n0, n1, n2, d0, d1, d2;
    if (kind == 0) { n0 = (1 - c) / 2; n1 = 1 - c; n2 = n0; d0 = 1 + al; d1 = -2 * c; d2 = 1 - al; }
    else if (kind == 1) { n0 = (1 + c) / 2; n1 = -(1 + c); n2 = n0; d0 = 1 + al; d1 = -2 * c; d2 = 1 - al; }
    else if (kind == 5) { n0 = al; n1 = 0; n2 = -al; d0 = 1 + al; d1 = -2 * c; d2 = 1 - al; }   // band-pass
    else if (kind == 3) {   // peak (bell)
      n0 = 1 + al * A; n1 = -2 * c; n2 = 1 - al * A; d0 = 1 + al / A; d1 = -2 * c; d2 = 1 - al / A;
    } else if (kind == 4) {   // low shelf
      float sq = 2 * sqrtf(A) * al;
      n0 = A * ((A + 1) - (A - 1) * c + sq); n1 = 2 * A * ((A - 1) - (A + 1) * c); n2 = A * ((A + 1) - (A - 1) * c - sq);
      d0 = (A + 1) + (A - 1) * c + sq; d1 = -2 * ((A - 1) + (A + 1) * c); d2 = (A + 1) + (A - 1) * c - sq;
    } else {   // high shelf
      float sq = 2 * sqrtf(A) * al;
      n0 = A * ((A + 1) + (A - 1) * c + sq); n1 = -2 * A * ((A - 1) + (A + 1) * c); n2 = A * ((A + 1) + (A - 1) * c - sq);
      d0 = (A + 1) - (A - 1) * c + sq; d1 = 2 * ((A - 1) - (A + 1) * c); d2 = (A + 1) - (A - 1) * c - sq;
    }
    b0 = n0 / d0; b1 = n1 / d0; b2 = n2 / d0; a1 = d1 / d0; a2 = d2 / d0;
  }
  inline float run(float x) {
    float y = b0 * x + z1;
    z1 = b1 * x - a1 * y + z2;
    z2 = b2 * x - a2 * y;
    return y;
  }
  void clear() { z1 = z2 = 0; }
};

struct OnePole {               // y += a (x - y)
  float a = 1, y = 0;
  void set(float f, float sr) { a = 1.0f - expf(-2 * PI * clampf(f, 0.1f, sr * 0.45f) / sr); }
  inline float run(float x) { y += a * (x - y); return y; }
};

struct DcBlock {               // 10 Hz high pass: the DC offset BIAS adds before the distortion is removed after it
  float x1 = 0, y1 = 0, r = 0.9993f;
  void set(float sr) { r = 1.0f - 2 * PI * 10.0f / sr; }
  inline float run(float x) { float y = x - x1 + r * y1; x1 = x; y1 = y; return y; }
};

// 2x up / down sampling: a 47-tap windowed-sinc half band, run as two polyphase branches
struct HalfBand {
  enum { N = 47, C = 23 };
  float h[N];
  void design() {
    for (int i = 0; i < N; i++) {
      int k = i - C;
      float s = k == 0 ? 0.5f : sinf(PI * 0.5f * k) / (PI * k);
      float w = 0.42f - 0.5f * cosf(2 * PI * i / (N - 1)) + 0.08f * cosf(4 * PI * i / (N - 1));   // Blackman
      h[i] = s * w;
    }
    float sum = 0;
    for (int i = 0; i < N; i++) sum += h[i];
    for (int i = 0; i < N; i++) h[i] /= sum;
  }
};

struct Up2 {
  const HalfBand *hb = nullptr;
  float buf[32] = {0};   // input history (the even branch of the half band is h[C] alone, the odd branch 24 taps)
  int pos = 0;
  // one input sample -> two output samples (gain 2 folded in)
  inline void run(float x, float &y0, float &y1) {
    pos = (pos + 31) & 31;
    buf[pos] = x;
    // output 0 (even phase): taps h[1], h[3] ... h[45]  (odd indices) on the history
    float a = 0;
    for (int k = 0; k < 24; k++) a += hb->h[2 * k] * buf[(pos + k) & 31];
    float b = 0;
    for (int k = 0; k < 23; k++) b += hb->h[2 * k + 1] * buf[(pos + k) & 31];
    y0 = 2.0f * a;
    y1 = 2.0f * b;
  }
};

struct Down2 {
  const HalfBand *hb = nullptr;
  float buf[64] = {0};
  int pos = 0;
  // two input samples -> one output
  inline float run(float x0, float x1) {
    pos = (pos + 63) & 63; buf[pos] = x0;
    pos = (pos + 63) & 63; buf[pos] = x1;
    float y = 0;
    for (int i = 0; i < HalfBand::N; i++) y += hb->h[i] * buf[(pos + i) & 63];
    return y;
  }
};

// 90-degree phase difference network (two chains of 4 allpasses, Olli Niemitalo's coefficients): the single side band
// shift the O family uses to move the harmonics off their whole-number places while the root stays.
struct Hilbert {
  float ax1[4] = {0}, ax2[4] = {0}, ay1[4] = {0}, ay2[4] = {0};
  float bx1[4] = {0}, bx2[4] = {0}, by1[4] = {0}, by2[4] = {0};
  float dly = 0;
  inline void run(float x, float &re, float &im) {
    static const float A[4] = {0.6923878f, 0.9360654322959f, 0.9882295226860f, 0.9987488452737f};
    static const float B[4] = {0.4021921162426f, 0.8561710882420f, 0.9722909545651f, 0.9952884791278f};
    float a = x, b = x;
    for (int i = 0; i < 4; i++) {
      float c = A[i] * A[i];
      float y = c * (a + ay2[i]) - ax2[i];
      ax2[i] = ax1[i]; ax1[i] = a; ay2[i] = ay1[i]; ay1[i] = y; a = y;
    }
    for (int i = 0; i < 4; i++) {
      float c = B[i] * B[i];
      float y = c * (b + by2[i]) - bx2[i];
      bx2[i] = bx1[i]; bx1[i] = b; by2[i] = by1[i]; by1[i] = y; b = y;
    }
    re = a;
    im = dly;
    dly = b;
  }
};

// a state-variable filter (Simper's), for the Filter type's resonant low pass
struct Svf {
  float ic1 = 0, ic2 = 0;
  inline float lp(float v0, float g, float k) {
    float a1 = 1.0f / (1.0f + g * (g + k)), a2 = g * a1, a3 = g * a2;
    float v3 = v0 - ic2, v1 = a1 * ic1 + a2 * v3, v2 = ic2 + a2 * ic1 + a3 * v3;
    ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2;
    return v2;
  }
};

// ------------------------------------------------------------------------------------------- the curves
// Asymmetry ("MOD adds asymmetry, even harmonics, a warmer sound"): the two halves are driven differently.
static inline float asym(float x, float m) { return x >= 0 ? x * (1.0f + 1.2f * m) : x * (1.0f - 0.6f * m); }
static inline float c_soft_log(float x) { return clampf(sgn(x) * logf(1.0f + 2.5f * fabsf(x)) / logf(1.0f + 2.5f * 3.0f), -1.2f, 1.2f); }
static inline float c_hard(float x) { float a = fabsf(x); return x / sqrtf(sqrtf(1.0f + a * a * a * a)); }
static inline float c_atan(float x) { return (2.0f / PI) * atanf(2.5f * x); }
static inline float c_crest(float x) { return 1.1658f * x * expf(-0.25f * x * x); }          // peaks at |x| = sqrt 2, folds back
static inline float c_tri(float x) { float t = x + 1.0f; t -= 4.0f * floorf(t * 0.25f); return t < 2.0f ? t - 1.0f : 3.0f - t; }

// ------------------------------------------------------------------------------------------- per-block coefficients
// The curves' costly terms (exp, pow, tan) follow MOD and GAIN once per block, not per sample.
struct Coefs {
  float disto_k, attr_k, attr_mu, lowfi_lim, brwn_rate, brwn_sigma, filt_g, filt_k, dwn_rate, bits_lv, jelly_rate;
  int fr_passes;
  float acc_k, tf_kf, tf_ks, tf_len, tf_hold, click_p, chast_mask_bits, wear_m, bnc_grav, bnc_fric, lz_dt;
  void set(int t, float m, float g, float sr2) {
    (void)t;
    float tau = 0.005f * powf(0.04f, m);
    disto_k = 1.0f - expf(-1.0f / (tau * sr2));
    float at = 0.0005f + 0.05f * m;
    attr_k = 1.0f - expf(-1.0f / (at * sr2));
    attr_mu = 0.02f + 0.48f * g * g;
    lowfi_lim = 0.0004f * powf(400.0f, m) * (88200.0f / sr2);
    brwn_rate = m < 0.01f ? 0.0f : 20.0f * powf(2000.0f, m) / sr2;
    brwn_sigma = 0.004f + 0.03f * g;
    float fc = 80.0f * powf(150.0f, m);
    filt_g = tanf(PI * clampf(fc, 20, sr2 * 0.45f) / sr2);
    filt_k = 2.0f - 2.0f * clampf(g * 1.05f, 0, 0.97f);
    dwn_rate = 150.0f * powf(250.0f, m) / sr2;
    bits_lv = powf(2.0f, 15.0f - 15.0f * m);
    jelly_rate = 0.0005f + 0.01f * m;
    fr_passes = 1 + (int)(m * 7.99f);
    acc_k = 0.0004f + 0.012f * m;
    float ttau = 0.001f + 0.2f * m;
    tf_kf = 1.0f - expf(-1.0f / (ttau * sr2));
    tf_ks = 1.0f - expf(-1.0f / (ttau * 8.0f * sr2));
    tf_len = 512.0f + g * 3500.0f;
    tf_hold = sr2 * (0.08f + 0.4f * m);
    click_p = (0.5f + 200.0f * m * m) / sr2;
    chast_mask_bits = m * 22.0f;
    wear_m = m;
    bnc_grav = 0.00002f + 0.0004f * m;
    bnc_fric = 0.0005f + 0.01f * m;
    lz_dt = (0.0006f + 0.012f * m) * (88200.0f / sr2);
  }
};

// ------------------------------------------------------------------------------------------- one channel
struct Channel {
  // per-type state
  float env = 0, env2 = 0, s_attr = 0.3f, slew_y = 0, walk = 0, held = 0, hold_ph = 0, dwn_y = 0, dwn_s = 0;
  float acc = 0, fr_prev = 0, jelly_ph = 0, bnc_p = 0, bnc_v = 0, lz_x = 0.1f, lz_y = 0, lz_z = 0, click_env = 0, click_sign = 1, dwn_prev = 0, bnc_w = 0;
  float tf_env_f = 0, tf_env_s = 0, tf_fade = 0;
  int tf_frozen = 0, tf_len = 2048, tf_rd = 0, tf_hold = 0, tf_start = 0;
  float tf_buf[4096];
  int tf_wr = 0;
  Svf svf;
  Biquad riaa_pre, riaa_de, wear;
  // X family: a tube amp around the distortion (preamp, power stage with sag, tone stack, speaker)
  OnePole tube_lp;
  Biquad x_hp, x_low, x_mid, x_pres, x_spk1, x_spk2;
  float x_env = 0, x_ea = 0, x_er = 0;
  Rng rng;
  // O family
  Hilbert hil;
  float f0 = 220, zc_prev = 0, zc_count = 0, zc_lp = 0;
  // the chain
  Biquad xlo1, xlo2, xhi1, xhi2, lpin1, lpin2, lpout1, lpout2;
  Up2 up;
  Down2 down;
  DcBlock dc;
  float p_in = 1e-6f, p_out = 1e-6f, stage = 1.0f;

  void init(const HalfBand *hb, float sr, uint32_t seed) {
    memset(tf_buf, 0, sizeof tf_buf);
    up.hb = hb; down.hb = hb;
    dc.set(sr);
    tube_lp.set(6500.0f, sr * 2);
    x_hp.hp(90.0f, 0.707f, sr * 2);                 // the preamp's coupling: a tube amp drops the deep lows
    x_low.set(110.0f, 0.7f, sr * 2, 4, 6.0f);       // tone stack: lows up, mids scooped, presence
    x_mid.set(650.0f, 0.8f, sr * 2, 3, -9.0f);
    x_pres.set(2800.0f, 1.1f, sr * 2, 3, 5.0f);
    x_spk1.lp(4200.0f, 1.0f, sr * 2);               // the speaker: a steep top end
    x_spk2.lp(6200.0f, 0.6f, sr * 2);
    x_ea = 1.0f - expf(-1.0f / (0.004f * sr * 2));  // sag: 4 ms in, 90 ms out
    x_er = 1.0f - expf(-1.0f / (0.090f * sr * 2));
    riaa_pre.set(2122.0f, 0.7f, sr * 2, 2, 12.0f);
    riaa_de.set(2122.0f, 0.7f, sr * 2, 2, -12.0f);
    rng.s = seed;
  }

  // the 37 distortions, at the oversampled rate. x: the signal after BIAS and GAIN; m: MOD 0..1; g: GAIN 0..1;
  // b: BIAS (for the types that use it inside their curve); sr2: the oversampled rate.
  inline float curve(int t, float x, float m, float g, float b, const Coefs &C) {
    switch (t) {
      case 0: {   // Disto: an analog-feeling limiter; MOD: attack / release from a few ms down to a few hundred us
        (void)m; (void)b;
        float k = C.disto_k;                                       // 5 ms .. 200 us
        float a = fabsf(x);
        env += (a > env ? k * 4.0f : k) * (a - env);
        return soft(x / (env > 1.0f ? env : 1.0f) * 1.15f);
      }
      case 1: return c_soft_log(asym(x, m));                       // SftClp: soft, log-shaped
      case 2: return c_hard(asym(x, m));                           // HardClp: harder, inverse-shaped
      case 3: return c_atan(asym(x, m));                           // StrgrC: stronger, tangent-inverse
      case 4: return c_crest(asym(x, m));                          // Crest: folds back near clipping
      case 5: return x >= 0 ? ftanh(x * (1.0f + m)) : (1.0f - 0.6f * m) * ftanh(x * (1.0f + 2.0f * m));   // Fezz
      case 6: return x >= 0 ? c_crest(x * (1.0f + m)) : ftanh(x);  // Fuss: Crest-like folding on positive input
      case 7: {   // Attrac: low GAIN pulls toward +/-5 V, higher GAIN is chaotic; MOD: envelope follower that restrains chaos
        float k = C.attr_k;
        float a = fabsf(x);
        env += k * (a - env);
        env2 += k * 0.05f * (a - env2);
        float change = fabsf(env - env2) / (env2 + 0.05f);         // steady signal -> 0: no effect
        float mu = C.attr_mu * (1.0f - 0.85f * clampf(change, 0, 1));
        s_attr += mu * (x * 0.6f + 1.8f * s_attr - s_attr * s_attr * s_attr);
        s_attr = clampf(s_attr, -1.6f, 1.6f);
        return s_attr * 0.7f;
      }
      case 8: return (1.0f - m) * ftanh(x) + m * fsin(clampf(x, -6, 6) * PI * 0.5f);   // SmartE: a shape that varies
      case 9: { float a = asym(x, m); return fsin(3.0f * a / (1.0f + 0.28f * a * a) * (fabsf(a) > 1.0f ? 1.0f : 1.0f)); }   // Sstrgi: several folds
      case 10: {   // WavFld: sine wave folder; high GAIN gives "tuned" noise
        float s = fsin(x * PI * 0.5f);
        return (1.0f - m) * s + m * fsin(x * PI * 0.5f + 0.5f * PI * s);
      }
      case 11: return c_tri(x);                                    // NoizE: cyclic triangular folder
      case 12: case 13: {   // Antipol / Anti+: a hard clipper; MOD 50% ~ HardClp, above reverses the crest, folding on itself
        float r = (m - 0.5f) * 2.0f;
        float a = fabsf(x);
        if (a <= 1.0f) return x;
        float over = a - 1.0f;
        float y;
        if (t == 12) y = r >= 0 ? 1.0f - r * 2.0f * over : 1.0f + (-r) * 0.35f * ftanh(over);
        else y = fcos(over * (1.5f + 8.0f * m)) * (r >= 0 ? 1.0f - r * over : 1.0f);
        return sgn(x) * c_tri(y);
      }
      case 14: { float a = asym(x, m); return ftanh(1.2f * a * (1.0f - 1.25f * expf(-6.0f * a * a))); }   // Cross
      case 15: { float y = ftanh(x); return y * y * y; }          // Cubic: crushes the low part, dries the sound
      case 16: {   // Vshpe: an anti-symmetric curve with a V on each side; MOD makes it asymmetric (even harmonics)
        float y = ftanh(asym(x, m));
        return sgn(y) * fabsf(2.0f * fabsf(y) - 1.0f);
      }
      case 17: {   // Square: an anti-symmetric curve with a U on each side
        float y = ftanh(x), u = 2.0f * fabsf(y) - 1.0f;
        return sgn(y) * u * u;
      }
      case 18: case 19: {   // Lowfi / Lowrfi: op-amp slew-rate limiting; MOD: the limit (higher = more highs)
        float lim = C.lowfi_lim;
        float tgt = ftanh(x);
        if (t == 19) lim *= 1.0f + 6.0f * slew_y * slew_y;        // Lowrfi: the limit itself is non-linear
        slew_y += clampf(tgt - slew_y, -lim, lim);
        return t == 19 ? ftanh(1.6f * slew_y) : slew_y;
      }
      case 20: {   // BrwnNz: a random walk on the input; MOD: the input's sampling rate (lowest = pure brown noise)
        hold_ph += C.brwn_rate;
        if (hold_ph >= 1.0f) { hold_ph -= floorf(hold_ph); held = ftanh(x); }
        walk += 0.02f * (held - walk) * (C.brwn_rate > 0 ? 1.0f : 0.0f) + C.brwn_sigma * rng.bi() - 0.0005f * walk;
        walk = clampf(walk, -1, 1);
        return walk;
      }
      case 21: {   // Filter: a waveshaper, then a resonant low pass; MOD: cutoff, GAIN: resonance
        return svf.lp(ftanh(x), C.filt_g, C.filt_k);
      }
      case 22: {   // DwnSpl: analog sample & hold; MOD: sampling frequency / hold time
        hold_ph += C.dwn_rate;
        // analog sample & hold with a polynomial band-limited step (PolyBLEP), then a waveshaper; one sample of delay
        // lets the step be spread over the sample before it and the one after
        float out = dwn_prev;
        float cur = dwn_s;
        if (hold_ph >= 1.0f) {
          hold_ph -= floorf(hold_ph);
          float nw = x, d = nw - dwn_s;
          float dist = clampf(hold_ph / (C.dwn_rate > 1e-9f ? C.dwn_rate : 1.0f), 0.0f, 1.0f);   // event to now, in samples
          out += d * 0.5f * dist * dist;                           // the sample before the step
          cur = nw - d * 0.5f * (1.0f - dist) * (1.0f - dist);     // the sample after it
          dwn_s = nw;
        }
        dwn_prev = cur;
        return ftanh(out);
      }
      case 23: {   // Bitcrsh: MOD raises the intensity, fewer bits; silent at the extreme
        float lv = C.bits_lv;
        float y = ftanh(x);
        return sgn(y) * floorf(fabsf(y) * lv) / lv;                 // truncation toward zero: small signals vanish
      }
      case 24: {   // Jelly: an envelope follower drives a deliberately nonsensical curve
        float a = fabsf(x);
        env += 0.0015f * (a - env);
        jelly_ph += env * C.jelly_rate;
        jelly_ph -= floorf(jelly_ph);
        return ftanh(x * (1.0f + 3.0f * env)) * fcos(2 * PI * jelly_ph + 2.0f * env * x);
      }
      case 25: {   // Fractl: fractal, chaotic feedback; MOD: recursion passes
        int passes = C.fr_passes;
        float z = x + 0.35f * fr_prev;
        for (int i = 0; i < passes; i++) z = fsin(1.7f * z + 0.45f * z * z * sgn(z));
        fr_prev = z;
        return z;
      }
      case 26: {   // Accum: accumulates the input; adds low frequencies, behaves like a modulator
        acc += x * C.acc_k;
        acc -= 2.0f * floorf((acc + 1.0f) * 0.5f);
        return 0.7f * fsin(PI * acc) + 0.3f * ftanh(x);
      }
      case 27: {   // TimeFr: a delay line that freezes portions of the signal; MOD: the follower's analysis time
        float y = ftanh(x);
        float a = fabsf(y);
        tf_env_f += C.tf_kf * (a - tf_env_f);
        tf_env_s += C.tf_ks * (a - tf_env_s);
        if (!tf_frozen) {
          tf_buf[tf_wr] = y;
          tf_wr = (tf_wr + 1) & 4095;
          if (tf_env_f > 1.6f * tf_env_s + 0.02f) {          // an onset: freeze the last stretch and loop it
            tf_frozen = 1; tf_len = (int)C.tf_len; tf_start = (tf_wr - tf_len) & 4095; tf_rd = tf_start;
            tf_hold = (int)C.tf_hold; tf_fade = 0;
          }
          return y;
        }
        float f = tf_buf[tf_rd];
        tf_rd = (tf_rd + 1) & 4095;
        if (((tf_rd - tf_start) & 4095) >= tf_len) tf_rd = tf_start;
        tf_fade = clampf(tf_fade + 0.01f, 0, 1);
        if (--tf_hold <= 0) tf_frozen = 0;
        return f * tf_fade + y * (1.0f - tf_fade);
      }
      case 28: {   // Clicks: vinyl clicks; MOD: their density
        if (rng.uni() < C.click_p) { click_env = 0.6f + 0.4f * rng.uni(); click_sign = rng.bi() > 0 ? 1.0f : -1.0f; }
        float c = click_env * click_sign * (0.3f + 0.7f * g);
        click_env *= 0.82f;
        return ftanh(x) * 0.9f + c;
      }
      case 29: {   // ChastB: floating point mantissa bit distortion; MOD: how many mantissa bits go
        float y = clampf(x, -8.0f, 8.0f);
        union { float f; uint32_t u; } v; v.f = y;
        int drop = (int)C.chast_mask_bits;
        v.u &= ~((1u << drop) - 1u);
        return ftanh(v.f);
      }
      case 30: {   // SuspB: floating point exponent bit distortion (no MOD)
        float y = clampf(x, -16.0f, 16.0f);
        union { float f; uint32_t u; } v; v.f = y;
        uint32_t e = (v.u >> 23) & 0xff;
        if (e > 0 && e < 0xff) { e = (e & ~1u) | ((e >> 1) & 1u); v.u = (v.u & ~(0xffu << 23)) | (e << 23); }
        return ftanh(v.f * 0.5f);
      }
      case 31: return x >= 0 ? ftanh(x * (1.0f + 2.0f * m)) : sinf(clampf(x, -3, 3) * (0.5f + m) * PI * 0.5f);   // VariWS
      case 32: case 33: {   // Vinyl / Vynil: RIAA pre-emphasis, soft asymmetric shapers, de-emphasis
        float p = riaa_pre.run(x * 0.5f);
        if (t == 33) p += b * 0.5f;                                // Vynil: the offset goes in after the pre-emphasis
        float s = p >= 0 ? ftanh(p) : 0.8f * ftanh(p * 1.25f);
        float y = riaa_de.run(s * 1.4f);
        if (t == 32 && C.wear_m > 0.001f) y = wear.run(y) + C.wear_m * 0.004f * rng.bi();   // Vinyl: MOD wears the stylus
        return y;
      }
      case 34: {   // Bounce: a ball moving in a cylinder, driven by the signal; MOD: gravity and air friction
        // the cylinder's top and bottom move with the input; the ball falls under gravity, air friction slows it,
        // and it bounces off whichever end it meets, taking that end's speed; out: where the ball is
        float grav = C.bnc_grav, fric = C.bnc_fric;
        float w = clampf(x, -2.0f, 2.0f) * 0.6f;
        float wv = w - bnc_w;
        bnc_w = w;
        float top = w + 0.6f, bot = w - 0.6f;
        bnc_v += -grav * 4.0f - fric * bnc_v;
        bnc_p += bnc_v;
        if (bnc_p < bot) { bnc_p = bot; bnc_v = -bnc_v * 0.85f + 2.0f * wv; }
        if (bnc_p > top) { bnc_p = top; bnc_v = -bnc_v * 0.85f + 2.0f * wv; }
        return clampf(bnc_p, -1.3f, 1.3f);
      }
      case 35: {   // Zippy: a 1D projection of a Lorenz attractor; MOD: its frequency (higher = more chaotic, brighter)
        float dt = C.lz_dt;
        float dx = 10.0f * (lz_y - lz_x) + 25.0f * x;
        float dy = lz_x * (28.0f - lz_z) - lz_y;
        float dz = lz_x * lz_y - 2.6667f * lz_z;
        lz_x += dt * dx; lz_y += dt * dy; lz_z += dt * dz;
        if (!(fabsf(lz_x) < 200.0f)) { lz_x = 0.1f; lz_y = 0; lz_z = 0; }
        return clampf(lz_x * 0.05f, -1.2f, 1.2f);
      }
      default: {  // 36 Valve: a soft hyperbolic-tangent curve; MOD adds asymmetry (even harmonics)
        return ftanh(x + 0.3f * m * x * x);
      }
    }
  }

  // the Vinyl wear filter: its cutoff follows MOD, set once per block
  float wear_set_m = -1;
  void prepare(int t, const Coefs &C, float sr2) {
    if (t == 32 && fabsf(C.wear_m - wear_set_m) > 1e-3f) { wear_set_m = C.wear_m; wear.lp(16000.0f * powf(0.18f, C.wear_m), 0.6f, sr2); }
  }

  // one sample at the oversampled rate, family included.
  // x: the band to distort (before BIAS / GAIN); gain: linear; g01: GAIN 0..1; m: MOD 0..1; bias: -1..1;
  // fam: 0 S, 1 X, 2 O; mod_on / bias_on: the manual's dots for this type
  float py = 1e-6f, pu = 1e-6f, rot_c = 1, rot_s = 0;
  inline float shape(int t, int fam, float x, float gain, float g01, float m, float bias, float sr2, const Coefs &C,
                     int mod_on, int bias_on) {
    float mm = mod_on ? m : 0.5f;
    float bb = bias_on ? bias : 0.0f;
    if (fam == 2) {
      // O: "BIAS sets the spacing between harmonics": at the middle they are whole multiples of the root; turned, the
      // distortion's own products move off those places (a single side band shift of what the curve added) while the
      // root stays. Fractl: MOD sets that tuning and BIAS stays its DC offset.
      float shift_amt = t == 25 ? (m - 0.5f) * 2.0f : bb;
      float offs = t == 25 ? bias * 0.5f : 0.0f;
      float u = (x + offs) * gain;
      float y = curve(t, u, t == 25 ? 0.4f : mm, g01, 0.0f, C);
      zc_lp += 0.05f * (x - zc_lp);                             // the root, followed by its zero crossings
      zc_count += 1.0f;
      if (zc_prev <= 0 && zc_lp > 0) {
        if (zc_count > 8) f0 += 0.2f * (clampf(sr2 / zc_count, 25.0f, 3000.0f) - f0);
        zc_count = 0;
      }
      zc_prev = zc_lp;
      float uc = clampf(u, -1.5f, 1.5f);
      py += 0.0008f * (y * y - py);
      pu += 0.0008f * (uc * uc - pu);
      float lin = sqrtf(py / (pu + 1e-9f)) * uc;                 // the root's share, kept in place
      float res = y - lin;
      float re, im;
      hil.run(res, re, im);
      float w = 2 * PI * shift_amt * f0 * 0.5f / sr2;            // a rotating phasor: no sin / cos per sample
      float c1 = 1.0f - 0.5f * w * w, s1 = w;
      float nc = rot_c * c1 - rot_s * s1, ns = rot_s * c1 + rot_c * s1;
      float n = 1.5f - 0.5f * (nc * nc + ns * ns);
      rot_c = nc * n; rot_s = ns * n;
      return lin + re * rot_c - im * rot_s;
    }
    if (fam == 1) {
      // X, "simulates a tube amp" (manual): the distortion played through a tube amp. A triode preamp drives it
      // (lopsided: the even harmonics of a tube), then a power stage that sags and breathes with the level, the
      // tone stack and a speaker's top end.
      float a = x_hp.run(x);
      float z = 3.0f * a + 0.22f;
      float pre = (z >= 0 ? ftanh(z) : 0.62f * ftanh(z * 1.6f)) - 0.2165f;
      float u = (pre * 0.85f + bb * 0.5f) * gain;
      float y = curve(t, u, mm, g01, bb, C);
      float e = fabsf(y);
      x_env += (e > x_env ? x_ea : x_er) * (e - x_env);
      float drive = 3.4f - 1.5f * clampf(x_env, 0.0f, 1.0f);          // sag: the louder, the softer it pushes
      float sh = 0.35f * clampf(x_env, 0.0f, 1.0f);                    // and the bias drifts (asymmetry grows)
      float pw = ftanh(drive * y + sh) - ftanh(sh);
      pw = x_low.run(pw); pw = x_mid.run(pw); pw = x_pres.run(pw);
      return x_spk2.run(x_spk1.run(pw)) * 0.9f;
    }
    float u = (x + bb * 0.5f) * gain;
    return curve(t, u, mm, g01, bb, C);
  }
};

}  // namespace dst
