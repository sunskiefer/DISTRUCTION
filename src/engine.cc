// DISTRUCTION -- an MPC OS / Force effect after the Ohmicide Eurorack module (Ohm Force), written from its manual
// (firmware 1.1.2): the 37 distortions in three families, XOVER / LPF IN / BIAS / MOD / GAIN / LPF OUT, automatic gain
// staging, CV on every parameter (four with attenuverters), and the running modes Producer, Switch, CV and Trigger
// with 16 sequences of 8 snapshot steps. The CV comes from three modulators (LFO, TIDAL, RANDOM) patched by touch.
// Own code, PolyForm Noncommercial 1.0.0. L'Cronx.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <new>
#include <time.h>

extern "C" {
#include "engine.h"
}
#include "param_ids.h"
#include "dsp.h"
#include "mods.h"

namespace {

using dst::clampf;
const float SR = 44100.0f;
const int CR = mods::CR;

enum { M_PRODUCER = 0, M_SWITCH = 1, M_CV = 2, M_TRIGGER = 3 };
enum { KM_LATCH = 0, KM_RELAT = 1, KM_OVRD = 2 };
enum { PK_CHOOSE = 0, PK_PICK_IN = 1, PK_PICK_OUT = 2, PK_CONNECTED = 3 };

// the knobs a step stores (with TYPE, FAM and the four attenuverters): "each step is a snapshot of all knobs and switches"
const int SNAP_KNOBS[6] = {P_GAIN, P_MOD, P_BIAS, P_XOVER, P_LPF_IN, P_LPF_OUT};
const int SNAP_ATTS[4] = {P_ATT_GAIN, P_ATT_MOD, P_ATT_BIAS, P_ATT_XOVER};
const int POT_PARAM[6] = {P_POT_GAIN, P_POT_MOD, P_POT_BIAS, P_POT_XOVER, P_POT_LPF_IN, P_POT_LPF_OUT};

struct Snap {
  float v[6], a[4];
  int type, fam;
  bool saved;
};

struct SeqSet {
  int len, start, reset;
  int kmode[6];
};

static inline int roundi(float v) { return (int)lroundf(v); }

struct Dist {
  float pv[P_COUNT];
  // ---- audio
  dst::HalfBand hb;
  dst::Channel ch[2];
  dst::Coefs C;
  float s_gain = 0, s_mod = 0.5f, s_bias = 0;          // per-sample smoothed
  float lo_dly[2][32];
  int lo_pos = 0;
  float cur_x = -1, cur_lpi = -1, cur_lpo = -1;
  int cur_type = 0, cur_fam = 0;
  float lim_g = 1.0f;
  // ---- modulation
  mods::Lfo lfo;
  mods::Tidal tidal;
  mods::Random rnd;
  float outv[N_OUTS], inv[N_INS], inv_prev[N_INS];
  int dest[N_OUTS], src[N_INS];
  float trig_buf[CR], clk_buf[CR];
  // ---- transport
  double ppq = -1;
  float bpm = 120;
  bool playing = false, was_playing = false;
  long long last_tick = -1;
  // ---- sequencer and modes
  Snap seq[16][8];
  SeqSet set[16];
  int cur = 0;                // the sequence 0..15
  int play_pos = 0;           // 0..len-1 from the start step (CV / Trigger)
  int sel_step = 0;           // Producer / Switch: the step SAVE writes
  int type_active = 0;        // Switch: the distortion that sounds
  int pending_start = -1;     // Trigger: a start step chosen with TYPE, made active by the encoder press
  bool moved[12];             // Latch: a knob turned since the step loaded (6 knobs, 4 atts, fam, type)
  float trig_prev = 0;
  // the values that sound (after the mode, before CV)
  float e_knob[6], e_att[4];
  int e_type = 0, e_fam = 0;
  // ---- patching and screens
  int pk = PK_CHOOSE, held_out = -1, held_in = -1, pair_o = -1, pair_j = -1;
  char info[96] = "", from_s[64] = "", to_s[64] = "", touch[64] = "";
  unsigned rev = 1, pic_sig = 0;

  void init() {
    for (int i = 0; i < P_COUNT; i++) pv[i] = P_DEF[i];
    hb.design();
    ch[0].init(&hb, SR, 0x1234abcdu);
    ch[1].init(&hb, SR, 0x9876fedcu);
    memset(lo_dly, 0, sizeof lo_dly);
    lfo = mods::Lfo();
    tidal.init(SR);
    rnd.init(SR, 0x5eed1234u);
    for (int o = 0; o < N_OUTS; o++) { dest[o] = -1; outv[o] = 0; }
    for (int j = 0; j < N_INS; j++) { src[j] = -1; inv[j] = inv_prev[j] = 0; }
    for (int s = 0; s < 16; s++) {
      set[s].len = 8; set[s].start = 1; set[s].reset = 0;
      for (int k = 0; k < 6; k++) set[s].kmode[k] = KM_LATCH;
      for (int i = 0; i < 8; i++) snap_from_knobs(seq[s][i], 0), seq[s][i].saved = false;
    }
    memset(moved, 0, sizeof moved);
    s_gain = pv[P_GAIN]; s_mod = pv[P_MOD]; s_bias = pv[P_BIAS];
    type_active = roundi(pv[P_TYPE]);
    sync_seq_params();
    snprintf(touch, sizeof touch, "GAIN  %s", "");
    touch[0] = 0;
  }

  void destroy() { tidal.destroy(); rnd.destroy(); }

  int Pi(int p) const { return roundi(pv[p]); }
  int mode() const { return Pi(P_RUN_MODE); }

  void snap_from_knobs(Snap &s, int type) {
    for (int k = 0; k < 6; k++) s.v[k] = pv[SNAP_KNOBS[k]];
    for (int k = 0; k < 4; k++) s.a[k] = pv[SNAP_ATTS[k]];
    s.type = type;
    s.fam = Pi(P_FAM);
  }

  // the sequence's own settings shown on the SEQ page
  void sync_seq_params() {
    pv[P_SEQ_NUM] = (float)(cur + 1);
    pv[P_SEQ_LEN] = (float)set[cur].len;
    pv[P_SEQ_START] = (float)set[cur].start;
    pv[P_SEQ_RESET] = (float)set[cur].reset;
    for (int k = 0; k < 6; k++) pv[POT_PARAM[k]] = (float)set[cur].kmode[k];
  }

