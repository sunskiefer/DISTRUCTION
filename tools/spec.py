"""DISTRUCTION: the one source of truth for every control, jack, page and position.

Everything else is generated from this file:
  tools/gen_params.py  -> params.json, src/param_ids.h, layout.conf, docs/INVENTORY.md
  tools/art.py         -> page backgrounds, tiles, plugs, overlays (the look approved from the renders, 2026-12-10)
  tools/post_skin.py   -> puts that art into the built skin

The sound and the modes follow the Ohmicide Eurorack manual (firmware 1.1.2, ohmicide-eurorack-manual.readthedocs.io):
Functions, Running Modes, References (the 37 distortions with their MOD / BIAS dots) and Technical Specifications.

MPC stores automation and saved values by parameter INDEX: once a version ships, the parameter list is append-only.

Coordinates are skin pixels: a plugin page is 1280 x 628 (layout.conf adds 86, the Force Shadow offset).
The user may move any control with the DISTRUCTION Panel Editor; its export, art/userlayout.json, overrides the
positions below by control id (tools/userlayout.py).
"""
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W, H = 1280, 628
MOD_X0, MOD_X1 = 60, 1220          # the module between the two rails
STRIP_Y = 394                      # top of the light-grey jack strip
PAGES = ["MAIN", "SEQ", "LFO", "TIDAL", "RANDOM"]

# ---------------------------------------------------------------------------------------------- the 37 distortions
# (screen name as the manual writes it, MOD active, BIAS active)  -- Distortion Quick Reference
TYPES = [
    ("Disto", 1, 1), ("SftClp", 1, 1), ("HardClp", 1, 1), ("StrgrC", 1, 1), ("Crest", 1, 1), ("Fezz", 1, 1),
    ("Fuss", 1, 1), ("Attrac", 1, 1), ("SmartE", 1, 1), ("Sstrgi", 1, 1), ("WavFld", 1, 1), ("NoizE", 0, 1),
    ("Antipol", 1, 1), ("Anti+", 1, 1), ("Cross", 1, 1), ("Cubic", 0, 1), ("Vshpe", 1, 1), ("Square", 0, 1),
    ("Lowfi", 1, 0), ("Lowrfi", 1, 1), ("BrwnNz", 1, 0), ("Filter", 1, 1), ("DwnSpl", 1, 1), ("Bitcrsh", 1, 1),
    ("Jelly", 1, 1), ("Fractl", 1, 1), ("Accum", 1, 0), ("TimeFr", 1, 1), ("Clicks", 1, 1), ("ChastB", 1, 1),
    ("SuspB", 0, 1), ("VariWS", 1, 1), ("Vinyl", 1, 0), ("Vynil", 0, 1), ("Bounce", 1, 1), ("Zippy", 1, 1),
    ("Valve", 1, 1),
]
# Vinyl: the quick reference marks no MOD dot, but its Distortion Reference entry says MOD emulates the stylus wearing
# out; the entry (the longer, specific text) is followed, so MOD is active on Vinyl.
TYPE_NAMES = ["%02d %s" % (i + 1, t[0]) for i, t in enumerate(TYPES)]
FAMS = ["S", "X", "O"]
RUN_MODES = ["PRODUCER", "SWITCH", "CV", "TRIGGER"]
KNOB_MODES = ["LATCH", "RELAT", "OVRD"]
RESET_MODES = ["INST", "NEXT"]
RATES = ["1/1", "1/2", "1/4", "1/8", "1/16", "1/32", "1/4T", "1/8T", "1/16T"]
RATE_BEATS = [4, 2, 1, 0.5, 0.25, 0.125, 2 / 3.0, 1 / 3.0, 1 / 6.0]
SYNCS = ["FREE", "8 BARS", "4 BARS", "2 BARS", "1 BAR", "1/2", "1/4", "1/8", "1/16", "1/32", "1/4T", "1/8T", "1/16T"]
SYNC_BEATS = [0, 32, 16, 8, 4, 2, 1, 0.5, 0.25, 0.125, 2 / 3.0, 1 / 3.0, 1 / 6.0]
LFO_WAVES = ["SINE", "TRI", "RAMP UP", "RAMP DN", "SQUARE", "STEPPED"]
TD_RANGES = ["LOW", "MED", "HIGH"]
TD_OUTPUTS = ["GATES", "AMP", "SLOPE", "FREQ"]
TD_RAMPS = ["AD", "CYCLE", "AR"]
MB_TMODES = ["COIN", "CLUSTR", "DRUMS"]
MB_TRANGES = ["x1/4", "x1", "x4"]
MB_YDIVS = ["1/64", "1/48", "1/32", "1/24", "1/16", "1/12", "1/8", "1/6", "1/4", "1/3", "1/2", "1/1"]
MB_XMODES = ["IDENT", "BUMP", "TILT"]
MB_XRANGES = ["+2 V", "+5 V", "+/-5 V"]
MB_SCALES = ["MAJOR", "MINOR", "PENTA", "PELOG", "BHAIRAV", "SHRI"]
OFF_ON = ["OFF", "ON"]

