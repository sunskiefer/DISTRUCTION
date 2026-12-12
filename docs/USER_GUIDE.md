# DISTRUCTION user guide (0.2.3)

DISTRUCTION is an insert effect for the Akai Force / MPC OS. Put it on an audio track, a bus or the master. It has
five pages: **MAIN**, **SEQ**, **LFO**, **TIDAL** and **RANDOM**. Move between them with MPC's own page tabs at the
bottom of the plugin screen.

Every control is on a Q-Link of its page. Touch a control and the data wheel moves it.

- [1. The sound path](#1-the-sound-path)
- [2. MAIN](#2-main)
- [3. The families: S, X, O](#3-the-families-s-x-o)
- [4. The 37 types](#4-the-37-types)
- [5. Patching cables](#5-patching-cables)
- [6. The CV inputs and the ATT knobs](#6-the-cv-inputs-and-the-att-knobs)
- [7. SEQ: running modes and steps](#7-seq-running-modes-and-steps)
- [8. LFO](#8-lfo)
- [9. TIDAL](#9-tidal)
- [10. RANDOM](#10-random)
- [11. Presets](#11-presets)
- [12. Install and remove](#12-install-and-remove)
- [13. Panel editor](#13-panel-editor)
- [14. Tips](#14-tips)

---

## 1. The sound path

```
IN L / IN R → XOVER split ─┬─ highs → LPF IN → distortion (TYPE in its FAM) → LPF OUT ─┬→ OUT L / OUT R
                           └─ lows (clean) ─────────────────────────────────────────────┘
```

- **XOVER**: the crossover. Frequencies below it pass through clean and only those above are distorted (20 Hz to
  2 kHz). Fully left distorts everything. Use it to keep a kick or bass solid while the top gets dirty.
- **LPF IN**: a low-pass filter before the distortion. Turning it down gives a darker, smoother drive. Fully right is
  open.
- **LPF OUT**: a low-pass filter after the distortion, to tame fizz. Fully right is open.
- **GAIN**: how hard the signal drives the distortion, from -12 to +54 dB. The output is kept near the input level, so
  more GAIN means more distortion, not more volume.
- **MOD** and **BIAS**: what they do depends on the type (see [section 4](#4-the-37-types)). When a type doesn't use
  one of them, the screen says **NO MOD** or **NO BIAS**, like the dots in the module's manual.

A soft limiter at the very end keeps the output from clipping.

## 2. MAIN

![MAIN](img/page_main.png)

- **Screen**: line 1 is the type number and name. Line 2 is the family. Line 3 is the last control you moved and its
  value. Line 4 is the running mode, or what to tap next while you are patching. The picture on the right shows the
  type (see [section 4](#4-the-37-types)).
- **TYPE**: the encoder that picks one of the 37 types. Tapping the screen is the module's encoder press (used in
  SWITCH and TRIGGER mode, see [section 7](#7-seq-running-modes-and-steps)).
- **FAM**: the family, **S**, **X** or **O**.
- **GAIN, MOD, BIAS, XOVER, LPF IN, LPF OUT**: the six main knobs.
- **The four small knobs** under GAIN, MOD, BIAS and XOVER (marked − / +): how much, and in which direction, a cable
  plugged into that jack moves the knob.
- **The jacks**: the CV inputs TYPE, FAM, GAIN, MOD, BIAS, XOVER, LPF IN and LPF OUT. IN L / IN R and OUT L / OUT R
  show the audio path; they are not patchable.

## 3. The families: S, X, O

- **S (standard)**: the distortion as it is, clean and direct.
- **X (extreme)**: the distortion inside a tube amp. A preamp drives it, then a power stage that sags on loud hits,
  a tone stack (bass lift, mid scoop, presence) and a speaker that rolls off the top. It is thicker, darker and more
  compressed than S.
- **O (offset)**: BIAS shifts the frequency of what the distortion adds, like a frequency shifter on the harmonics
  only. Small amounts give movement; larger amounts go metallic and inharmonic.

## 4. The 37 types

For the waveshapers, the MAIN screen draws the curve: input across, output up. The bright line is MOD
fully left and the faint lines show MOD turning right. For the other types, the screen names what they do in two words. The MOD and BIAS columns say which knobs the type uses.

| # | Type | What it is | MOD | BIAS |
|---|---|---|---|---|
| 01 | Disto | Analog limiter | yes | yes |
| 02 | SftClp | Soft clip (curve on screen) | yes | yes |
| 03 | HardClp | Hard clip (curve on screen) | yes | yes |
| 04 | StrgrC | Waveshaper (curve on screen) | yes | yes |
| 05 | Crest | Waveshaper (curve on screen) | yes | yes |
| 06 | Fezz | Waveshaper (curve on screen) | yes | yes |
| 07 | Fuss | Waveshaper (curve on screen) | yes | yes |
| 08 | Attrac | Chaotic attractor | yes | yes |
| 09 | SmartE | Waveshaper (curve on screen) | yes | yes |
| 10 | Sstrgi | Waveshaper (curve on screen) | yes | yes |
| 11 | WavFld | Wave folder (curve on screen) | yes | yes |
| 12 | NoizE | Waveshaper (curve on screen) | - | yes |
| 13 | Antipol | Waveshaper (curve on screen) | yes | yes |
| 14 | Anti+ | Waveshaper (curve on screen) | yes | yes |
| 15 | Cross | Crossover distortion (curve on screen) | yes | yes |
| 16 | Cubic | Cubic curve (curve on screen) | - | yes |
| 17 | Vshpe | V-shape fold (octave up) (curve on screen) | yes | yes |
| 18 | Square | Squared fold (curve on screen) | - | yes |
| 19 | Lowfi | Op-amp slew | yes | - |
| 20 | Lowrfi | Nonlinear slew | yes | yes |
| 21 | BrwnNz | Random-walk noise | yes | - |
| 22 | Filter | Shaper + resonant low-pass | yes | yes |
| 23 | DwnSpl | Sample & hold (downsampling) | yes | yes |
| 24 | Bitcrsh | Bit-depth crush | yes | yes |
| 25 | Jelly | Envelope driven | yes | yes |
| 26 | Fractl | Chaotic feedback | yes | yes |
| 27 | Accum | Modulator-like accumulator | yes | - |
| 28 | TimeFr | Time freeze | yes | yes |
| 29 | Clicks | Vinyl clicks | yes | yes |
| 30 | ChastB | Float mantissa crush | yes | yes |
| 31 | SuspB | Float exponent crush | - | yes |
| 32 | VariWS | Variable waveshaper (curve on screen) | yes | yes |
| 33 | Vinyl | RIAA curve + stylus | yes | - |
| 34 | Vynil | Vinyl + DC | - | yes |
| 35 | Bounce | Ball in a cylinder | yes | yes |
| 36 | Zippy | Lorenz chaos | yes | yes |
| 37 | Valve | Valve stage (curve on screen) | yes | yes |

## 5. Patching cables

The modulators' outputs are on the LFO, TIDAL and RANDOM pages. Their inputs are on every page.

**To plug a cable:**
1. Tap a jack. A red ring marks it, and line 4 of the screen says what to tap next: **TAP THE INPUT** if you started
   on an output, **TAP THE OUTPUT** if you started on an input.
2. Go to any page and tap the other end. The cable is made and drawn, and the ring goes away.

![A jack picked: the ring and the screen hint](img/patch_picked.png)

You can start from either end. Tapping another jack of the same kind (input then input, for example) moves the ring
there.

**To unplug a cable:** tap the same two jacks again, or tap a patched input twice.

**How cables are drawn:**
- When both ends are on the same page, the whole cable is drawn between them.
- When the other end is on another page, the cable leaves through the side of the screen toward that page: right for
  pages further along the tabs, left for pages before. On the other page, the cable comes in from the opposite side.
- Each output has its own cable colour, the same on every page.

**Rules:** an output feeds one input at a time, and each input takes one cable. A new cable into an input that
already has one replaces the old one.

Cables are saved with your presets and with the project.

## 6. The CV inputs and the ATT knobs

- **TYPE IN**: moves the type (in CV mode it picks the step; in TRIGGER mode each pulse moves to the next step).
- **FAM IN**: switches the family.
- **GAIN IN, MOD IN, BIAS IN, XOVER IN**: move their knob. The small ATT knob under each sets how far and in which
  direction (left of centre turns the cable upside down).
- **LPF IN IN, LPF OUT IN**: move the two filters.

## 7. SEQ: running modes and steps

![SEQ](img/page_seq.png)

**RUN MODE:**
- **PRODUCER**: the panel plays as you set it. Tap a step tile (1 to 8) to pick it, then **SAVE** to store the panel
  into it (type, family, the six knobs and the four ATT knobs). Saved steps are dark red; the playing or picked step
  is bright red.
- **SWITCH**: turning TYPE only gets the next type ready (the screen shows **NEXT**). Tap the screen to switch to it.
- **CV**: TYPE picks the step, from the knob plus the cable in TYPE IN.
- **TRIGGER**: each pulse into TYPE IN moves to the next step. With no cable there, it steps at each RATE division
  while the song plays. Turning TYPE sets where the sequence starts; tap the screen to restart from there.

**The other controls:**
- **#SEQ**: which of the 16 sequences.
- **#STEPS**: how many steps play. **START**: the first step.
- **RESET**: **INST** jumps at once; **NEXT** waits for the next step.
- **RATE**: the TRIGGER clock when no cable is in TYPE IN (1/1 to 1/32, with triplets).
- **GAIN to LPF OUT** (the bottom row of boxes): how each knob takes over while steps play.
  - **LATCH**: the knob takes over once you move it.
  - **RELAT**: turning moves the step's value by how far you turn.
  - **OVRD**: the knob always wins.

## 8. LFO

![LFO](img/page_lfo.png)

- **Outputs**: **SINE, TRI, RMP UP, RMP DN, SQUARE, STEPPED** each send their own wave all the time. **OUT** sends the
  wave picked with **WAVE**.
- **SYNC**: FREE (FREQ sets the rate) or locked to the song, from 8 bars to 1/32 with triplets.
- **SLOW**: makes FREQ ten times slower.
- **FREQ**: the rate. **S&H**: samples the wave in steps. **PW**: the width of SQUARE. **SMOOTH**: rounds the wave
  off. **OFFSET** and **SCALE**: where the wave sits and how big it is.
- **Inputs**: a CV input for each knob, and **RESET**, which restarts the wave.

## 9. TIDAL

![TIDAL](img/page_tidal.png)

A slope generator, after Mutable Instruments' Tides.

- **RAMP**: **AD** (one rise and fall per pulse into TRIG), **CYCLE** (repeats on its own) or **AR** (rises while TRIG
  is high, falls when it goes low).
- **RANGE**: LOW, MED or HIGH (audio rate).
- **OUTPUT**: what OUT 1 to 4 carry: **GATES**, **AMP**, **SLOPE** or **FREQ**.
- **SYNC**: FREE or locked to the song. A cable in **CLOCK** sets the rate instead.
- **FREQ, SHAPE, SLOPE, SMOOTH, SHIFT**: the rate, the curve, the rise/fall balance, the rounding and the spread
  between the four outputs.
- **Inputs**: a CV input for each knob, plus **V/OCT** (follows a pitch voltage), **TRIG** and **CLOCK**.

## 10. RANDOM

![RANDOM](img/page_random.png)

A random generator, after Mutable Instruments' Marbles.

- **T1, T2, T3**: random gates. **RATE** (or **SYNC**) sets how often. **T MODE** sets their character: COIN,
  CLUSTR or DRUMS. **T BIAS** sets the odds between them; **JITTER** loosens the timing; **T RANGE** multiplies the
  rate (x1/4, x1, x4).
- **X1, X2, X3**: random stepped voltages. **SPREAD** sets how far they wander, **X BIAS** pushes them up or down,
  **STEPS** snaps them to the scale picked with **X SCALE** (MAJOR, MINOR, PENTA, PELOG, BHAIRAV, SHRI). **X MODE**
  (IDENT, BUMP, TILT) sets how the three relate; **X RANGE** sets their range.
- **Y**: a slower random line. **Y DIV** sets how much slower.
- **DEJA VU**: how often the last **LENGTH** values come back instead of new ones. The **T** and **X** tiles choose
  whether it applies to the gates, the voltages or both.
- **Inputs**: a CV input for RATE, T BIAS, JITTER, DEJA VU, SPREAD, X BIAS and STEPS.

## 11. Presets

Open MPC's preset menu at the top of the plugin.

- **Init**: everything at rest, no cables.
- **`<nn> <type> <fam>`**: every type in every family, for example `11 WavFld S` or `37 Valve X`.
- **`PATCH ...`** (29 presets): patched with modulation, for example an LFO pumping GAIN or TIDAL sweeping the
  crossover. They load with their cables; tap the jacks to change or unplug them.

Save your own presets the normal MPC way. There is no slot limit, and they keep everything: knobs, cables and the
saved sequencer steps.

## 12. Install and remove

Pick the zip for your device:

| Device | Zip |
|---|---|
| Akai Force and the Gen1 MPCs (32-bit), MPC OS 3.x | `DISTRUCTION-0.2.3-mpc-armv7.zip` |
| Gen2 MPCs: Live III, XL, One G2, Key 37 G2 (64-bit) | `DISTRUCTION-0.2.3-mpc-aarch64.zip` |
| Any MPC on MPC OS 3.10.1 and later | `DISTRUCTION-0.2.3-mpc-sdk.zip` |

**armv7 and aarch64 zips:**
1. Unzip the zip.
2. Follow `INSTALL.md` inside. The scripted install (`install.sh`) needs root shell access to the device; `INSTALL.md`
   also has the manual steps. MPC is restarted, and its settings file is backed up first.
3. To remove the plugin, run `uninstall.sh` from the same folder.

**SDK zip (MPC OS 3.10.1 and later):** unzip it and copy the `L'Cronx - VST - DISTRUCTION` folder into a Synths folder
on the device. It holds both the 32-bit and the 64-bit plugin, and the MPC picks the right one.

## 13. Panel editor

The source build makes `build/DISTRUCTION-panel-editor.html`. Open it in any browser to arrange the panel your way:
drag every control and every name, change knob sizes, align and spread them. Anything that overlaps shows red.
**EXPORT** writes `userlayout.json`; put it in the source's `art/` folder and build. The art, the skin and the touch
areas all follow it.

## 14. Tips

- **Bass stays solid**: set XOVER around 120 to 200 Hz on a bass or kick so only the top distorts.
- **X for character**: the same type in X sounds like it's played through an amp. Try `01 Disto X` or `37 Valve X`.
- **Moving distortion**: patch LFO TRI into GAIN IN and set the GAIN ATT to taste for a rhythmic drive.
- **Glitch**: patch RANDOM T1 into TYPE IN, set RUN MODE to TRIGGER and save a few steps with different types.
- **Tame the fizz**: bring LPF OUT down a little on bright types such as Bitcrsh, DwnSpl and HardClp.