  int step_index(int pos) const { return (set[cur].start - 1 + pos) % 8; }   // the step a position plays
  int active_step() const {
    int m = mode();
    return (m == M_CV || m == M_TRIGGER) ? step_index(play_pos) : sel_step;
  }

  void load_step() { memset(moved, 0, sizeof moved); bump(); }

  // Steps Reset: Inst jumps to the first step now (the next trigger plays step 2); Next jumps to the last step (the next
  // trigger plays step 1).
  void reset_steps() {
    play_pos = set[cur].reset == 0 ? 0 : set[cur].len - 1;
    load_step();
  }

  void advance() {
    play_pos = (play_pos + 1) % (set[cur].len > 0 ? set[cur].len : 1);
    load_step();
  }

  // ---- the values that sound now, from the mode -------------------------------------------------------------------------
  void resolve() {
    int m = mode();
    if (m == M_PRODUCER || m == M_SWITCH) {
      for (int k = 0; k < 6; k++) e_knob[k] = pv[SNAP_KNOBS[k]];
      for (int k = 0; k < 4; k++) e_att[k] = pv[SNAP_ATTS[k]];
      e_type = m == M_SWITCH ? type_active : Pi(P_TYPE);
      e_fam = Pi(P_FAM);
      return;
    }
    if (m == M_CV) {                       // the TYPE knob (and its CV, added per control step) picks the step
      int len = set[cur].len;
      int pos = (int)((pv[P_TYPE] / 36.0f + inv[I_CV_TYPE]) * len);
      pos = pos < 0 ? 0 : pos >= len ? len - 1 : pos;
      if (pos != play_pos) { play_pos = pos; load_step(); }
    }
    const Snap &s = seq[cur][step_index(play_pos)];
    for (int k = 0; k < 6; k++) {
      int p = SNAP_KNOBS[k];
      float lo = P_MIN[p], hi = P_MAX[p];
      switch (set[cur].kmode[k]) {
        case KM_LATCH: e_knob[k] = moved[k] ? pv[p] : s.v[k]; break;     // the knob overrides once turned
        case KM_RELAT: e_knob[k] = clampf(s.v[k] + (pv[p] - 0.5f * (lo + hi)) * 0.3f, lo, hi); break;   // small changes around
        default: e_knob[k] = s.v[k]; break;                                // the knob is ignored
      }
    }
    for (int k = 0; k < 4; k++) e_att[k] = moved[6 + k] ? pv[SNAP_ATTS[k]] : s.a[k];
    e_type = s.type;
    e_fam = moved[10] ? Pi(P_FAM) : s.fam;
  }

  // ---- control rate: modulators, patch matrix, triggers -----------------------------------------------------------------
  float in_of(int j) const { return src[j] >= 0 ? outv[src[j]] : 0.0f; }

  void control_step(int sub) {
    (void)sub;
    // inputs from the previous control step's outputs
    for (int j = 0; j < N_INS; j++) { inv_prev[j] = inv[j]; inv[j] = in_of(j); }
    // LFO
    mods::LfoIn li;
    li.freq = pv[P_LFO_FREQ] + 0.5f * inv[I_LFO_CV_FREQ];
    li.sample = pv[P_LFO_SAMPLE] + 0.5f * inv[I_LFO_CV_SAMPLE];
    li.pw = pv[P_LFO_PW] + 0.5f * inv[I_LFO_CV_PW];
    li.smooth = pv[P_LFO_SMOOTH] + 0.5f * inv[I_LFO_CV_SMOOTH];
    li.offset = pv[P_LFO_OFFSET] + 0.5f * inv[I_LFO_CV_OFFSET];
    li.scale = pv[P_LFO_SCALE] + 0.5f * inv[I_LFO_CV_SCALE];
    li.wave = Pi(P_LFO_WAVE); li.sync = Pi(P_LFO_SYNC); li.slow = Pi(P_LFO_SLOW);
    li.reset = src[I_LFO_RESET] >= 0 && inv[I_LFO_RESET] > 0.5f && inv_prev[I_LFO_RESET] <= 0.5f;
    li.bpm = bpm; li.playing = playing; li.ppq = ppq;
    lfo.process(li, SR);
    for (int i = 0; i < 7; i++) outv[O_LFO_SINE + i] = lfo.out[i];
    // TIDAL
    mods::TidalIn ti;
    ti.freq = pv[P_TD_FREQ] + 0.5f * inv[I_TD_CV_FREQ];
    ti.shape = pv[P_TD_SHAPE] + 0.5f * inv[I_TD_CV_SHAPE];
    ti.slope = pv[P_TD_SLOPE] + 0.5f * inv[I_TD_CV_SLOPE];
    ti.smooth = pv[P_TD_SMOOTH] + 0.5f * inv[I_TD_CV_SMOOTH];
    ti.shift = pv[P_TD_SHIFT] + 0.5f * inv[I_TD_CV_SHIFT];
    ti.voct = inv[I_TD_VOCT];
    ti.range = Pi(P_TD_RANGE); ti.output = Pi(P_TD_OUTPUT); ti.ramp = Pi(P_TD_RAMP); ti.sync = Pi(P_TD_SYNC);
    for (int i = 0; i < CR; i++) { trig_buf[i] = inv[I_TD_TRIG]; clk_buf[i] = inv[I_TD_CLOCK]; }
    ti.trig = src[I_TD_TRIG] >= 0 ? trig_buf : nullptr;
    ti.clock = src[I_TD_CLOCK] >= 0 ? clk_buf : nullptr;
    ti.bpm = bpm;
    tidal.process(ti);
    for (int i = 0; i < 4; i++) outv[O_TD_OUT1 + i] = tidal.out[i];
    // RANDOM
    mods::RandomIn ri;
    ri.rate = pv[P_MB_T_RATE] + 0.5f * inv[I_MB_CV_RATE];
    ri.t_bias = pv[P_MB_T_BIAS] + 0.5f * inv[I_MB_CV_BIAS];
    ri.jitter = pv[P_MB_T_JITTER] + 0.5f * inv[I_MB_CV_JITTER];
    ri.deja_vu = pv[P_MB_DEJA_VU] + 0.5f * inv[I_MB_CV_DEJAVU];
    ri.length = pv[P_MB_LENGTH];
    ri.spread = pv[P_MB_X_SPREAD] + 0.5f * inv[I_MB_CV_SPREAD];
    ri.x_bias = pv[P_MB_X_BIAS] + 0.5f * inv[I_MB_CV_XBIAS];
    ri.steps = pv[P_MB_X_STEPS] + 0.5f * inv[I_MB_CV_STEPS];
    ri.t_mode = Pi(P_MB_T_MODE); ri.t_range = Pi(P_MB_T_RANGE); ri.y_div = Pi(P_MB_Y_DIV); ri.x_mode = Pi(P_MB_X_MODE);
    ri.x_range = Pi(P_MB_X_RANGE); ri.scale = Pi(P_MB_X_SCALE); ri.sync = Pi(P_MB_SYNC);
    ri.t_dv = Pi(P_MB_T_DV); ri.x_dv = Pi(P_MB_X_DV);
    ri.bpm = bpm;
    rnd.process(ri);
    const int RO[7] = {O_MB_T1, O_MB_T2, O_MB_T3, O_MB_Y, O_MB_X1, O_MB_X2, O_MB_X3};
    for (int i = 0; i < 7; i++) outv[RO[i]] = rnd.out[i];
    // Trigger mode: the TYPE jack is the trigger input; each rising edge moves one step
    if (mode() == M_TRIGGER && src[I_CV_TYPE] >= 0) {
      float v = inv[I_CV_TYPE];
      if (v > 0.5f && trig_prev <= 0.5f) advance();
      trig_prev = v;
    }
  }