# ---------------------------------------------------------------------------------------------- page geometry
COLS = [MOD_X0 + 38 + (MOD_X1 - MOD_X0 - 76) * (i + 0.5) / 7 for i in range(7)]   # the jack grid, 7 columns
ROW_Y = (468, 579)               # jack centres of the two jack rows
JACK_R = 28
KNOB_LABEL_DY = 20               # a knob's name: its centre this far under the knob's edge
JACK_LABEL_DY = 52               # a jack's name sits this far above its centre
STEP_LABEL_DY = 14               # a value box's name: its centre this far under the box's top (the box starts at +40)
SIX = [156, 349, 542, 735, 928, 1121]                                           # six-across control columns
SCREWS = [(MOD_X0 + 18, 16), (MOD_X1 - 18, 16), (MOD_X0 + 18, H - 16), (MOD_X1 - 18, H - 16)]

# ---------------------------------------------------------------------------------------------- the controls
# Each: key, name (MPC's parameter name), label (printed on the panel), kind, page, geometry.
# kinds: knob (cx, cy, r), att (attenuverter knob), encoder, tiles (enum as big tiles: boxes), step (a value box
# with a tap to pick it for the data wheel / Q-Link and two invisible ends to step it), tile (a toggle as one big
# tile), button (a trigger tile).
CONTROLS = []


def _add(**c):
    CONTROLS.append(c)
    return c


def knob(key, name, label, page, cx, cy, r, lo, hi, de, unit="", disp="num"):
    return _add(key=key, name=name, label=label, kind="knob", page=page, cx=cx, cy=cy, r=r, min=lo, max=hi, default=de,
                unit=unit, disp=disp)


def att(key, name, label, page, cx, cy, r=26):
    return _add(key=key, name=name, label=label, kind="att", page=page, cx=cx, cy=cy, r=r, min=-1.0, max=1.0,
                default=0.5, unit="", disp="att")


def step(key, name, label, page, cx, top, w, options=None, lo=None, hi=None, de=0, h=42):
    c = _add(key=key, name=name, label=label, kind="step", page=page, cx=cx, top=top, w=w, h=h, default=de)
    if options:
        c["options"] = options
    else:
        c["min"], c["max"] = lo, hi
    return c


def tiles(key, name, label, page, options, boxes, de=0, label_xy=None, size=30):
    return _add(key=key, name=name, label=label, kind="tiles", page=page, options=options, boxes=boxes, default=de,
                label_xy=label_xy, size=size)


def tile(key, name, label, page, box, de=0, text_off="OFF", text_on="ON", label_xy=None, size=30):
    return _add(key=key, name=name, label=label, kind="tile", page=page, box=box, default=de, options=OFF_ON,
                text_off=text_off, text_on=text_on, label_xy=label_xy, size=size)


def button(key, name, label, page, box, text, label_xy=None, size=30):
    return _add(key=key, name=name, label=label, kind="button", page=page, box=box, text=text, label_xy=label_xy,
                size=size)


# Parameter 0: MPC toggles parameter 0 on insert and on every STOP and the wrapper holds its writes (mpc-vst-plugins
# NOTES 2026-10-10), so it is the GAIN knob, a plain continuous control.
# ---- MAIN
knob("gain", "Gain", "GAIN", "MAIN", SIX[0], 238, 48, 0.0, 1.0, 0.45, disp="db")
knob("mod", "Mod", "MOD", "MAIN", SIX[1], 238, 48, 0.0, 1.0, 0.5, disp="pct")
knob("bias", "Bias", "BIAS", "MAIN", SIX[2], 238, 48, -1.0, 1.0, 0.0, disp="bias")
knob("xover", "Crossover", "XOVER", "MAIN", SIX[3], 238, 48, 0.0, 1.0, 0.0, disp="xover")
knob("lpf_in", "LPF In", "LPF IN", "MAIN", SIX[4], 238, 48, 0.0, 1.0, 1.0, disp="lpf")
knob("lpf_out", "LPF Out", "LPF OUT", "MAIN", SIX[5], 238, 48, 0.0, 1.0, 1.0, disp="lpf")
att("att_gain", "Gain CV Amount", "GAIN ATT", "MAIN", SIX[0], 356)
att("att_mod", "Mod CV Amount", "MOD ATT", "MAIN", SIX[1], 356)
att("att_bias", "Bias CV Amount", "BIAS ATT", "MAIN", SIX[2], 356)
att("att_xover", "Crossover CV Amount", "XOVER ATT", "MAIN", SIX[3], 356)
_add(key="type", name="Type", label="TYPE", kind="encoder", page="MAIN", cx=760, cy=80, r=62, options=TYPE_NAMES,
     default=0)
