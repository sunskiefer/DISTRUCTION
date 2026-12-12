#!/usr/bin/env python3
"""Writes everything that follows from tools/spec.py:

    python3 tools/gen_params.py

  params.json        the VST parameter list for mpc-vst-plugins' gen_vst.py (index = order, append-only once shipped)
  src/param_ids.h    P_<KEY> indices, option texts and the jack tables for the engine
  layout.conf        the skin layout: one tab per page; MPC's own page swap moves between them
  docs/INVENTORY.md  every control and jack
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec  # noqa: E402

Y0 = 86   # Force Shadow y of the plugin page's top
MPC_H = 1.52   # MPC font height per baked px (mpc-vst-plugins SKILL: live text is ~1.52 x CSS px)


def trig(key, name, **kw):
    d = {"key": key, "name": name, "min": 0.0, "max": 1.0, "default": 0.0, "momentary": True, "type": "trigger"}
    d.update(kw)
    return d


def opts(key, name, options, default=0, **kw):
    d = {"key": key, "name": name, "options": list(options), "default": default}
    d.update(kw)
    return d


def text(key, name, **kw):
    d = {"key": key, "name": name, "min": 0.0, "max": 0.0, "default": 0.0, "display": "string"}
    d.update(kw)
    return d


def param_of(c):
    k = c["kind"]
    if k in ("knob", "att"):
        return {"key": c["key"], "name": c["name"], "min": float(c["min"]), "max": float(c["max"]),
                "default": float(c["default"]), "dynamic_display": True}
    if k == "encoder":
        return opts(c["key"], c["name"], c["options"], c["default"], refresh_display=True)
    if k in ("tiles", "tile"):
        return opts(c["key"], c["name"], c["options"], c["default"], refresh_display=True)
    if k == "step":
        if "options" in c:
            return opts(c["key"], c["name"], c["options"], c["default"], refresh_display=True)
        return {"key": c["key"], "name": c["name"], "min": float(c["min"]), "max": float(c["max"]),
                "default": float(c["default"]), "display": "int", "refresh_display": True}
    if k == "button":
        return trig(c["key"], c["name"], refresh_display=True)
    raise ValueError(c)


def groups(n, g):
    return [(i, min(g, n - i)) for i in range(0, n, g)]


def build_params():
    P = [param_of(c) for c in spec.CONTROLS]
    for c in spec.CONTROLS:                     # the value boxes' two ends
        if c["kind"] == "step":
            P.append(trig(c["key"] + "_prev", c["name"] + " -", step_of=c["key"], step_delta=-1))
            P.append(trig(c["key"] + "_next", c["name"] + " +", step_of=c["key"], step_delta=1))
    P.append(trig("enc_press", "Encoder Press", refresh_display=True))
    # jacks: one tap trigger per patchable socket (MAIN and SEQ share theirs)
    P += [trig("tap_" + j["key"], "Jack " + spec.jack_long(j), refresh_display=True) for j in spec.OUTS + spec.INS]
    P.append(opts("pk", "Patch Step", spec.PK_STEPS, 0, poll=True))
    P.append(opts("pk_t", "Patch Panel", ["Hidden", "Shown"], 1, poll=True))       # 0 on the CONNECTED page
    P.append(opts("pk_c", "Patch Cancel", ["Hidden", "Shown"], 0, poll=True))      # 1 while a cable is being made
    P.append(opts("pk_j", "Patch Jacks", ["Hidden", "Shown"], 1, poll=True))       # the jack taps: all but CONNECTED
    P.append(opts("pk_p", "Patch Picking", ["Hidden", "Shown"], 0, poll=True))     # 1 while the other end is awaited
    P += [trig("pk_cancel", "Cancel Cable", refresh_display=True), trig("pk_done", "Done", refresh_display=True),
          trig("pk_unplug", "Unplug", refresh_display=True)]
    P.append(text("patch_info", "Patch Info"))
    P.append(text("patch_from", "Patch From"))
    P.append(text("patch_to", "Patch To"))
    # the cables as parameters (settable, so a preset carries its cables); not drawn, so any number of options
    P += [opts("pt_" + o["key"], "Cable " + spec.jack_long(o), ["-"] + [spec.jack_long(i) for i in spec.INS], 0,
               poll=False) for o in spec.OUTS]
    # pictures: plugs (inputs: two groups of sources), outputs' plugs, held rings, diagrams, step states
    for gi, (g0, gn) in enumerate(groups(len(spec.TYPES), spec.DIAG_GROUP)):
        P.append(opts("diag_%d" % gi, "Diagram %d" % gi, ["-"] + [str(g0 + k + 1) for k in range(gn)], 0, poll=True))
    for s in range(8):
        P.append(opts("stp_%d" % (s + 1), "Step %d State" % (s + 1), ["EMPTY", "SAVED", "ACTIVE"], 0, poll=True))
    # screen lines
    for pg, n in (("MAIN", 4), ("SEQ", 3), ("LFO", 4), ("TIDAL", 4)):
        for k in range(n):
            P.append(text("scr_%s_%d" % (pg.lower(), k + 1), "%s Screen %d" % (pg.title(), k + 1)))
    keys = [p["key"] for p in P]
    assert len(keys) == len(set(keys)), "duplicate keys"
    # patching as HOMICIDE (0.2.2): which output feeds each input (its cable pictures switch on it), the stubs on an
    # output's page for every page its cable goes to, and the jack picked by the first tap (its ring)
    P += [opts("src_" + i["key"], "Cable " + spec.jack_long(i), ["-"] + [spec.jack_long(o) for o in spec.OUTS], 0)
          for i in spec.INS]
    P += [opts("xo_%s_%s" % (o["key"], pg.lower()), "Out %s To %s" % (spec.jack_long(o), pg), ["Off", "On"], 0)
          for o, pg in spec.XO]
    P.append(opts("sel", "Selected Jack", ["-"] + [spec.jack_long(j) for j in spec.SEL_JACKS], 0))
    return P


# ------------------------------------------------------------------------------------------------ layout.conf
def L(n):
    return int(round(n))


def layout(P):
    out = ["# DISTRUCTION page layout. GENERATED by tools/gen_params.py from tools/spec.py -- edit spec.py (or move",
           "# controls with the DISTRUCTION Panel Editor), not this. Each [tab] is one MPC page; MPC's own page swap",
           "# moves between them. Names and labels are baked into the page art (tools/art.py); here are the live parts.",
           "theme_bg=1c1c1c", "theme_panel=1c1c1c", "theme_ink=eeeeee", "theme_ink_dim=bbbbbb", "theme_accent=f53739",
           "theme_accent_hi=ffffff", "theme_lcd=0a0a0a", "theme_box=0c0c0c", "theme_seg_active=f53739",
           "theme_seg_inactive=2c2c2c", "theme_seg_active_tx=ffffff", "theme_btn_text=eeeeee",
           "theme_knob_face=141414", "theme_knob_ring=3a3a3a", "theme_knob_dot=eeeeee",
           "qlinks_track = " + ",".join(spec.QLINKS["MAIN"]), ""]
    W_ = ""                                   # controls always there (as HOMICIDE)
    for page in spec.PAGES:
        out.append("[tab %s]" % page)
        for c in spec.CONTROLS:
            if c["page"] != page:
                continue
            k = c["kind"]
            if k in ("knob", "att"):
                out.append('knob cx=%d cy=%d r=%d label="" key=%s ns=0 vs=0%s' % (L(c["cx"]), L(c["cy"] + Y0), c["r"], c["key"], W_))
            elif k == "encoder":
                out.append('knob cx=%d cy=%d r=58 label="" key=%s ns=0 vs=0%s' % (L(c["cx"]), L(c["cy"] + Y0), c["key"], W_))   # the turning part
            elif k == "tiles":
                b0 = c["boxes"][0]
                rows = 2 if len(set(b[1] for b in c["boxes"])) > 1 else 1
                per = len(c["boxes"]) // rows
                out.append('enum_h cx=%d cy=%d label="" key=%s sw=%d sh=%d rows=%d%s' % (
                    L(b0[0] + b0[2] * per / 2.0), L(b0[1] + b0[3] / 2.0 + Y0), c["key"], b0[2], b0[3], rows, W_))
            elif k == "tile":
                x, y, w, h = c["box"]
                out.append('toggle cx=%d cy=%d label="" key=%s ns=0 bw=%d%s' % (L(x + w / 2.0), L(y + h / 2.0 + Y0), c["key"], w, W_))
            elif k == "button":
                x, y, w, h = c["box"]
                out.append('button cx=%d cy=%d w=%d h=%d label="" key=%s%s' % (L(x + w / 2.0), L(y + h / 2.0 + Y0), w, h, c["key"], W_))
            elif k == "step":
                out.append('stepper cx=%d cy=%d w=%d h=%d label="" key=%s tsize=%d tcolor=ececec tweight=bold talign=center%s' % (
                    L(c["cx"]), L(c["top"] + 40 + c["h"] / 2.0 + Y0), c["w"], c["h"], c["key"], L(28 * MPC_H), W_))
        # screens: live lines, then the encoder press over the screen (the module's encoder click)
        scr = spec.SCREENS.get(page)
        if scr:
            x0, y0, x1, y1, n = scr
            tw = (spec.DIAG_BOX[0] - 8 - x0 - 20) if page == "MAIN" else (x1 - x0 - 40)
            for i in range(n):
                cy = y0 + 28 + i * 38
                size, col, wt = (34, "f5f5f5", "bold") if i == 0 else (30, "f2a3a4" if i == 1 else "a0a0a0", "semibold")
                out.append('readout cx=%d cy=%d w=%d h=%d key=scr_%s_%d tsize=%d tcolor=%s tweight=%s talign=left tpad=0%s' % (
                    L(x0 + 22 + tw / 2.0), L(cy + Y0), tw, 40, page.lower(), i + 1, L(size * MPC_H), col, wt, W_))
            if page in ("MAIN", "SEQ"):
                ew, eh = spec.ENC_PRESS
                out.append('button cx=%d cy=%d w=%d h=%d label="" key=enc_press%s' % (
                    L((x0 + x1) / 2.0), L((y0 + y1) / 2.0 + Y0), ew, eh, W_))
        # jacks: a tap zone over each patchable socket and its label
        for j in spec.JACKS:
            if j["page"] != page or j["kind"] not in ("in", "out"):
                continue
            x, y = spec.jack_xy(j)
            dy = -8 if page == "PATCH" else -16
            out.append('button cx=%d cy=%d w=130 h=96 label="" key=tap_%s' % (L(x), L(y + dy + Y0), j["key"]))
        # patching works from any page: the "tap the other end" bar with CANCEL, and the CONNECTED page
        bw, bh = spec.PATCH_BTN
        q = spec.QLINKS[page]
        out.append('qlinks "%s" = %s' % (page, ",".join(q[:16])))
        out.append("")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------ param_ids.h
def flit(v):
    t = "%.9g" % float(v)
    if "." not in t and "e" not in t and "n" not in t:
        t += ".0"
    return t + "f"


def cstr(s):
    return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"')


def header(P):
    idx = {p["key"]: i for i, p in enumerate(P)}
    h = ["// GENERATED by tools/gen_params.py from tools/spec.py -- do not edit.", "#pragma once", ""]
    for i, p in enumerate(P):
        h.append("#define P_%s %d" % (p["key"].upper().replace("+", "P"), i))
    h.append("#define P_COUNT %d" % len(P))
    h.append("#define N_CONTROLS %d" % len(spec.CONTROLS))
    h.append("")
    h.append("static const char *const P_KEY[P_COUNT] = {%s};" % ", ".join(cstr(p["key"]) for p in P))
    h.append("static const char *const P_NAME[P_COUNT] = {%s};" % ", ".join(cstr(p["name"]) for p in P))
    h.append("static const char *const P_LABEL[N_CONTROLS] = {%s};" % ", ".join(
        cstr(c["label"] or c["name"].upper()) for c in spec.CONTROLS))
    mins = [p.get("min", 0.0) for p in P]
    maxs = [p.get("max", float(len(p.get("options", [0])) - 1)) if "options" not in p else float(len(p["options"]) - 1) for p in P]
    defs = [float(p.get("default", 0)) for p in P]
    h.append("static const float P_MIN[P_COUNT] = {%s};" % ", ".join(flit(v) for v in mins))
    h.append("static const float P_MAX[P_COUNT] = {%s};" % ", ".join(flit(v) for v in maxs))
    h.append("static const float P_DEF[P_COUNT] = {%s};" % ", ".join(flit(v) for v in defs))
    h.append("static const int P_NOPTS[P_COUNT] = {%s};" % ", ".join(str(len(p.get("options", []))) for p in P))
    h.append("static const unsigned char P_TRIG[P_COUNT] = {%s};" % ", ".join("1" if p.get("momentary") else "0" for p in P))
    h.append("static const unsigned char P_INT[P_COUNT] = {%s};" % ", ".join("1" if p.get("display") == "int" else "0" for p in P))
    opt_lists = []
    for p in P:
        if "options" in p and p["key"] in spec.CTRL:
            opt_lists.append("static const char *const OPT_%s[] = {%s};" % (p["key"].upper(), ", ".join(cstr(o) for o in p["options"])))
    h += opt_lists
    h.append("static const char *const *const P_OPT[N_CONTROLS] = {%s};" % ", ".join(
        ("OPT_%s" % c["key"].upper()) if "options" in P[idx[c["key"]]] else "0" for c in spec.CONTROLS))
    disp = {"num": 0, "db": 1, "pct": 2, "bias": 3, "xover": 4, "lpf": 5, "att": 6, "lfohz": 7, "len": 8}
    h.append("static const unsigned char P_DISP[N_CONTROLS] = {%s};" % ", ".join(
        str(disp.get(c.get("disp", "num"), 0)) if c["kind"] in ("knob", "att") else "0" for c in spec.CONTROLS))
    h.append("")
    # types
    h.append("#define N_TYPES %d" % len(spec.TYPES))
    h.append("static const char *const TYPE_NAME[N_TYPES] = {%s};" % ", ".join(cstr(t[0]) for t in spec.TYPES))
    h.append("static const unsigned char TYPE_MOD[N_TYPES] = {%s};" % ", ".join(str(t[1]) for t in spec.TYPES))
    h.append("static const unsigned char TYPE_BIAS[N_TYPES] = {%s};" % ", ".join(str(t[2]) for t in spec.TYPES))
    h.append("static const float RATE_BEATS[%d] = {%s};" % (len(spec.RATE_BEATS), ", ".join(flit(b) for b in spec.RATE_BEATS)))
    h.append("static const float SYNC_BEATS[%d] = {%s};" % (len(spec.SYNC_BEATS), ", ".join(flit(b) for b in spec.SYNC_BEATS)))
    h.append("")
    # jacks
    h.append("#define N_OUTS %d" % len(spec.OUTS))
    h.append("#define N_INS %d" % len(spec.INS))
    for n, o in enumerate(spec.OUTS):
        h.append("#define O_%s %d" % (o["key"].upper(), n))
    for n, i in enumerate(spec.INS):
        h.append("#define I_%s %d" % (i["key"].upper(), n))
    h.append("static const char *const OUT_KEY[N_OUTS] = {%s};" % ", ".join(cstr(o["key"]) for o in spec.OUTS))
    h.append("static const char *const IN_KEY[N_INS] = {%s};" % ", ".join(cstr(i["key"]) for i in spec.INS))
    h.append("static const char *const OUT_LONG[N_OUTS] = {%s};" % ", ".join(cstr(spec.jack_long(o)) for o in spec.OUTS))
    h.append("static const char *const IN_LONG[N_INS] = {%s};" % ", ".join(cstr(spec.jack_long(i)) for i in spec.INS))
    h.append("#define P_TAP_FIRST P_TAP_%s" % spec.OUTS[0]["key"].upper())
    h.append("#define P_PT_FIRST P_PT_%s" % spec.OUTS[0]["key"].upper())
    h.append("#define P_SRC_FIRST P_SRC_%s" % spec.INS[0]["key"].upper())
    o0, pg0 = spec.XO[0]
    h.append("#define P_XO_FIRST P_XO_%s_%s" % (o0["key"].upper(), pg0.upper()))
    h.append("#define N_XO %d" % len(spec.XO))
    h.append("static const unsigned char XO_OUT[N_XO] = {%s};" % ", ".join(str(spec.OUTS.index(o)) for o, _ in spec.XO))
    h.append("static const unsigned char XO_PAGE[N_XO] = {%s};   // IN_PAGE value" % ", ".join(
        str(1 + spec.IN_PAGES.index(pg)) for _, pg in spec.XO))
    h.append("#define PLUG_GROUP %d" % spec.PLUG_GROUP)
    h.append("#define N_PLUG_GROUPS %d" % len(groups(len(spec.OUTS), spec.PLUG_GROUP)))
    h.append("static const unsigned char IN_PAGE[N_INS] = {%s};   // option of plo_ for a cable into this input" % ", ".join(
        str(1 + spec.IN_PAGES.index(spec.in_page(j))) for j in spec.INS))
    h.append("static const unsigned char OUT_PAGE_IS[N_OUTS] = {%s};" % ", ".join(
        str(1 + spec.IN_PAGES.index(o["page"])) for o in spec.OUTS))
    h.append("#define DIAG_GROUP %d" % spec.DIAG_GROUP)
    h.append("#define N_DIAG %d" % len(groups(len(spec.TYPES), spec.DIAG_GROUP)))
    h.append("#define N_KNOBMODE 6")
    return "\n".join(h) + "\n"


def inventory(P):
    lines = ["# DISTRUCTION inventory", "", "GENERATED by tools/gen_params.py from tools/spec.py.", ""]
    for page in spec.PAGES:
        lines.append("## %s" % page)
        lines.append("")
        lines.append("| Control | Parameter | Kind | Range / options |")
        lines.append("|---|---|---|---|")
        for c in spec.CONTROLS:
            if c["page"] != page:
                continue
            rng = ", ".join(c["options"]) if "options" in c else "%g .. %g" % (c.get("min", 0), c.get("max", 1)) \
                if c["kind"] != "button" else "trigger"
            if c["key"] == "type":
                rng = "37 types: " + ", ".join(t[0] for t in spec.TYPES)
            lines.append("| %s | %s | %s | %s |" % (c["label"] or c["name"], c["key"], c["kind"], rng))
        jk = [j for j in spec.JACKS if j["page"] == page]
        if jk:
            lines.append("")
            lines.append("Jacks: " + ", ".join("%s (%s)" % (j["label"], j["kind"].replace("_", " ")) for j in jk))
        lines.append("")
    lines.append("%d parameters in all (controls, value-box ends, jack taps, patch state, pictures, screen lines)." % len(P))
    return "\n".join(lines) + "\n"


def main():
    P = build_params()
    json.dump({"params": P}, open(os.path.join(ROOT, "params.json"), "w"), indent=1)
    open(os.path.join(ROOT, "src", "param_ids.h"), "w").write(header(P))
    open(os.path.join(ROOT, "layout.conf"), "w").write(layout(P))
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "INVENTORY.md"), "w").write(inventory(P))
    print("gen_params: %d params, %d controls, %d outputs, %d inputs" % (len(P), len(spec.CONTROLS), len(spec.OUTS), len(spec.INS)))


if __name__ == "__main__":
    main()
