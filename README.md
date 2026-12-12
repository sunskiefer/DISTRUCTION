# DISTRUCTION

A multi-distortion effect for the Akai Force / MPC OS (VST2, ARMv7), by L'Cronx.

DISTRUCTION is its own recreation of the distortion engine of the Ohm Force Ohmicide Eurorack module: 37 distortion types in
three families, a crossover that keeps the lows clean, low-pass filters before and after the distortion, and the
module's four running modes with a step sequencer. Three modulators are built in: an LFO, a TIDAL slope generator and
a RANDOM generator. You patch them with cables by touch, across all the pages. The panel is drawn in the look of the
HOMICIDE kick panel.

![MAIN page](docs/img/page_main.png)

**Status: 0.2.3.** Tested on an Akai Force with MPC OS 3.9.1 (2026-12-12). The Gen2 (64-bit) build is tested on
64-bit ARM in an emulator, not yet on a Gen2 device.

| Device | Download |
|---|---|
| Akai Force and the Gen1 MPCs (32-bit), MPC OS 3.x | `DISTRUCTION-0.2.3-mpc-armv7.zip` |
| Gen2 MPCs: Live III, XL, One G2, Key 37 G2 (64-bit) | `DISTRUCTION-0.2.3-mpc-aarch64.zip` |
| Any MPC on MPC OS 3.10.1 and later, copied by hand | `DISTRUCTION-0.2.3-mpc-sdk.zip` |

The full manual is in **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)**.

## What's in it
- **37 distortion types**, from soft and hard clipping through wave folders and chaotic attractors to bit crushing,
  sample-rate reduction, vinyl, a bouncing ball and a valve stage. The MAIN screen draws the curve of the 18
  waveshapers and names what the other 19 do.
- **Three families**:
  - **S**: the distortion as it is.
  - **X**: inside a tube amp, with preamp, power stage sag, tone stack and speaker.
  - **O**: BIAS shifts the frequency of the harmonics the distortion adds.
- **XOVER**, **LPF IN** and **LPF OUT**: keep the bass clean, and filter before and after the distortion.
- **SEQ page**: the module's PRODUCER, SWITCH, CV and TRIGGER modes. It has 16 sequences of up to 8 steps, plus START,
  #STEPS, RESET, RATE and how each knob takes over from a step (LATCH, RELAT, OVRD).
- **LFO page**: six waves, each on its own output, plus OUT. It syncs to the song tempo and has a SLOW mode.
- **TIDAL page**: a slope generator with AD, CYCLE and AR ramps, four outputs (GATES, AMP, SLOPE, FREQ), a clock input
  and V/OCT.
- **RANDOM page**: random gates (T1 to T3), random stepped voltages (X1 to X3, snapped to a scale), a slow random line
  (Y) and DEJA VU.
- **Patching by touch**: tap a jack, then tap the other end on the same page or any other page, and the cable is made.
  Cables are drawn on the panel. When the other end is on another page, the cable runs off the screen edge toward that
  page.
- **149 factory presets**: every type in every family, plus 29 `PATCH` presets that load with modulation cables
  already plugged. Your own presets save the normal MPC way, with no slot limit, and keep the cables and the saved
  sequencer steps.
- **Q-Links**: every control is on a Q-Link of its page. Touch a control and the data wheel moves it.

| | | |
|---|---|---|
| ![LFO](docs/img/page_lfo.png) | ![TIDAL](docs/img/page_tidal.png) | ![RANDOM](docs/img/page_random.png) |
| LFO | TIDAL | RANDOM |

## Install
Download the zip for your device from the [Releases](https://github.com/sunskiefer/DISTRUCTION/releases) page.

- **armv7 / aarch64 zips:** unzip and follow `INSTALL.md` inside. The scripted install needs root shell access to the
  device; the manual steps are in the same file. To remove the plugin, run `uninstall.sh`.
- **SDK zip (MPC OS 3.10.1 and later):** unzip it and copy the `L'Cronx - VST - DISTRUCTION` folder into a Synths
  folder on the device. It holds both the 32-bit and the 64-bit plugin.

## Patching in short
1. Tap a jack. A red ring marks it, and the screen says what to tap next.
2. Go to any page and tap the other end: an output if you started on an input, or an input if you started on an
   output. The cable is made and drawn.
3. To unplug, tap the same two jacks again, or tap a patched input twice.

An output feeds one input at a time. A new cable into an input that already has one replaces it.

## Build from source
`./build.sh` builds the Force / Gen1 (ARMv7) plugin and its skin into `build/package/`, and `ARCH=aarch64 ./build.sh`
the Gen2 one into `build/package-aarch64/`. It needs Python 3 with Pillow and
numpy, rsvg-convert, a host gcc and Zig (`pip install ziglang`). The tests run as ARM code in qemu: `bash
test/run_tests.sh` (and `ARCH=aarch64 bash test/run_tests.sh`). The release zips are made with the catalog's packaging
tools in `third_party/mpc-release-tools` (`release.py`, `sdk_zip.py`, `catalog_check.py`).

## Licence
DISTRUCTION's own code and art: [PolyForm Noncommercial 1.0.0](LICENSE).

Bundled third-party code belongs to its authors under their own licences:
- [mpc-vst-plugins](https://github.com/sd88me/mpc-vst-plugins) (MIT), by sd88me: the VST2 wrapper and the skin tools.
- Mutable Instruments' Tides 2 and Marbles code (MIT), by Émilie Gillet: the TIDAL and RANDOM modulators.

DISTRUCTION's distortion engine is its own code, recreating the Ohm Force Ohmicide Eurorack module. DISTRUCTION is an independent
recreation and is not affiliated with Ohm Force.

Tips: [ko-fi.com/lcronx](https://ko-fi.com/lcronx)