tiles("fam", "Family", "FAM", "MAIN", FAMS, [(885, 58, 90, 90), (990, 58, 90, 90), (1095, 58, 90, 90)],
      label_xy=(1040, 30), size=44)
# ---- SEQ
tiles("run_mode", "Running Mode", "MODE", "SEQ", RUN_MODES,
      [(660, 48, 260, 44), (930, 48, 260, 44), (660, 100, 260, 44), (930, 100, 260, 44)], label_xy=(925, 26))
for _i in range(8):
    button("step_%d" % (_i + 1), "Step %d" % (_i + 1), "", "SEQ", (100 + _i * 137.5, 154, 127, 60), str(_i + 1), size=40)
step("seq_num", "Sequence", "#SEQ", "SEQ", SIX[0], 220, 176, lo=1, hi=16, de=1)
step("seq_len", "Sequence Length", "#STEPS", "SEQ", SIX[1], 220, 176, lo=1, hi=8, de=8)
step("seq_start", "Start Step", "START", "SEQ", SIX[2], 220, 176, lo=1, hi=8, de=1)
step("seq_reset", "Steps Reset", "RESET", "SEQ", SIX[3], 220, 176, options=RESET_MODES, de=0)
step("trig_rate", "Trigger Rate", "RATE", "SEQ", SIX[4], 220, 176, options=RATES, de=4)
button("save_step", "Save Step", "STEP", "SEQ", (1033, 260, 176, 42), "SAVE", label_xy=(1121, 220 + STEP_LABEL_DY))
for _k, _lbl, _x in (("gain", "GAIN", SIX[0]), ("mod", "MOD", SIX[1]), ("bias", "BIAS", SIX[2]),
                     ("xover", "XOVER", SIX[3]), ("lpf_in", "LPF IN", SIX[4]), ("lpf_out", "LPF OUT", SIX[5])):
    step("pot_" + _k, "%s Knob Mode" % _lbl.title(), _lbl, "SEQ", _x, 306, 176, options=KNOB_MODES, de=0)
# ---- LFO (an LFO of its own with the controls of PlateauXXL's LFO page)
step("lfo_wave", "LFO Wave", "WAVE", "LFO", 790, 14, 230, options=LFO_WAVES, de=0)
step("lfo_sync", "LFO Sync", "SYNC", "LFO", 1060, 14, 230, options=SYNCS, de=0)
tile("lfo_slow", "LFO Slow", "SLOW", "LFO", (675, 138, 230, 42), label_xy=(790, 118))
for _i, (_k, _n, _l, _de) in enumerate((("lfo_freq", "LFO Freq", "FREQ", 0.5), ("lfo_sample", "LFO S&H", "S&H", 0.0),
                                        ("lfo_pw", "LFO PW", "PW", 0.5), ("lfo_smooth", "LFO Smooth", "SMOOTH", 0.0),
                                        ("lfo_offset", "LFO Offset", "OFFSET", 0.5),
                                        ("lfo_scale", "LFO Scale", "SCALE", 1.0))):
    knob(_k, _n, _l, "LFO", SIX[_i], 268, 54, 0.0, 1.0, _de, disp={"lfo_freq": "lfohz"}.get(_k, "pct"))
