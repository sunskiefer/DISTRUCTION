#!/usr/bin/env python3
"""Writes presets.json, DISTRUCTION's factory bank (MPC's PRESET menu lists them; user presets save the normal MPC way).

    python3 tools/presets.py

Every preset sets every control and every cable, so picking one always gives the same sound:
  - Init
  - each of the 37 distortions in each family (S, X, O): 111 starting points, named "<nn> <type> <fam>"
  - patched presets: the LFO, TIDAL and RANDOM modulators wired into the module's CV inputs
The values are in the parameters' own units (knobs 0..1, BIAS and the CV amounts -1..1) or an option's label.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec  # noqa: E402

BASE = {c["key"]: c["default"] for c in spec.CONTROLS if c["kind"] != "button"}
CABLES_OFF = {"pt_" + o["key"]: "-" for o in spec.OUTS}
IN_LONG = {j["key"]: spec.jack_long(j) for j in spec.INS}

# per family: GAIN, MOD, BIAS (O shifts the frequency by BIAS, so a little shift by default)
FAM_SET = {"S": (0.45, 0.5, 0.0), "X": (0.50, 0.5, 0.0), "O": (0.45, 0.5, 0.35)}
# a few types sound best with their own settings (MOD / GAIN), the rest take the family's
TYPE_SET = {
    "Disto": {"mod": 0.35}, "Crest": {"gain": 0.4}, "WavFld": {"gain": 0.38, "mod": 0.6},
    "NoizE": {"gain": 0.35}, "Lowfi": {"mod": 0.6, "lpf_out": 0.8}, "BrwnNz": {"mod": 0.4},
    "Bitcrsh": {"mod": 0.55}, "DwnSpl": {"mod": 0.6}, "Jelly": {"mod": 0.45}, "Fractl": {"mod": 0.4},
    "TimeFr": {"mod": 0.3}, "Vinyl": {"mod": 0.7, "lpf_out": 0.78}, "Valve": {"gain": 0.38},
    "Square": {"gain": 0.35, "lpf_out": 0.85}, "Clicks": {"mod": 0.6},
}


def preset(name, values, cables=None):
    if cables:
        name = "PATCH " + name                    # presets with cables, named as in HOMICIDE
    # the running mode first: in PRODUCER, CV and TRIGGER the TYPE set after it is the one heard
    v = {"run_mode": values.get("run_mode", BASE["run_mode"])}
    v.update(CABLES_OFF)
    v.update(BASE)
    v.update(values)
    for o, j in (cables or {}).items():
        v["pt_" + o] = IN_LONG[j]
    assert len(name) <= 24, name
    return {"name": name, "values": v}


def bank():
    P = [preset("Init", {})]
    for f in spec.FAMS:
        for t, (tn, _m, _b) in enumerate(spec.TYPES):
            g, m, b = FAM_SET[f]
            vals = {"type": spec.TYPE_NAMES[t], "fam": f, "gain": g, "mod": m, "bias": b}
            vals.update(TYPE_SET.get(tn, {}))
            P.append(preset("%02d %s %s" % (t + 1, tn, f), vals))
    T = {n: spec.TYPE_NAMES[i] for i, (n, _a, _b) in enumerate(spec.TYPES)}
    P += [
        preset("LFO Gain Pump", {"type": T["Disto"], "att_gain": 0.7, "lfo_wave": "SINE", "lfo_sync": "1/4"},
               {"lfo_sine": "cv_gain"}),
        preset("LFO Bias Wobble", {"type": T["WavFld"], "gain": 0.4, "att_bias": 0.5, "lfo_sync": "1/8"},
               {"lfo_tri": "cv_bias"}),
        preset("LFO Filter Breath", {"type": T["SftClp"], "gain": 0.55, "lfo_freq": 0.3, "lfo_slow": "ON"},
               {"lfo_sine": "cv_lpf_out"}),
        preset("S&H Bitcrush", {"type": T["Bitcrsh"], "att_mod": 0.8, "lfo_sample": 0.6, "lfo_sync": "1/16"},
               {"lfo_stepped": "cv_mod"}),
        preset("Square Gate Grit", {"type": T["HardClp"], "att_gain": 0.9, "lfo_pw": 0.3, "lfo_sync": "1/8"},
               {"lfo_square": "cv_gain"}),
        preset("Ramp Xover Climb", {"type": T["Fuss"], "att_xover": 0.8, "lfo_sync": "1 BAR"},
               {"lfo_up": "cv_xover"}),
        preset("Ramp Down Fold", {"type": T["WavFld"], "att_mod": 0.7, "lfo_sync": "1/2"},
               {"lfo_down": "cv_mod"}),
        preset("Fractal Drift", {"type": T["Fractl"], "att_mod": 0.5, "lfo_freq": 0.25, "lfo_slow": "ON"},
               {"lfo_sine": "cv_mod"}),
        preset("Jelly Wobble", {"type": T["Jelly"], "att_mod": 0.6, "lfo_sync": "1/8T"}, {"lfo_tri": "cv_mod"}),
        preset("Downsample Sweep", {"type": T["DwnSpl"], "att_mod": 0.9, "lfo_sync": "2 BARS"},
               {"lfo_tri": "cv_mod"}),
        preset("Tidal Mod Swell", {"type": T["Crest"], "att_mod": 0.8, "td_freq": 0.3, "td_ramp": "CYCLE"},
               {"td_out1": "cv_mod"}),
        preset("Tidal Xover Sweep", {"type": T["HardClp"], "att_xover": 0.9, "td_sync": "1 BAR"},
               {"td_out1": "cv_xover"}),
        preset("Tidal Gain Env", {"type": T["Disto"], "att_gain": 0.8, "td_ramp": "AD", "td_sync": "1/4",
                                       "td_shape": 0.3}, {"td_out1": "cv_gain"}),
        preset("Tidal Quad Motion", {"type": T["VariWS"], "att_mod": 0.6, "att_bias": 0.4, "td_output": "AMP",
                                     "td_sync": "2 BARS"}, {"td_out1": "cv_mod", "td_out2": "cv_bias",
                                                            "td_out3": "cv_lpf_out"}),
        preset("Tidal Shift Bias O", {"type": T["Cubic"], "fam": "O", "bias": 0.2, "att_bias": 0.5,
                                      "td_sync": "1/2"}, {"td_out2": "cv_bias"}),
        preset("Random Type Jump", {"type": T["Disto"], "mb_sync": "1/8", "mb_x_range": "+5 V", "mb_x_spread": 0.6},
               {"mb_x1": "cv_type"}),
        preset("Random Fam Flip", {"type": T["Fezz"], "mb_sync": "1/4", "mb_x_range": "+5 V"}, {"mb_x2": "cv_fam"}),
        preset("Random Bias Steps", {"type": T["Antipol"], "att_bias": 0.6, "mb_sync": "1/16", "mb_x_steps": 0.8},
               {"mb_x3": "cv_bias"}),
        preset("Random Gain Hits", {"type": T["Attrac"], "att_gain": 0.9, "mb_t_mode": "DRUMS", "mb_sync": "1/16",
                                    "td_ramp": "AD", "td_shape": 0.2},
               {"mb_t1": "td_trig", "td_out1": "cv_gain"}),
        preset("Deja Vu Loop", {"type": T["SmartE"], "att_mod": 0.7, "mb_deja_vu": 0.85, "mb_length": 0.4,
                                "mb_sync": "1/8"}, {"mb_y": "cv_mod"}),
        preset("Clock Crunch", {"type": T["Bitcrsh"], "att_mod": 0.7, "mb_sync": "1/8", "td_ramp": "AD",
                                "td_shape": 0.25}, {"mb_t2": "td_trig", "td_out1": "cv_mod"}),
        preset("Vinyl Wear", {"type": T["Vinyl"], "mod": 0.8, "lpf_out": 0.72, "att_mod": 0.3, "lfo_freq": 0.2,
                              "lfo_slow": "ON"}, {"lfo_sine": "cv_mod"}),
        preset("Valve Warmth", {"type": T["Valve"], "fam": "X", "gain": 0.35, "lpf_out": 0.85}),
        preset("Bass Safe Crush", {"type": T["Bitcrsh"], "xover": 0.45, "mod": 0.6}),
        preset("Bass Safe Fuzz", {"type": T["Fuss"], "xover": 0.4, "gain": 0.6}),
        preset("Dark Fezz", {"type": T["Fezz"], "lpf_in": 0.7, "lpf_out": 0.6}),
        preset("Freeze Stutter", {"type": T["TimeFr"], "att_mod": 0.9, "lfo_pw": 0.4, "lfo_sync": "1/8"},
               {"lfo_square": "cv_mod"}),
        preset("Clicks Machine", {"type": T["Clicks"], "att_mod": 0.6, "mb_sync": "1/16"}, {"mb_y": "cv_mod"}),
        preset("Bounce Ball", {"type": T["Bounce"], "att_bias": 0.5, "lfo_sync": "1/2"}, {"lfo_down": "cv_bias"}),
        preset("Zippy Tracker", {"type": T["Zippy"], "att_mod": 0.6, "mb_sync": "1/32"}, {"mb_x1": "cv_mod"}),
        preset("Suspended Bass", {"type": T["SuspB"], "xover": 0.3, "gain": 0.5}),
        preset("Chaste Bass", {"type": T["ChastB"], "xover": 0.3, "gain": 0.5}),
        preset("Accum Feedback", {"type": T["Accum"], "mod": 0.55, "att_mod": 0.3, "lfo_freq": 0.35},
               {"lfo_tri": "cv_mod"}),
        preset("Brown Noise Air", {"type": T["BrwnNz"], "mod": 0.5, "lpf_out": 0.8}),
        preset("O Ring Shift", {"type": T["SftClp"], "fam": "O", "bias": 0.6, "att_bias": 0.4, "lfo_freq": 0.3},
               {"lfo_sine": "cv_bias"}),
        preset("CV Mode Start", {"run_mode": "CV", "type": T["Disto"]}, {"lfo_tri": "cv_type"}),
        preset("Trigger Mode Start", {"run_mode": "TRIGGER", "trig_rate": "1/4", "type": T["Disto"]}),
    ]
    names = [p["name"] for p in P]
    assert len(names) == len(set(names)), "duplicate preset names"
    return P


def main():
    P = bank()
    with open(os.path.join(spec.ROOT, "presets.json"), "w") as f:
        json.dump({"presets": P}, f, indent=1)
    print("presets: %d" % len(P))


if __name__ == "__main__":
    main()
