#!/usr/bin/env python3
"""Compose the built skin's pages the way MPC lays them out, from TUI.json and its pictures, for a check by eye.

    python3 tools/preview.py "<skin dir>/Plugin Skins" build/preview

Draws every component in order: images whose IndexedEnabling conditions hold, knobs at their value's filmstrip
frame, buttons on or off, and the live texts (MPC's font heights / 1.52 = px). The states shown: the defaults, a
patched state, picking, the CONNECTED page and the sequencer with saved steps.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec  # noqa: E402

ROOT = spec.ROOT
FONTS = os.path.join(ROOT, "art", "fonts")


def bounds(b):
    return [int(round(float(v))) for v in b.split()]


class Composer:
    def __init__(self, folder):
        self.dir = folder
        self.tui = json.load(open(os.path.join(folder, "TUI.json")))
        self.defs = {d["key"]: d["value"] for d in self.tui["pageData"]["componentDefinitions"]["localComponentDefinitions"]}
        self.params = json.load(open(os.path.join(ROOT, "params.json")))["params"]
        self.keys = [p["key"] for p in self.params]
        self.index = {k: i for i, k in enumerate(self.keys)}
        self.cache = {}

    def img(self, name):
        if name not in self.cache:
            self.cache[name] = Image.open(os.path.join(self.dir, name)).convert("RGBA")
        return self.cache[name]

    def default_state(self):
        st = {}
        for p in self.params:
            st[p["key"]] = p.get("default", 0)
        return st

    def norm(self, key, st):
        p = self.params[self.index[key]]
        v = st.get(key, p.get("default", 0))
        if "options" in p:
            return v / max(1, len(p["options"]) - 1)
        lo, hi = p.get("min", 0.0), p.get("max", 1.0)
        return 0.0 if hi == lo else (v - lo) / (hi - lo)

    def text_of(self, key, st, texts):
        if key in texts:
            return texts[key]
        p = self.params[self.index[key]]
        v = st.get(key, p.get("default", 0))
        if "options" in p:
            return p["options"][int(round(v))]
        if p.get("display") == "int":
            return "%d" % round(v)
        return "%g" % v

    def shown(self, handles, st):
        for h in handles:
            m = re.match(r"IndexedEnabling/(\d+)/(\d+)/Parameter (\d+)", h)
            if m:
                i = int(m.group(3))
                k = self.keys[i] if i < len(self.keys) else "__popup_open"   # a pick list: closed in previews
                if int(round(st.get(k, 0))) != int(m.group(1)):
                    return False
        return True

    def param(self, inst, handle="Data"):
        for m in inst["handle remapping"]["map"]:
            if m["key"] == handle and m["value"].startswith("Parameter "):
                i = int(m["value"].split()[1])
                return self.keys[i] if i < len(self.keys) else None
        return None

    def label(self, d, box, text, comp):
        ts = comp["componentData"]["data"]["textStyle"]
        px = max(8, ts["font"]["height"] / 1.52) if ts["font"]["height"] else 16
        style = ts["font"]["style"].replace(" ", "")
        try:
            f = ImageFont.truetype(os.path.join(FONTS, "TitilliumWeb-%s.ttf" % style), int(round(px)))
        except OSError:
            f = ImageFont.truetype(os.path.join(FONTS, "TitilliumWeb-SemiBold.ttf"), int(round(px)))
        col = "#" + ts["colour"][2:]
        if ts.get("case") == "Upper Case":
            text = text.upper()
        x, y, w, h = box
        j = ts["justification"]
        if j.startswith("left"):
            d.text((x, y + h / 2), text, font=f, fill=col, anchor="lm")
        else:
            d.text((x + w / 2, y + h / 2), text, font=f, fill=col, anchor="mm")

    def compose(self, page, st, texts):
        pg = self.defs["%s|%s" % (page, page)]
        out = Image.new("RGBA", (spec.W, spec.H), (0, 0, 0, 255))
        d = ImageDraw.Draw(out)
        for inst in pg["componentsData"]:
            b = inst["bounds"]
            if not self.shown(b.get("additionalInvalidatingHandles", []), st):
                continue
            x, y, w, h = bounds(b["bounds"])
            cd = inst["componentData"]
            if cd["type"] == "Image":
                out.alpha_composite(self.img(cd["data"]["image"]).resize((w, h)) if self.img(cd["data"]["image"]).size != (w, h)
                                    else self.img(cd["data"]["image"]), (x, y))
                continue
            df = self.defs.get(cd["type"])
            if not df:
                continue
            key = self.param(inst)
            for sub in df["componentsData"]:
                sx, sy, sw, sh = bounds(sub["bounds"]["bounds"])
                sd = sub["componentData"]
                t = sd["type"]
                if t == "Knob":
                    strip = self.img(sd["data"]["filmStrip"])
                    fr = strip.width
                    nfr = strip.height // fr
                    i = int(round(self.norm(key, st) * (nfr - 1)))
                    out.alpha_composite(strip.crop((0, i * fr, fr, (i + 1) * fr)), (x + sx, y + sy))
                elif t == "Button":
                    dd = sd["data"]
                    v = st.get(key, 0)
                    if dd["numButtonsInGroup"] > 1:
                        on = int(round(v)) == dd["buttonId"]
                    else:
                        on = v >= 0.5 and not self.params[self.index[key]].get("momentary")
                    out.alpha_composite(self.img(dd["onImage"] if on else dd["offImage"]), (x + sx, y + sy))
                elif t == "Label":
                    hk = sd["data"].get("handleName", "Data")
                    k2 = self.param(inst, hk) or key
                    self.label(d, (x + sx, y + sy, sw, sh), self.text_of(k2, st, texts), sub)
        return out.convert("RGB")


def scenes(c):
    base = c.default_state()
    texts = {"scr_main_1": "01  Disto", "scr_main_2": "FAM  S", "scr_main_3": "GAIN  +17.7 dB", "scr_main_4": "PRODUCER",
             "scr_seq_1": "SEQ 1   STEP 1/8", "scr_seq_2": "PRODUCER", "scr_seq_3": "LENGTH 8  START 1  INST",
             "scr_lfo_1": "LFO  SINE", "scr_lfo_2": "SYNC  FREE", "scr_lfo_3": "FREQ  1.58 Hz", "scr_lfo_4": "SLOW  OFF",
             "scr_tidal_1": "TIDAL  CYCLE", "scr_tidal_2": "RANGE  MED", "scr_tidal_3": "FREQ  2.00 Hz", "scr_tidal_4": "OUT  GATES",
             "patch_info": "LFO TRI > GAIN IN: PRESS CONNECT", "patch_from": "LFO SINE", "patch_to": "into  GAIN IN"}
    st = dict(base, diag_0=1, stp_1=2)
    yield "default", st, texts
    p = dict(st)
    outs = [o["key"] for o in spec.OUTS]
    ins = [j["key"] for j in spec.INS]

    def plug(o, j, s):
        n = outs.index(o)
        s["plg_%s_%d" % (j, n // spec.PLUG_GROUP)] = n % spec.PLUG_GROUP + 1
        jj = [x for x in spec.INS if x["key"] == j][0]
        s["plo_" + o] = 1 + spec.IN_PAGES.index(spec.in_page(jj))

    plug("lfo_sine", "cv_gain", p)
    plug("td_out1", "cv_mod", p)
    plug("mb_x3", "cv_bias", p)
    plug("lfo_tri", "lfo_cv_pw", p)
    plug("td_out2", "td_trig", p)
    plug("mb_t1", "mb_cv_jitter", p)
    p.update(diag_0=0, diag_2=5, type=24, fam=2, run_mode=3, stp_1=1, stp_2=1, stp_3=2, stp_5=1, lfo_slow=1, mb_x_dv=1)
    yield "patched", p, texts
    k = dict(p, pk=1, hd_0=2)
    yield "picking", k, dict(texts, scr_lfo_4="LFO TRI: TAP THE INPUT")


def render_all(folder, out):
    os.makedirs(out, exist_ok=True)
    c = Composer(folder)
    for name, st, texts in scenes(c):
        for page in spec.PAGES:
            if name == "connected" and page != "MAIN":
                continue
            c.compose(page, st, texts).save(os.path.join(out, "%s_%s.png" % (name, page)))
    print("preview ->", out)


if __name__ == "__main__":
    render_all(sys.argv[1], sys.argv[2])