# ---- TIDAL (Mutable Instruments Tides 2's controls)
step("td_range", "Tidal Range", "RANGE", "TIDAL", 790, 14, 230, options=TD_RANGES, de=1)
step("td_ramp", "Tidal Ramp", "RAMP", "TIDAL", 1060, 14, 230, options=TD_RAMPS, de=1)
step("td_output", "Tidal Output", "OUTPUT", "TIDAL", 790, 106, 230, options=TD_OUTPUTS, de=0)
step("td_sync", "Tidal Sync", "SYNC", "TIDAL", 1060, 106, 230, options=SYNCS, de=0)
for _i, (_k, _n, _l, _de) in enumerate((("td_freq", "Tidal Freq", "FREQ", 0.5), ("td_shape", "Tidal Shape", "SHAPE", 0.5),
                                        ("td_slope", "Tidal Slope", "SLOPE", 0.5),
                                        ("td_smooth", "Tidal Smooth", "SMOOTH", 0.5),
                                        ("td_shift", "Tidal Shift", "SHIFT", 0.5))):
    knob(_k, _n, _l, "TIDAL", [176, 393, 610, 827, 1044][_i], 268, 54, 0.0, 1.0, _de, disp="pct")
# ---- RANDOM (Mutable Instruments Marbles' controls)
for _i, (_k, _n, _l, _de) in enumerate((("mb_t_rate", "Random T Rate", "RATE", 0.5),
                                        ("mb_t_bias", "Random T Bias", "T BIAS", 0.5),
                                        ("mb_t_jitter", "Random Jitter", "JITTER", 0.0),
                                        ("mb_deja_vu", "Random Deja Vu", "DEJA VU", 0.5),
                                        ("mb_length", "Random Length", "LENGTH", 0.5),
                                        ("mb_x_spread", "Random Spread", "SPREAD", 0.5),
                                        ("mb_x_bias", "Random X Bias", "X BIAS", 0.5),
                                        ("mb_x_steps", "Random Steps", "STEPS", 0.5))):
    knob(_k, _n, _l, "RANDOM", [160, 320, 480, 640][_i % 4], 66 if _i < 4 else 230, 50, 0.0, 1.0, _de,
         disp="len" if _k == "mb_length" else "pct")
for _r, _pair in enumerate(((("mb_t_mode", "Random T Mode", "T MODE", MB_TMODES, 0),
                             ("mb_t_range", "Random T Range", "T RANGE", MB_TRANGES, 1)),
                            (("mb_y_div", "Random Y Divider", "Y DIV", MB_YDIVS, 4),
                             ("mb_x_mode", "Random X Mode", "X MODE", MB_XMODES, 0)),
                            (("mb_x_range", "Random X Range", "X RANGE", MB_XRANGES, 2),
                             ("mb_x_scale", "Random X Scale", "X SCALE", MB_SCALES, 0)))):
    for _c, (_k, _n, _l, _o, _de) in enumerate(_pair):
        step(_k, _n, _l, "RANDOM", [850, 1070][_c], 8 + _r * 90, 200, options=_o, de=_de)
step("mb_sync", "Random Sync", "SYNC", "RANDOM", 850, 278, 200, options=SYNCS, de=0)
tile("mb_t_dv", "Random T Deja Vu", "DEJA VU", "RANDOM", (978, 318, 90, 42), de=1, text_off="T", text_on="T",
     label_xy=(1070, 296))
tile("mb_x_dv", "Random X Deja Vu", "", "RANDOM", (1076, 318, 90, 42), de=0, text_off="X", text_on="X")

CTRL = {c["key"]: c for c in CONTROLS}
KNOB_KEYS = ["gain", "mod", "bias", "xover", "lpf_in", "lpf_out"]          # the knobs a step stores, with type and fam
ATT_KEYS = ["att_gain", "att_mod", "att_bias", "att_xover"]

# ---------------------------------------------------------------------------------------------- the jacks
# (key, label, kind, page, row, col)   kind: in (a CV input), out (a modulation output), audio_in / audio_out (fixed)
MAIN_JACKS = [
    ("cv_type", "TYPE", "in", 0, 0), ("cv_fam", "FAM", "in", 0, 1), ("cv_gain", "GAIN", "in", 0, 2),
    ("cv_mod", "MOD", "in", 0, 3), ("cv_bias", "BIAS", "in", 0, 4), ("cv_xover", "XOVER", "in", 0, 5),
    ("cv_lpf_in", "LPF IN", "in", 0, 6), ("cv_lpf_out", "LPF OUT", "in", 1, 0),
    ("in_l", "IN L", "audio_in", 1, 3), ("in_r", "IN R", "audio_in", 1, 4),
    ("out_l", "OUT L", "audio_out", 1, 5), ("out_r", "OUT R", "audio_out", 1, 6),
]
JACKS = []
for _p in ("MAIN",):            # the module's jacks are on MAIN only (0.2.2: no copy on SEQ)
    for j in MAIN_JACKS:
        JACKS.append(dict(key=j[0], label=j[1], kind=j[2], page=_p, row=j[3], col=j[4]))