  // the transport: Trigger mode with nothing patched into TYPE steps at the RATE division of the song position
  void song_pos(double p, double b, int play) {
    ppq = p;
    if (b > 1) bpm = (float)b;
    playing = play != 0;
    if (playing && !was_playing && mode() == M_TRIGGER) reset_steps();
    was_playing = playing;
    if (mode() != M_TRIGGER || src[I_CV_TYPE] >= 0 || !playing || p < 0) { last_tick = -1; return; }
    double beats = RATE_BEATS[Pi(P_TRIG_RATE)];
    long long k = (long long)floor(p / beats + 1e-6);
    if (last_tick >= 0 && k != last_tick) advance();
    last_tick = k;
  }

  // ---- audio ----------------------------------------------------------------------------------------------------------
  void process(const int16_t *in, int16_t *out, int frames) {
    const float sr2 = SR * 2;
    int done = 0;
    while (done < frames) {
      int n = frames - done < CR ? frames - done : CR;
      control_step(done / CR);
      resolve();
      // CV: the knob plus the patched source (times its attenuverter where it has one). +/-5 V = +/-1 here.
      float g01 = clampf(e_knob[0] + inv[I_CV_GAIN] * e_att[0], 0, 1);
      float m01 = clampf(e_knob[1] + inv[I_CV_MOD] * e_att[1], 0, 1);
      float bia = clampf(e_knob[2] + 2.0f * inv[I_CV_BIAS] * e_att[2], -1, 1);
      float xov = clampf(e_knob[3] + inv[I_CV_XOVER] * e_att[3], 0, 1);
      float lpi = clampf(e_knob[4] + inv[I_CV_LPF_IN], 0, 1);
      float lpo = clampf(e_knob[5] + inv[I_CV_LPF_OUT], 0, 1);
      int typ = e_type, fam = e_fam;
      if (mode() == M_PRODUCER || mode() == M_SWITCH) typ = (int)lroundf(e_type + inv[I_CV_TYPE] * 18.0f);
      typ = typ < 0 ? 0 : typ > N_TYPES - 1 ? N_TYPES - 1 : typ;
      fam = (int)lroundf(e_fam + inv[I_CV_FAM] * 1.5f);
      fam = fam < 0 ? 0 : fam > 2 ? 2 : fam;
      if (typ != cur_type || fam != cur_fam) { cur_type = typ; cur_fam = fam; bump(); }
      // filters follow at the control rate
      if (fabsf(xov - cur_x) > 1e-4f) {
        cur_x = xov;
        float f = 20.0f * powf(100.0f, xov);                        // XOVER: 20 Hz .. 2 kHz
        for (int c = 0; c < 2; c++) {
          ch[c].xlo1.lp(f, 0.7071f, SR); ch[c].xlo2.lp(f, 0.7071f, SR);
          ch[c].xhi1.hp(f, 0.7071f, SR); ch[c].xhi2.hp(f, 0.7071f, SR);
        }
      }
      if (fabsf(lpi - cur_lpi) > 1e-4f) {
        cur_lpi = lpi;
        float f = 200.0f * powf(100.0f, lpi);                       // LPF IN: 200 Hz .. 20 kHz
        for (int c = 0; c < 2; c++) { ch[c].lpin1.lp(f, 0.5412f, SR); ch[c].lpin2.lp(f, 1.3066f, SR); }
      }
      if (fabsf(lpo - cur_lpo) > 1e-4f) {
        cur_lpo = lpo;
        float f = 200.0f * powf(100.0f, lpo);                       // LPF OUT
        for (int c = 0; c < 2; c++) { ch[c].lpout1.lp(f, 0.5412f, SR); ch[c].lpout2.lp(f, 1.3066f, SR); }
      }
      C.set(typ, m01, g01, sr2);
      for (int c = 0; c < 2; c++) ch[c].prepare(typ, C, sr2);
      bool xbypass = xov < 0.003f, lpi_byp = lpi > 0.997f, lpo_byp = lpo > 0.997f;
      int mod_on = TYPE_MOD[typ] || typ == 32, bias_on = TYPE_BIAS[typ];
      for (int i = 0; i < n; i++) {
        s_gain += 0.002f * (g01 - s_gain);
        s_mod += 0.002f * (m01 - s_mod);
        s_bias += 0.002f * (bia - s_bias);
        float gain = powf(10.0f, (-12.0f + 66.0f * s_gain) * 0.05f);   // GAIN: -12 .. +54 dB
        float o2[2];
        for (int c = 0; c < 2; c++) {
          dst::Channel &K = ch[c];
          float x = in[(done + i) * 2 + c] * (1.0f / 32768.0f);
          float lo, hi;
          if (xbypass) { lo = 0; hi = x; }
          else { lo = K.xlo2.run(K.xlo1.run(x)); hi = K.xhi2.run(K.xhi1.run(x)); }
          // the low band waits for the oversampling's delay (23 samples), so the two bands sum back in phase
          float lo_d = lo_dly[c][(lo_pos + 23) & 31];
          lo_dly[c][lo_pos] = lo;
          float h = lpi_byp ? hi : K.lpin2.run(K.lpin1.run(hi));
          float a0, a1;
          K.up.run(h, a0, a1);
          float y0 = K.shape(typ, fam, a0, gain, s_gain, s_mod, s_bias, sr2, C, mod_on, bias_on);
          float y1 = K.shape(typ, fam, a1, gain, s_gain, s_mod, s_bias, sr2, C, mod_on, bias_on);
          float d = K.down.run(y0, y1);
          d = K.dc.run(d);
          if (!lpo_byp) d = K.lpout2.run(K.lpout1.run(d));
          // automatic gain staging: the processed band keeps the power it came in with
          K.p_in += 0.0006f * (h * h - K.p_in);
          K.p_out += 0.0006f * (d * d - K.p_out);
          float tgt = sqrtf((K.p_in + 1e-9f) / (K.p_out + 1e-9f));
          tgt = clampf(tgt, 0.03f, 8.0f);
          K.stage += 0.0015f * (tgt - K.stage);
          o2[c] = lo_d + d * K.stage;
        }
        lo_pos = (lo_pos + 31) & 31;
        // output safety: a soft knee above -1 dBFS
        for (int c = 0; c < 2; c++) {
          float y = o2[c];
          float a = fabsf(y);
          if (a > 0.89f) y = dst::sgn(y) * (0.89f + 0.11f * dst::ftanh((a - 0.89f) / 0.11f));
          if (!(y == y)) y = 0;                                          // never a NaN out
          int v = (int)lrintf(y * 32767.0f);
          out[(done + i) * 2 + c] = (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
        }
      }
      done += n;
    }
    // the pictures the screen shows: when one changes, display_rev moves so MPC redraws (HAS_DISPLAY_REV)
    unsigned sig = 2166136261u;
    for (int p = P_PK; p < P_COUNT; p++) {
      if (P_NOPTS[p] == 0) continue;
      sig = (sig ^ (unsigned)pic_value(p)) * 16777619u;
    }
    if (sig != pic_sig) { pic_sig = sig; bump(); }
  }

  void bump() { rev++; }

  // ---- patching --------------------------------------------------------------------------------------------------------
  void connect(int o, int j) {
    for (int k = 0; k < N_OUTS; k++) if (dest[k] == j) dest[k] = -1;   // one cable per input
    dest[o] = j;                                                       // one cable per output
    recompute_src();
  }
  void unplug(int o) { if (o >= 0 && o < N_OUTS) { dest[o] = -1; recompute_src(); } }
  void recompute_src() {
    for (int j = 0; j < N_INS; j++) src[j] = -1;
    for (int o = 0; o < N_OUTS; o++) if (dest[o] >= 0) src[dest[o]] = o;
    bump();
  }
  // Patching as KutilXXL 0.3.3 (tested on the Force): a tap selects a socket (its ring); a socket of the other kind is
  // the second; one of the same kind replaces the first; the same socket again deselects it. CONNECT plugs the pair,
  // or unplugs it when that pair is already plugged. CLEAR drops the selection.
  // The Force can deliver one touch twice: the same socket again within 0.4 s, or CONNECT again within 0.4 s, is that
  // duplicate and never undoes the tap.
  // Patching as HOMICIDE: tap a socket (its ring shows), tap the other end on any page: plugged. The same pair
  // again: unplugged. The same socket again: let go. Another socket of the same kind: it takes the ring instead.
  // The Force can deliver one touch twice: the same socket within 0.4 s is that duplicate (timed by the clock, so it
  // works whether or not audio is running through the plugin).
  int last_tap = -1;
  double last_tap_t = -1;
  static double now_s() { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }
  bool test_no_cool = false;
  void cancel_pick() { sel = 0; held_out = held_in = -1; pk = PK_CHOOSE; info[0] = 0; bump(); }
  void update_pk() {
    pk = held_out >= 0 ? PK_PICK_IN : held_in >= 0 ? PK_PICK_OUT : PK_CHOOSE;
    if (pk == PK_PICK_IN) snprintf(info, sizeof info, "%s: TAP THE INPUT", OUT_LONG[held_out]);
    else if (pk == PK_PICK_OUT) snprintf(info, sizeof info, "%s: TAP THE OUTPUT", IN_LONG[held_in]);
    else info[0] = 0;
    bump();
  }
  // HOMICIDE's TapJack (0.2.2): the first tap picks a jack (its ring); a tap on a jack of the other kind connects the
  // two, or unplugs them when they are already connected; the picked input again unplugs its cable; another jack of
  // the same kind takes the ring instead. Jack numbers: outputs 0..N_OUTS-1, then the inputs.
  int sel = 0;                                               // picked jack + 1, 0 = none
  void pick(int jack) {
    double t = now_s();
    if (!test_no_cool && jack == last_tap && t - last_tap_t < 0.4) return;   // the Force's doubled touch
    last_tap = jack; last_tap_t = t;
    int prev = sel - 1;
    bool jo = jack < N_OUTS;
    if (prev < 0) {
      sel = jack + 1;
    } else if (prev == jack) {
      if (!jo) { int j = jack - N_OUTS; if (src[j] >= 0) unplug(src[j]); }
      sel = 0;
    } else if ((prev < N_OUTS) != jo) {
      int o = jo ? jack : prev, j = (jo ? prev : jack) - N_OUTS;
      if (dest[o] == j) unplug(o); else connect(o, j);
      sel = 0;
    } else {
      sel = jack + 1;
    }
    held_out = sel > 0 && sel - 1 < N_OUTS ? sel - 1 : -1;
    held_in = sel > 0 && sel - 1 >= N_OUTS ? sel - 1 - N_OUTS : -1;
    update_pk();
  }
  void connect_pair() {}

  int pic_value(int p) const {
    if (p == P_PK) return pk;
    if (p == P_PK_T) return 1;                                 // the controls: always (as HOMICIDE)
    if (p == P_PK_C) return pk != PK_CHOOSE ? 1 : 0;           // CLEAR
    if (p == P_PK_J) return 1;                                 // the jack taps: always
    if (p == P_PK_P) return 0;                                 // no patch bar (as HOMICIDE)
    if (p >= P_DIAG_0 && p < P_DIAG_0 + N_DIAG) {
      int g = p - P_DIAG_0;
      return cur_type / DIAG_GROUP == g ? 1 + cur_type % DIAG_GROUP : 0;
    }
    if (p >= P_STP_1 && p < P_STP_1 + 8) {
      int s = p - P_STP_1;
      if (s == active_step()) return 2;
      return seq[cur][s].saved ? 1 : 0;
    }
    if (p >= P_PT_FIRST && p < P_PT_FIRST + N_OUTS) return dest[p - P_PT_FIRST] + 1;
    if (p >= P_SRC_FIRST && p < P_SRC_FIRST + N_INS) return src[p - P_SRC_FIRST] + 1;
    if (p >= P_XO_FIRST && p < P_XO_FIRST + N_XO) {          // an output's stub toward a page its cable goes to
      int x = p - P_XO_FIRST, d = dest[XO_OUT[x]];
      return d >= 0 && IN_PAGE[d] == XO_PAGE[x] ? 1 : 0;
    }
    if (p == P_SEL) return sel;
    return roundi(pv[p]);
  }

  // ---- value text ------------------------------------------------------------------------------------------------------
  void display(int p, char *buf, int n) const {
    if (p < N_CONTROLS && P_NOPTS[p]) { snprintf(buf, n, "%s", P_OPT[p][roundi(clampf(pv[p], 0, P_NOPTS[p] - 1))]); return; }
    float v = pv[p];
    if (p < N_CONTROLS && P_INT[p]) { snprintf(buf, n, "%d", roundi(v)); return; }
    switch (p < N_CONTROLS ? P_DISP[p] : 0) {
      case 1: snprintf(buf, n, "%+.1f dB", -12.0f + 66.0f * v); break;
      case 2: snprintf(buf, n, "%d %%", roundi(v * 100.0f)); break;
      case 3: snprintf(buf, n, "%+.2f", v); break;
      case 4: { float f = 20.0f * powf(100.0f, v); if (f >= 1000) snprintf(buf, n, "%.2f kHz", f / 1000); else snprintf(buf, n, "%d Hz", roundi(f)); break; }
      case 5: { float f = 200.0f * powf(100.0f, v); if (v > 0.997f) snprintf(buf, n, "OPEN"); else if (f >= 1000) snprintf(buf, n, "%.1f kHz", f / 1000); else snprintf(buf, n, "%d Hz", roundi(f)); break; }
      case 6: snprintf(buf, n, "%+d %%", roundi(v * 100.0f)); break;
      case 7: {
        int sy = roundi(pv[P_LFO_SYNC]);
        if (sy > 0) { snprintf(buf, n, "SYNC %s", P_OPT[P_LFO_SYNC][sy]); break; }
        float hz = 0.05f * powf(2.0f, v * 10.0f) * (roundi(pv[P_LFO_SLOW]) ? 0.1f : 1.0f);
        snprintf(buf, n, hz < 1 ? "%.3f Hz" : "%.2f Hz", hz);
        break;
      }
      case 8: snprintf(buf, n, "%d", 1 + (int)(clampf(v, 0, 1) * 15.99f)); break;
      default: snprintf(buf, n, "%.2f", v); break;
    }
  }

  void note_touch(int p) {
    char val[48];
    display(p, val, sizeof val);
    const char *lbl = p < N_CONTROLS ? P_LABEL[p] : P_NAME[p];   // the panel's own name: it fits the screen
    snprintf(touch, sizeof touch, "%s  %s", lbl, val);
    for (char *c = touch; *c && c < touch + 40; c++) if (*c >= 'a' && *c <= 'z') *c -= 32;
  }

  void screen(int which, int line, char *buf, int n) const {
    int m = mode();
    if (info[0] && line == (which == 1 ? 3 : 4)) { snprintf(buf, n, "%s", info); return; }   // the socket picked
    if (which == 0) {           // MAIN
      if (line == 1) { snprintf(buf, n, "%02d  %s", cur_type + 1, TYPE_NAME[cur_type]); return; }
      if (line == 2) {
        const char *fam = cur_fam == 0 ? "S" : cur_fam == 1 ? "X" : "O";
        // the manual's MOD / BIAS dots: which of the two this distortion does not use
        snprintf(buf, n, "FAM  %s%s%s", fam, TYPE_MOD[cur_type] || cur_type == 32 ? "" : "   NO MOD", TYPE_BIAS[cur_type] ? "" : "   NO BIAS");
        return;
      }
      if (line == 3) {
        if (m == M_SWITCH && roundi(pv[P_TYPE]) != type_active) snprintf(buf, n, "TAP TO SWITCH");
        else if (touch[0]) snprintf(buf, n, "%s", touch);
        else { char v[32]; display(P_GAIN, v, sizeof v); snprintf(buf, n, "GAIN  %s", v); }
        return;
      }
      if (m == M_SWITCH) {
        int pend = roundi(pv[P_TYPE]);
        if (pend != type_active) snprintf(buf, n, "NEXT %02d %s", pend + 1, TYPE_NAME[pend]);
        else snprintf(buf, n, "SWITCH");
      } else if (m == M_CV || m == M_TRIGGER) {
        snprintf(buf, n, "%s  SEQ %d  STEP %d", m == M_CV ? "CV" : "TRIG", cur + 1, step_index(play_pos) + 1);
      } else snprintf(buf, n, "PRODUCER");
      return;
    }
    if (which == 1) {           // SEQ
      if (line == 1) { snprintf(buf, n, "SEQ %02d   STEP %d/%d", cur + 1, active_step() + 1, set[cur].len); return; }
      if (line == 2) {
        if (m == M_TRIGGER) snprintf(buf, n, "TRIGGER  -  %s", src[I_CV_TYPE] >= 0 ? "TYPE JACK" : P_OPT[P_TRIG_RATE][Pi(P_TRIG_RATE)]);
        else if (m == M_CV) snprintf(buf, n, "CV  -  TYPE PICKS THE STEP");
        else snprintf(buf, n, "%s  -  SAVE TO STEP %d", P_OPT[P_RUN_MODE][m], sel_step + 1);
        return;
      }
      if (m == M_TRIGGER && pending_start >= 0 && pending_start + 1 != set[cur].start)
        snprintf(buf, n, "START %d  NEXT %d  TAP SCREEN", set[cur].start, pending_start + 1);
      else
        snprintf(buf, n, "LENGTH %d  -  START %d  -  %s", set[cur].len, set[cur].start, set[cur].reset ? "NEXT" : "INST");
      return;
    }
    if (which == 2) {           // LFO
      char v[32];
      if (line == 1) { snprintf(buf, n, "LFO   %s", P_OPT[P_LFO_WAVE][Pi(P_LFO_WAVE)]); return; }
      if (line == 2) { snprintf(buf, n, "SYNC  %s", P_OPT[P_LFO_SYNC][Pi(P_LFO_SYNC)]); return; }
      if (line == 3) { display(P_LFO_FREQ, v, sizeof v); snprintf(buf, n, "FREQ  %s", v); return; }
      snprintf(buf, n, "SLOW  %s", Pi(P_LFO_SLOW) ? "ON" : "OFF");
      return;
    }
    // TIDAL
    if (line == 1) { snprintf(buf, n, "TIDAL   %s", P_OPT[P_TD_RAMP][Pi(P_TD_RAMP)]); return; }
    if (line == 2) { snprintf(buf, n, "RANGE  %s", P_OPT[P_TD_RANGE][Pi(P_TD_RANGE)]); return; }
    if (line == 3) {
      int sy = Pi(P_TD_SYNC);
      if (src[I_TD_CLOCK] >= 0) snprintf(buf, n, "FREQ  CLOCK IN");
      else if (sy > 0) snprintf(buf, n, "FREQ  SYNC %s", P_OPT[P_TD_SYNC][sy]);
      else snprintf(buf, n, "FREQ  %d %%", roundi(pv[P_TD_FREQ] * 100));
      return;
    }
    snprintf(buf, n, "OUTPUT  %s", P_OPT[P_TD_OUTPUT][Pi(P_TD_OUTPUT)]);
  }

  // ---- state: controls, cables, sequences (only the saved steps) --------------------------------------------------------
  int save(char *buf, int n) const {
    int len = snprintf(buf, n, "distruction 1;");
    for (int i = 0; i < N_CONTROLS && len < n; i++) {
      if (P_TRIG[i]) continue;
      len += snprintf(buf + len, n - len, "%s=%.5g;", P_KEY[i], pv[i]);
    }
    if (len < n) len += snprintf(buf + len, n - len, "cur=%d;ta=%d;", cur, type_active);
    for (int o = 0; o < N_OUTS && len < n; o++)
      if (dest[o] >= 0) len += snprintf(buf + len, n - len, "c=%s>%s;", OUT_KEY[o], IN_KEY[dest[o]]);
    for (int s = 0; s < 16 && len < n; s++) {
      const SeqSet &q = set[s];
      len += snprintf(buf + len, n - len, "q%x=%d%d%d%d%d%d%d%d%d;", s, q.len, q.start, q.reset, q.kmode[0], q.kmode[1],
                      q.kmode[2], q.kmode[3], q.kmode[4], q.kmode[5]);
      for (int i = 0; i < 8 && len < n; i++) {
        const Snap &p = seq[s][i];
        if (!p.saved) continue;
        len += snprintf(buf + len, n - len, "s%x%d=%02x%d", s, i, p.type, p.fam);
        for (int k = 0; k < 6 && len < n; k++) {
          int sp = SNAP_KNOBS[k];
          int v = roundi((p.v[k] - P_MIN[sp]) / (P_MAX[sp] - P_MIN[sp]) * 4095.0f);
          len += snprintf(buf + len, n - len, "%03x", v < 0 ? 0 : v > 4095 ? 4095 : v);
        }
        for (int k = 0; k < 4 && len < n; k++) {
          int v = roundi((p.a[k] + 1.0f) * 0.5f * 4095.0f);
          len += snprintf(buf + len, n - len, "%03x", v < 0 ? 0 : v > 4095 ? 4095 : v);
        }
        if (len < n) len += snprintf(buf + len, n - len, ";");
      }
    }
    return len < n ? len : -1;
  }
};

int find_key(const char *k) {
  static int table[1024];
  static bool built = false;
  auto h = [](const char *s) { uint32_t x = 2166136261u; while (*s) x = (x ^ (unsigned char)*s++) * 16777619u; return x; };
  if (!built) {
    for (int i = 0; i < 1024; i++) table[i] = -1;
    for (int i = 0; i < P_COUNT; i++) {
      uint32_t s = h(P_KEY[i]) & 1023;
      while (table[s] >= 0) s = (s + 1) & 1023;
      table[s] = i;
    }
    built = true;
  }
  uint32_t s = h(k) & 1023;
  while (table[s] >= 0) {
    if (!strcmp(P_KEY[table[s]], k)) return table[s];
    s = (s + 1) & 1023;
  }
  return -1;
}

int find_in(const char *a, const char *const *keys, int n) {
  for (int i = 0; i < n; i++) if (!strcmp(a, keys[i])) return i;
  return -1;
}

static int hexv(const char *s, int nd) {
  int v = 0;
  for (int i = 0; i < nd; i++) {
    char c = s[i];
    int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
    if (d < 0) return -1;
    v = v * 16 + d;
  }
  return v;
}

void set_control(Dist *s, int p, float v, bool from_user);

void load_state(Dist *s, const char *st) {
  if (strncmp(st, "distruction", 11)) return;
  for (int o = 0; o < N_OUTS; o++) s->dest[o] = -1;
  for (int q = 0; q < 16; q++) for (int i = 0; i < 8; i++) s->seq[q][i].saved = false;
  int cur = 0, ta = -1;
  const char *q = strchr(st, ';');
  while (q && *++q) {
    const char *e = strchr(q, ';');
    if (!e) break;
    char item[128];
    int len = (int)(e - q) < 127 ? (int)(e - q) : 127;
    memcpy(item, q, len);
    item[len] = 0;
    char *eq = strchr(item, '=');
    if (eq) {
      *eq = 0;
      const char *val = eq + 1;
      if (!strcmp(item, "cur")) cur = atoi(val);
      else if (!strcmp(item, "ta")) ta = atoi(val);
      else if (!strcmp(item, "c")) {
        char a[48];
        snprintf(a, sizeof a, "%s", val);
        char *gt = strchr(a, '>');
        if (gt) {
          *gt = 0;
          int o = find_in(a, OUT_KEY, N_OUTS), j = find_in(gt + 1, IN_KEY, N_INS);
          if (o >= 0 && j >= 0) { for (int k = 0; k < N_OUTS; k++) if (s->dest[k] == j) s->dest[k] = -1; s->dest[o] = j; }
        }
      } else if (item[0] == 'q' && item[1] && !item[2] && strlen(val) >= 9) {
        int sq = hexv(item + 1, 1);
        if (sq >= 0 && sq < 16) {
          SeqSet &t = s->set[sq];
          t.len = val[0] - '0'; t.start = val[1] - '0'; t.reset = val[2] - '0';
          for (int k = 0; k < 6; k++) t.kmode[k] = val[3 + k] - '0';
          if (t.len < 1 || t.len > 8) t.len = 8;
          if (t.start < 1 || t.start > 8) t.start = 1;
          t.reset = t.reset ? 1 : 0;
          for (int k = 0; k < 6; k++) if (t.kmode[k] < 0 || t.kmode[k] > 2) t.kmode[k] = 0;
        }
      } else if (item[0] == 's' && strlen(item) == 3 && strlen(val) == 3 + 30) {
        int sq = hexv(item + 1, 1), si = item[2] - '0';
        if (sq >= 0 && sq < 16 && si >= 0 && si < 8) {
          Snap &p = s->seq[sq][si];
          p.type = hexv(val, 2); p.fam = val[2] - '0';
          if (p.type < 0 || p.type >= N_TYPES) p.type = 0;
          if (p.fam < 0 || p.fam > 2) p.fam = 0;
          for (int k = 0; k < 6; k++) {
            int sp = SNAP_KNOBS[k];
            p.v[k] = P_MIN[sp] + hexv(val + 3 + k * 3, 3) / 4095.0f * (P_MAX[sp] - P_MIN[sp]);
          }
          for (int k = 0; k < 4; k++) p.a[k] = hexv(val + 21 + k * 3, 3) / 4095.0f * 2.0f - 1.0f;
          p.saved = true;
        }
      } else {
        int p = find_key(item);
        if (p >= 0 && p < N_CONTROLS && !P_TRIG[p]) set_control(s, p, (float)atof(val), false);
      }
    }
    q = e;
  }
  s->cur = cur < 0 || cur > 15 ? 0 : cur;
  s->type_active = ta >= 0 && ta < N_TYPES ? ta : roundi(s->pv[P_TYPE]);
  s->held_out = s->held_in = -1;
  s->sel = 0;
  s->pk = PK_CHOOSE;
  s->recompute_src();
  s->sync_seq_params();
  s->reset_steps();
  s->bump();
}

// a control's new value: the mode and sequence settings react here
void set_control(Dist *s, int p, float v, bool from_user) {
  v = clampf(v, P_MIN[p], P_MAX[p]);
  if (P_NOPTS[p] || P_INT[p]) v = roundf(v);
  float before = s->pv[p];
  s->pv[p] = v;
  bool moved = before != v;
  int m = s->mode();
  // Latch: a knob turned while a step plays takes over from the step
  if (from_user && moved && (m == M_CV || m == M_TRIGGER)) {
    for (int k = 0; k < 6; k++) if (SNAP_KNOBS[k] == p) s->moved[k] = true;
    for (int k = 0; k < 4; k++) if (SNAP_ATTS[k] == p) s->moved[6 + k] = true;
    if (p == P_FAM) s->moved[10] = true;
  }
  if (p == P_SEQ_NUM && moved) { s->cur = (int)v - 1; s->sync_seq_params(); s->reset_steps(); }
  if (p == P_SEQ_LEN) { s->set[s->cur].len = (int)v; if (s->play_pos >= (int)v) s->play_pos = 0; }
  if (p == P_SEQ_START && moved) { s->set[s->cur].start = (int)v; s->pending_start = -1; s->reset_steps(); }
  if (p == P_SEQ_RESET) s->set[s->cur].reset = (int)v;
  for (int k = 0; k < 6; k++) if (POT_PARAM[k] == p) s->set[s->cur].kmode[k] = (int)v;
  if (p == P_RUN_MODE && moved) {
    if (v == M_SWITCH) s->type_active = roundi(before == M_SWITCH ? s->type_active : s->pv[P_TYPE]);
    s->pending_start = -1;
    s->reset_steps();
  }
  if (p == P_TYPE && moved && from_user && m == M_TRIGGER) s->pending_start = (int)(v / 37.0f * 8.0f);   // the start point, pending
  if (p == P_TYPE && moved && m == M_PRODUCER) s->type_active = (int)v;
  if (moved) s->bump();
}

// ---- mpc_engine glue ------------------------------------------------------------------------------------------------
void *create(const char *) {
  void *mem = calloc(1, sizeof(Dist));
  if (!mem) return nullptr;
  Dist *s = new (mem) Dist();
  s->init();
  return s;
}

void destroy(void *inst) {
  Dist *s = (Dist *)inst;
  s->destroy();
  s->~Dist();
  free(s);
}

void midi(void *, const uint8_t *, int) {}

void set_param(void *inst, const char *key, const char *val) {
  Dist *s = (Dist *)inst;
  float v = (float)atof(val);
  if (!strcmp(key, "state")) { load_state(s, val); return; }
  int p = find_key(key);
  if (p < 0) {
    if (!strcmp(key, "tap_cool_reset")) { s->last_tap = -1; }   // (tests only, as KutilXXL)
    return;
  }
  if (p < N_CONTROLS && !P_TRIG[p]) {
    float before = s->pv[p];
    set_control(s, p, v, true);
    if (s->pv[p] != before) s->note_touch(p);
    return;
  }
  if (p >= P_PT_FIRST && p < P_PT_FIRST + N_OUTS) {        // a cable as a parameter (presets, automation)
    int o = p - P_PT_FIRST, j = (int)lroundf(v) - 1;
    if (j < 0 || j >= N_INS) s->unplug(o);
    else if (s->dest[o] != j) s->connect(o, j);
    return;
  }
  if (p >= P_SRC_FIRST && p < P_SRC_FIRST + N_INS) {      // an input's pick list: which output feeds it
    int j = p - P_SRC_FIRST, o = (int)lroundf(v) - 1;
    if (o < 0 || o >= N_OUTS) { if (s->src[j] >= 0) s->unplug(s->src[j]); }
    else if (s->dest[o] != j) s->connect(o, j);
    return;
  }
  if (p == P_SEL || (p >= P_XO_FIRST && p < P_XO_FIRST + N_XO)) { s->bump(); return; }   // the engine owns these
  if (v < 0.5f) return;                                    // triggers fire on 1 only
  if (p >= P_STEP_1 && p <= P_STEP_8) {
    int st = p - P_STEP_1, m = s->mode();
    if (m == M_CV || m == M_TRIGGER) {                     // a tap jumps there
      for (int i = 0; i < s->set[s->cur].len; i++) if (s->step_index(i) == st) { s->play_pos = i; s->load_step(); break; }
    } else s->sel_step = st;                               // Producer / Switch: the step SAVE writes
    s->bump();
    return;
  }
  if (p == P_SAVE_STEP) {
    int m = s->mode();
    Snap &t = s->seq[s->cur][m == M_CV || m == M_TRIGGER ? s->step_index(s->play_pos) : s->sel_step];
    s->snap_from_knobs(t, m == M_SWITCH ? s->type_active : roundi(s->pv[P_TYPE]));
    t.saved = true;
    snprintf(s->touch, sizeof s->touch, "SAVED  SEQ %02d  STEP %d", s->cur + 1, s->active_step() + 1);
    s->bump();
    return;
  }
  if (p == P_ENC_PRESS) {                                  // the module's encoder click
    int m = s->mode();
    if (m == M_SWITCH) s->type_active = roundi(s->pv[P_TYPE]);
    else if (m == M_TRIGGER) {
      if (s->pending_start >= 0) { s->set[s->cur].start = s->pending_start + 1; s->pv[P_SEQ_START] = (float)(s->pending_start + 1); s->pending_start = -1; }
      s->reset_steps();
    }
    s->bump();
    return;
  }
  if (p >= P_TAP_FIRST && p < P_TAP_FIRST + N_OUTS + N_INS) { s->pick(p - P_TAP_FIRST); return; }
  if (p == P_PK_DONE) { s->connect_pair(); return; }        // CONNECT
  if (p == P_PK_CANCEL) { s->cancel_pick(); return; }       // CLEAR
  if (p == P_PK_UNPLUG) return;
}

int get_param(void *inst, const char *key, char *buf, int n) {
  Dist *s = (Dist *)inst;
  if (!strcmp(key, "display_rev")) return snprintf(buf, n, "%u", s->rev);
  if (!strcmp(key, "state")) return s->save(buf, n);
  size_t kl = strlen(key);
  char base[64];
  int suffix = 0;   // 1 = _display, 2 = _name
  if (kl > 8 && !strcmp(key + kl - 8, "_display")) { suffix = 1; kl -= 8; }
  else if (kl > 5 && !strcmp(key + kl - 5, "_name")) { suffix = 2; kl -= 5; }
  if (kl >= sizeof base) return 0;
  memcpy(base, key, kl);
  base[kl] = 0;
  int p = find_key(base);
  if (p < 0) return 0;
  if (suffix == 2) return 0;
  if (suffix == 1) {
    if (p >= N_CONTROLS) return 0;
    s->display(p, buf, n);
    return (int)strlen(buf);
  }
  if (p == P_PATCH_INFO) return snprintf(buf, n, "%s", s->info);
  if (p == P_PATCH_FROM) return snprintf(buf, n, "%s", s->from_s);
  if (p == P_PATCH_TO) return snprintf(buf, n, "%s", s->to_s);
  if (p >= P_SCR_MAIN_1 && p <= P_SCR_TIDAL_4) {
    int k = p - P_SCR_MAIN_1, which, line;
    if (k < 4) { which = 0; line = k + 1; }
    else if (k < 7) { which = 1; line = k - 3; }
    else if (k < 11) { which = 2; line = k - 6; }
    else { which = 3; line = k - 10; }
    s->screen(which, line, buf, n);
    return (int)strlen(buf) > 0 ? (int)strlen(buf) : snprintf(buf, n, " ");
  }
  if (p < N_CONTROLS) {
    if (P_TRIG[p]) return snprintf(buf, n, "0");
    if (P_NOPTS[p]) return snprintf(buf, n, "%d", roundi(s->pv[p]));
    return snprintf(buf, n, "%g", s->pv[p]);
  }
  if (P_TRIG[p]) return snprintf(buf, n, "0");
  return snprintf(buf, n, "%d", s->pic_value(p));
}

void render(void *, int16_t *out, int frames) { memset(out, 0, sizeof(int16_t) * 2 * frames); }

void process(void *inst, const int16_t *in, int16_t *out, int frames) { ((Dist *)inst)->process(in, out, frames); }

void song_pos(void *inst, double ppq, double bpm, int playing, int frames) {
  (void)frames;
  ((Dist *)inst)->song_pos(ppq, bpm, playing);
}

const mpc_engine_t API = {create, destroy, midi, set_param, get_param, render, process, song_pos};

}  // namespace

extern "C" const mpc_engine_t *mpc_engine(void) { return &API; }
