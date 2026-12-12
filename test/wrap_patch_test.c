/* Patching through the real VST2 wrapper (stock, as PhyXXL), the way MPC drives it: setParameter toggles on the jack
 * buttons, audio blocks in between (an effect), then the picture parameters read back with getParameter and the values
 * the wrapper reports to MPC (audioMasterAutomate). Built for ARM, run in qemu. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include "params.h"
typedef struct AEffect AEffect;
typedef intptr_t (*cb)(AEffect*,int32_t,int32_t,intptr_t,void*,float);
struct AEffect { int32_t magic; intptr_t (*d)(AEffect*,int32_t,int32_t,intptr_t,void*,float);
 void*p; void (*setP)(AEffect*,int32_t,float); float (*getP)(AEffect*,int32_t);
 int32_t np,npar,ni,no,flags; intptr_t r1,r2; int32_t a,b,c; float io; void*obj,*user; int32_t uid,ver;
 void (*pr)(AEffect*,float**,float**,int32_t); void*pdr; char f[56]; };
extern AEffect* VSTPluginMain(cb);
static float reported[NPARAMS];
static intptr_t host(AEffect*e,int32_t op,int32_t i,intptr_t v,void*p,float o){ static double ti[16]; if (op == 7) return (intptr_t)ti;
  if (op == 0 && i >= 0 && i < NPARAMS) reported[i] = o; return 0; }
static int find(const char *k) { for (int i = 0; i < NPARAMS; i++) if (!strcmp(PARAMS[i].key, k)) return i; return -1; }
static void run(AEffect *a, int blocks) { float L[128], R[128], I0[128] = {0}, I1[128] = {0}, *o[2] = {L, R}, *in[2] = {I0, I1};
  for (int k = 0; k < blocks; k++) a->pr(a, in, o, 128); }
static int fails;
#define CHECK(c, ...) do { printf("%s ", (c) ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); if (!(c)) fails++; } while (0)
static void tap(AEffect *a, const char *k) { int i = find(k); float v = a->getP(a, i); a->setP(a, i, v > 0.5f ? 0.0f : 1.0f); run(a, 60); }
static int opt_of(const char *key, const char *name) { int p = find(key); for (int k = 0; k < PARAMS[p].nopts; k++) if (!strcmp(PARAMS[p].opts[k], name)) return k; return -1; }
static int shown(const char *key) { int p = find(key); return (int)lroundf(reported[p] * (PARAMS[p].nopts - 1)); }
int main(void) {
  AEffect *a = VSTPluginMain(host);
  a->d(a, 12, 0, 1, 0, 0);
  run(a, 60);
  tap(a, "tap_lfo_tri");
  CHECK(shown("sel") == opt_of("sel", "LFO TRI"), "tap LFO TRI: ring on LFO TRI reported to MPC (sel %d)", shown("sel"));
  tap(a, "tap_cv_gain");
  CHECK(shown("src_cv_gain") == opt_of("src_cv_gain", "LFO TRI"), "then GAIN on MAIN: GAIN's cable picture = LFO TRI (%d)", shown("src_cv_gain"));
  CHECK(shown("xo_lfo_tri_main") == 1, "LFO TRI's cable to MAIN shown on LFO");
  CHECK(shown("sel") == 0, "ring cleared");
  tap(a, "tap_lfo_sine"); tap(a, "tap_lfo_cv_pw");
  CHECK(shown("src_lfo_cv_pw") == opt_of("src_lfo_cv_pw", "LFO SINE"), "same page: LFO SINE > LFO PW whole cable (%d)", shown("src_lfo_cv_pw"));
  tap(a, "tap_cv_mod"); tap(a, "tap_td_out1");
  CHECK(shown("src_cv_mod") == opt_of("src_cv_mod", "TIDAL OUT 1"), "input first, then output: MOD < TIDAL OUT 1 (%d)", shown("src_cv_mod"));
  tap(a, "tap_lfo_tri"); tap(a, "tap_cv_gain");
  CHECK(shown("src_cv_gain") == 0 && shown("xo_lfo_tri_main") == 0, "the same pair again: unplugged, both pictures off");
  { struct timespec ts = {0, 450000000}; tap(a, "tap_cv_mod"); nanosleep(&ts, 0); tap(a, "tap_cv_mod"); }   /* a real second tap, not the Force's doubled touch (0.4 s guard) */
  CHECK(shown("src_cv_mod") == 0, "tap a patched input twice: unplugged");
  a->d(a, 1, 0, 0, 0, 0);
  printf(fails ? "FAILED (%d)\n" : "PASSED\n", fails);
  return fails != 0;
}