for _p, _rows in (
        ("LFO", [[("lfo_cv_freq", "FREQ"), ("lfo_cv_sample", "S&H"), ("lfo_cv_pw", "PW"), ("lfo_cv_smooth", "SMOOTH"),
                  ("lfo_cv_offset", "OFFSET"), ("lfo_cv_scale", "SCALE"), ("lfo_reset", "RESET")],
                 [("lfo_sine", "SINE"), ("lfo_tri", "TRI"), ("lfo_up", "RMP UP"), ("lfo_down", "RMP DN"),
                  ("lfo_square", "SQUARE"), ("lfo_stepped", "STEPPED"), ("lfo_out", "OUT")]]),
        ("TIDAL", [[("td_cv_freq", "FREQ"), ("td_cv_shape", "SHAPE"), ("td_cv_slope", "SLOPE"),
                    ("td_cv_smooth", "SMOOTH"), ("td_cv_shift", "SHIFT"), ("td_voct", "V/OCT"), ("td_trig", "TRIG")],
                   [("td_clock", "CLOCK"), None, None, ("td_out1", "OUT 1"), ("td_out2", "OUT 2"), ("td_out3", "OUT 3"),
                    ("td_out4", "OUT 4")]]),
        ("RANDOM", [[("mb_cv_rate", "RATE"), ("mb_cv_bias", "T BIAS"), ("mb_cv_jitter", "JITTER"),
                     ("mb_cv_dejavu", "DEJA VU"), ("mb_cv_spread", "SPREAD"), ("mb_cv_xbias", "X BIAS"),
                     ("mb_cv_steps", "STEPS")],
                    [("mb_t1", "T1"), ("mb_t2", "T2"), ("mb_t3", "T3"), ("mb_y", "Y"), ("mb_x1", "X1"), ("mb_x2", "X2"),
                     ("mb_x3", "X3")]])):
    for _r, _row in enumerate(_rows):
        for _c, _j in enumerate(_row):
            if _j:
                _out = _p != "MAIN" and _r == 1 and not _j[0] == "td_clock"
                JACKS.append(dict(key=_j[0], label=_j[1], kind="out" if _out else "in", page=_p, row=_r, col=_c))
# the patchable jacks, each once (MAIN and SEQ share theirs)
OUTS, INS, _seen = [], [], set()
for j in JACKS:
    if j["key"] in _seen:
        continue
    _seen.add(j["key"])
    if j["kind"] == "out":
        OUTS.append(j)
    elif j["kind"] == "in":
        INS.append(j)
OUT_KEYS = [o["key"] for o in OUTS]
IN_KEYS = [i["key"] for i in INS]
OUT_NAMES = {"lfo": "LFO", "td": "TIDAL", "mb": "RANDOM"}


def jack_xy(j):
    return COLS[j["col"]], ROW_Y[j["row"]]


def jack_long(j):
    """the jack's name on the CONNECTED page and in MPC's parameter names: the page it is on, then its label"""
    if j["page"] in ("MAIN", "SEQ"):
        return ("%s IN" % j["label"]) if j["kind"] == "in" else j["label"]
    return "%s %s" % (j["page"], j["label"])


# The patch steps (PS3100XXL 0.1.5's method, the one that works on the Force; the user's rule for every patch bay):
# tap a socket, then the other end, on this page or any other; the sockets that cannot take it dim; the CONNECTED
# page shows the cable with DONE / UNPLUG / CANCEL; the plugged sockets then show their plug and cable.
PK_STEPS = ["Choose", "Pick input", "Pick output", "Ready"]   # Ready: both ends picked, CONNECT shows
# Each output has a colour; a patched input shows a plug in its source's colour (the same plug on the output), so a cable
# that runs to another page is still told apart. The plug pictures switch on parameters of at most 10 positions
# (PS3100XXL 0.1.4: nothing above 11 positions has been seen working on a Force).
PLUG_GROUP = 9
CABLE_COLOURS = [(216, 90, 48), (29, 158, 117), (239, 159, 39), (55, 138, 221), (212, 83, 126), (127, 119, 221),
                 (99, 153, 34), (226, 75, 74)] * 3          # KutilXXL's 8 cable colours, in turn over the 18 outputs
assert len(CABLE_COLOURS) >= len(OUTS)

# The pages a cable can go to (MAIN's inputs show on MAIN and SEQ: they count as MAIN)
IN_PAGES = ["MAIN", "LFO", "TIDAL", "RANDOM"]


