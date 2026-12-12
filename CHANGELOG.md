# Changelog

## 0.2.3 (2026-12-12): the Gen2 MPCs and the new MPC OS
- **Gen2 MPCs:** a 64-bit (aarch64) build for the MPC Live III, XL, One G2 and Key 37 G2
  (`DISTRUCTION-0.2.3-mpc-aarch64.zip`).
- **MPC OS 3.10.1 and later:** an SDK zip with both builds in one folder, copied by hand into a Synths folder
  (`DISTRUCTION-0.2.3-mpc-sdk.zip`).
- The plugin itself is the same as 0.2.2. Tested on an Akai Force with MPC OS 3.9.1; the Gen2 build is tested on
  64-bit ARM (QEMU), not yet on a Gen2 device.

## 0.2.2 (2026-12-12): patching rebuilt
- Patching and cables rebuilt on HOMICIDE's method: tap a jack, then tap the other end on any page. Tap the same pair
  again, or a patched input twice, to unplug.
- Cables drawn with HOMICIDE's cable code. A cable between two jacks of one page is drawn whole; a cable to another
  page runs off the screen edge toward that page and comes in from the edge on the other page.
- The effect runs on the same wrapper setup as PhyXXL.
- The SEQ page no longer repeats MAIN's jacks.

## 0.1.x (2026-12-11): test builds
- The X family rebuilt as a tube amp (preamp, power stage sag, tone stack, speaker), so S and X sound clearly
  different.
- Vshpe, Square, DwnSpl and Bounce corrected to the Ohmicide manual.
- 29 `PATCH` factory presets with modulation cables.

## 0.1.0 (2026-12-11)
First build: 37 distortion types in the families S, X and O following the Ohmicide Eurorack manual; the running
modes PRODUCER, SWITCH, CV and TRIGGER with 16 sequences of 8 steps; LFO, TIDAL (Mutable Tides 2) and RANDOM
(Mutable Marbles) modulators; 149 factory presets; the DISTRUCTION Panel Editor.