def in_page(j):
    return "MAIN" if j["page"] in ("MAIN", "SEQ") else j["page"]


# The screens: (x0, y0, x1, y1, lines). MAIN and SEQ: a tap on the screen is the module's encoder press.
SCREENS = {"MAIN": (100, 14, 600, 178, 4), "SEQ": (100, 12, 620, 146, 3), "LFO": (100, 14, 600, 178, 4),
           "TIDAL": (100, 14, 600, 178, 4)}
ENC_PRESS = (500, 132)          # the tap zone over the MAIN and SEQ screens (one size: one trigger picture)

# The patch pages: the CANCEL tile while the other end is awaited, and the CONNECTED page's tiles (one size for all)
PATCH_BTN = (260, 70)
PICK_CANCEL = (1040, 330)      # CLEAR
PICK_CONNECT = (760, 330)      # CONNECT, while both ends are picked
CONN_BTNS = {"pk_done": (300, 500), "pk_unplug": (640, 500), "pk_cancel": (980, 500)}
CONN_FROM_Y, CONN_TO_Y = 196, 346
PICK_INFO_Y = 220

# The TYPE diagram pictures: 37 types over params of at most 10 positions
DIAG_GROUP = 10
DIAG_BOX = (404, 26, 184, 140)          # x, y, w, h inside the MAIN screen

# ---------------------------------------------------------------------------------------------- Q-Links per page
QLINKS = {
    "MAIN": ["gain", "mod", "bias", "xover", "lpf_in", "lpf_out", "type", "fam",
             "att_gain", "att_mod", "att_bias", "att_xover"],
    "SEQ": ["seq_num", "seq_len", "seq_start", "seq_reset", "run_mode", "trig_rate", "pot_gain", "pot_mod", "pot_bias", "pot_xover", "pot_lpf_in", "pot_lpf_out"],
    "LFO": ["lfo_freq", "lfo_sample", "lfo_pw", "lfo_smooth", "lfo_offset", "lfo_scale", "lfo_wave", "lfo_sync"],
    "TIDAL": ["td_freq", "td_shape", "td_slope", "td_smooth", "td_shift", "td_range", "td_ramp", "td_output"],
    "RANDOM": ["mb_t_rate", "mb_t_bias", "mb_t_jitter", "mb_deja_vu", "mb_length", "mb_x_spread", "mb_x_bias",
               "mb_x_steps", "mb_t_mode", "mb_t_range", "mb_y_div", "mb_x_mode", "mb_x_range", "mb_x_scale", "mb_sync"],
}

# ---------------------------------------------------------------------------------------------- the user's layout
# art/userlayout.json (the DISTRUCTION Panel Editor's export) moves controls and labels by id; absent = the defaults.
UL_PATH = os.path.join(ROOT, "art", "userlayout.json")
USER = json.load(open(UL_PATH)) if os.path.exists(UL_PATH) else None


def apply_user_layout():
    if not USER:
        return
    moved = {(m["page"], m["key"]): m for m in USER.get("items", [])}
    for c in CONTROLS:
        m = moved.get((c["page"], c["key"]))
        if not m:
            continue
        if c["kind"] in ("knob", "att", "encoder"):
            c["cx"], c["cy"] = m["cx"], m["cy"]
            c["r"] = m.get("r", c["r"])
        elif c["kind"] == "step":
            c["cx"], c["top"], c["w"] = m["cx"], m["top"], m.get("w", c["w"])
        elif c["kind"] in ("tile", "button"):
            c["box"] = tuple(m["box"])
        elif c["kind"] == "tiles":
            c["boxes"] = [tuple(b) for b in m["boxes"]]
        if "label_xy" in m:
            c["label_xy"] = tuple(m["label_xy"])


apply_user_layout()


# ---------------------------------------------------------------------------------------------- patching (0.2.2)
# HOMICIDE's method: an input's src_<in> says which output feeds it; xo_<out>_<page> is on while one of that output's
# cables goes to that page; sel is the jack picked by the first tap. Page order for which edge a cable leaves by:
PAGE_ORDER = {"MAIN": 0, "SEQ": 1, "LFO": 2, "TIDAL": 3, "RANDOM": 4}
XO = [(o, pg) for o in OUTS for pg in IN_PAGES if pg != o["page"]]
SEL_JACKS = OUTS + INS                     # sel option k (1..) = SEL_JACKS[k - 1]; the engine's jack number order
