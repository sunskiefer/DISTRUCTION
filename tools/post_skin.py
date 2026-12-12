#!/usr/bin/env python3
"""Turn the generated skin into the DISTRUCTION panel.

    python3 tools/post_skin.py "<skin dir>/Plugin Skins" [--preview build/preview]

mpc-vst-plugins' gen_vst.py builds a working skin from layout.conf (one tab per page, MPC's own page swap between
them). This script then, in the built skin:
  - paints each page's background from tools/art.py (the approved KICK look) and drops the generated mode panels;
  - redraws the knob filmstrips with PlateauXXL's Rogan knobs (white caps, transparent edges, turning in place) and
    the TYPE encoder's turning part; knobs keep only the knob (names are in the page art, values on the screens and
    on MPC's Q-Link displays);
  - draws the tiles (FAM, MODE, SLOW, DEJA VU) as big readable tiles in their places, the value boxes' red arrows,
    the step tiles, SAVE, the patch tiles, and leaves the jack taps and the screen tap clear;
  - adds the pictures, each shown only while its parameter says so (IndexedEnabling, the mechanism of the
    framework's popups and mode panels; at most 10 positions per parameter, as PS3100XXL found on the Force):
    the TYPE diagrams (from the DSP, build/diagrams.json), the step states, the plugs in their cable's colour (a
    cable between two jacks of the same page is drawn whole), the rings of a jack waiting for its other end, the dimmed
    sockets that do not fit, the "tap the other end" bar and the CONNECTED page.
Everything injected goes right after the background, so every control stays on top and keeps its touches.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art  # noqa: E402
import spec  # noqa: E402

ROOT = spec.ROOT
W, H = spec.W, spec.H
MPC_H = 1.52


def bstr(x, y, w, h):
    return "%d %d %d %d" % (int(round(x)), int(round(y)), int(round(w)), int(round(h)))


def bounds(b):
    return [int(round(float(v))) for v in b.split()]


def image_instance(name, img, x, y, w, h, handles):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": "Image",
                              "data": {"version": 2, "imageType": "Regular", "colour": "0", "image": img}},
            "handle remapping": {"version": 1, "map": []},
            "bounds": {"version": 2, "acceptsHWFocus": "No", "showWhenDataModelInvalid": "Show", "whenVisible": "Always",
                       "boundsType": "Absolute", "bounds": bstr(x, y, w, h),
                       "additionalInvalidatingHandles": handles}}


def ie(opt, n, idx):
    return "IndexedEnabling/%d/%d/Parameter %d" % (opt, n, idx)


class Skin:
    def __init__(self, folder):
        self.dir = folder
        self.path = os.path.join(folder, "TUI.json")
        self.tui = json.load(open(self.path))
        self.defs_list = self.tui["pageData"]["componentDefinitions"]["localComponentDefinitions"]
        self.defs = {d["key"]: d["value"] for d in self.defs_list}
        self.params = json.load(open(os.path.join(ROOT, "params.json")))["params"]
        self.keys = [p["key"] for p in self.params]
        self.index = {k: i for i, k in enumerate(self.keys)}
        self.tabs = [t["componentName"] for t in self.tui["pageData"]["tabs"]]

    def page(self, name):
        return self.defs["%s|%s" % (name, name)]

    def param_of(self, inst):
        for m in inst["handle remapping"]["map"]:
            if m["key"] == "Data" and m["value"].startswith("Parameter "):
                return self.keys[int(m["value"].split()[1])]
        return None

    def add_def(self, key, value):
        if key not in self.defs:
            self.defs_list.append({"key": key, "value": value})
            self.defs[key] = value

    def save(self):
        with open(self.path, "w") as f:
            json.dump(self.tui, f, separators=(",", ":"))

    def png(self, name, im):
        im.save(os.path.join(self.dir, name), optimize=True)


def groups(n, g):
    return [(i, min(g, n - i)) for i in range(0, n, g)]


# ------------------------------------------------------------------------------------------------ the parts
def write_knobs(skin):
    done = []
    for name in sorted(os.listdir(skin.dir)):
        m = re.match(r"sh_knob_r(\d+)\.png$", name)
        if not m:
            continue
        r = int(m.group(1))
        old = Image.open(os.path.join(skin.dir, name))
        im = art.encoder_strip(r) if r == 58 else art.knob_strip(r)
        if im.size != old.size:
            raise SystemExit("post_skin: %s is %s, the generated one %s" % (name, im.size, old.size))
        skin.png(name, im)
        done.append(r)
    # knobs: the knob alone, its touch box the knob's square (the names are in the page art)
    for key, d in skin.defs.items():
        if not key.startswith("shKnob"):
            continue
        kn = [c for c in d["componentsData"] if c["componentData"]["type"] == "Knob"][0]
        x, y, s, _ = bounds(kn["bounds"]["bounds"])
        kn["bounds"]["bounds"] = bstr(0, 0, s, s)
        d["componentsData"] = [c for c in d["componentsData"] if c["componentData"]["type"] in ("Focus", "Knob")]
        for c in d["componentsData"]:
            if c["componentData"]["type"] == "Focus":
                c["bounds"]["bounds"] = bstr(0, 0, s, s)
        d["_s"] = s
    for name in spec.PAGES:
        for inst in skin.page(name)["componentsData"]:
            t = inst["componentData"]["type"]
            if t.startswith("shKnob"):
                s = skin.defs[t]["_s"]
                c = spec.CTRL[skin.param_of(inst)]
                inst["bounds"]["bounds"] = bstr(c["cx"] - s / 2.0, c["cy"] - s / 2.0, s, s)
    for d in skin.defs.values():
        d.pop("_s", None)
    return done


def write_tiles(skin):
    for c in spec.CONTROLS:
        if c["kind"] == "tiles":
            f = art.font("Bold", c.get("size", 30))
            for i, (opt, b) in enumerate(zip(c["options"], c["boxes"])):
                w, h = int(b[2]), int(b[3])
                skin.png("sh_seg_%s_%d_off.png" % (c["key"], i), art.tile(opt, w, h, "off", f))
                skin.png("sh_seg_%s_%d_on.png" % (c["key"], i), art.tile(opt, w, h, "on", f))
            for name in spec.PAGES:
                for inst in skin.page(name)["componentsData"]:
                    m = re.match(r"shSeg_%s_(\d+)$" % re.escape(c["key"]), inst["componentData"]["type"])
                    if m:
                        x, y, w, h = c["boxes"][int(m.group(1))]
                        inst["bounds"]["bounds"] = bstr(x, y, w, h)
        elif c["kind"] == "tile":
            # a toggle as one big tile (never the small round switch): its own definition, the tile's size
            x, y, w, h = [int(round(v)) for v in c["box"]]
            f = art.font("Bold", c.get("size", 30))
            on, off = "ds_tile_%s_on.png" % c["key"], "ds_tile_%s_off.png" % c["key"]
            skin.png(on, art.tile(c["text_on"], w, h, "on", f))
            skin.png(off, art.tile(c["text_off"], w, h, "off", f))
            key = "dsTile_%s" % c["key"]
            focus = {"version": 2, "componentData": {"version": 1, "name": "Focus", "type": "Focus",
                                                     "data": {"version": 1, "backgroundColour": "00000000",
                                                              "outlineColour": "00000000", "backgroundInset": 2.0,
                                                              "outlineThickness": 0.0}},
                     "handle remapping": {"version": 1, "map": []},
                     "bounds": {"version": 2, "acceptsHWFocus": "No", "showWhenDataModelInvalid": "Show",
                                "whenVisible": "WhenFocussed", "boundsType": "Absolute", "bounds": bstr(0, 0, w, h),
                                "additionalInvalidatingHandles": []}}
            button = {"version": 2, "componentData": {"version": 1, "name": "Button", "type": "Button",
                                                      "data": {"version": 2, "onImage": on, "offImage": off, "buttonId": 1,
                                                               "numButtonsInGroup": 1, "handleName": "Data",
                                                               "gestureBehaviour": "Instant"}},
                      "handle remapping": {"version": 1, "map": []},
                      "bounds": {"version": 2, "acceptsHWFocus": "No", "showWhenDataModelInvalid": "Show",
                                 "whenVisible": "Always", "boundsType": "Absolute", "bounds": bstr(0, 0, w, h),
                                 "additionalInvalidatingHandles": []}}
            tmpl = None
            for name in spec.PAGES:
                for inst in skin.page(name)["componentsData"]:
                    if inst["componentData"]["type"].startswith("shToggle") and skin.param_of(inst) == c["key"]:
                        tmpl = skin.defs[inst["componentData"]["type"]]
                        inst["componentData"]["type"] = key
                        inst["bounds"]["bounds"] = bstr(x, y, w, h)
            if tmpl is None:
                raise SystemExit("post_skin: no toggle for %s" % c["key"])
            skin.add_def(key, {"version": tmpl["version"], "actions": tmpl["actions"], "backgroundData": tmpl["backgroundData"],
                               "ignoreMousePresses": False, "disableCoarseDataWheel": False, "repeats": 1,
                               "hideQLinkBounds": True, "componentsData": [focus, button]})


def write_buttons(skin):
    def put(key, off, on):
        o = Image.open(os.path.join(skin.dir, "sh_btn_%s_x_off.png" % key))
        if off.size != o.size or on.size != o.size:
            raise SystemExit("post_skin: %s: picture %s, generated %s" % (key, off.size, o.size))
        skin.png("sh_btn_%s_x_off.png" % key, off)
        skin.png("sh_btn_%s_x_on.png" % key, on)

    for c in spec.CONTROLS:
        if c["kind"] != "button":
            continue
        w, h = int(c["box"][2]), int(c["box"][3])
        if c["key"].startswith("step_"):
            put(c["key"], art.blank(w, h), art.flash(w, h, 70))            # the step tile is in the art / a picture
        else:
            put(c["key"], art.tile(c["text"], w, h, "off"), art.tile(c["text"], w, h, "on"))
    ew, eh = spec.ENC_PRESS
    put("enc_press", art.blank(ew, eh), art.flash(ew, eh, 40))
    bw, bh = spec.PATCH_BTN
    f = art.font("Bold", 34)

    # jack taps: nothing over the socket until touched, then the ring
    rg = art.ring()
    for j in spec.OUTS + spec.INS:
        on = art.blank(130, 96)
        on.alpha_composite(rg, (65 - rg.width // 2, 64 - rg.height // 2))
        put("tap_" + j["key"], art.blank(130, 96), on)
    # the value boxes' ends
    for name in os.listdir(skin.dir):
        m = re.match(r"sh_arrow_\d+_.+_(prev|next)\.png$", name)
        if m:
            o = Image.open(os.path.join(skin.dir, name))
            skin.png(name, art.arrow(m.group(1), o.size[0], o.size[1]))


# ------------------------------------------------------------------------------------------------ the pictures
class Pictures:
    """the injected pictures of one page, with the condition each shows under (for the previews too)"""

    def __init__(self, skin, page):
        self.skin, self.page, self.items = skin, page, []

    def add(self, name, img_file, x, y, w, h, conds):
        """conds: [(param key, option)] all of which must hold"""
        self.items.append((name, img_file, x, y, w, h, conds))

    def components(self):
        out = []
        for name, f, x, y, w, h, conds in self.items:
            hs = []
            for k, opt in conds:
                p = self.skin.params[self.skin.index[k]]
                hs.append(ie(opt, len(p["options"]), self.skin.index[k]))
            out.append(image_instance(name, f, x, y, w, h, hs))
        return out


def tile_pieces(im, x0, y0, T):
    """-> [(piece, x, y)]: im (placed at x0, y0) cut on a T-pixel page grid, each piece cropped to what it shows"""
    a = im.split()[3]
    out = []
    for gy in range((y0 // T) * T, y0 + im.size[1], T):
        for gx in range((x0 // T) * T, x0 + im.size[0], T):
            l, t = max(gx - x0, 0), max(gy - y0, 0)
            r, b = min(gx + T - x0, im.size[0]), min(gy + T - y0, im.size[1])
            if r <= l or b <= t:
                continue
            bb = a.crop((l, t, r, b)).getbbox()
            if not bb:
                continue
            l2, t2, r2, b2 = l + bb[0], t + bb[1], l + bb[2], t + bb[3]
            out.append((im.crop((l2, t2, r2, b2)), x0 + l2, y0 + t2))
    return out


def write_pictures(skin):
    written = set()

    def once(name, fn):
        if name not in written:
            skin.png(name, fn())
            written.add(name)
        return name

    curves = json.load(open(os.path.join(ROOT, "build", "diagrams.json")))
    if len(curves) != len(spec.TYPES):
        raise SystemExit("post_skin: build/diagrams.json has %d curves, %d types" % (len(curves), len(spec.TYPES)))
    out_i = {o["key"]: n for n, o in enumerate(spec.OUTS)}
    in_i = {j["key"]: n for n, j in enumerate(spec.INS)}
    out_pos = {}
    for j in spec.JACKS:
        if j["kind"] == "out":
            out_pos[j["key"]] = (j["page"],) + spec.jack_xy(j)
    rings = art.ring()
    order = {"MAIN": 0, "LFO": 2, "TIDAL": 3, "RANDOM": 4}
    pages = {}
    for page in spec.PAGES:
        P = Pictures(skin, page)
        if page == "MAIN":
            x, y, w, h = spec.DIAG_BOX
            for t in range(len(spec.TYPES)):
                g, k = t // spec.DIAG_GROUP, t % spec.DIAG_GROUP + 1
                f = once("ds_diag_%02d.png" % (t + 1), lambda t=t: art.diagram(curves[t], spec.TYPES[t][0]))
                P.add("Diagram", f, x, y, w, h, [("diag_%d" % g, k)])
        if page == "SEQ":
            for s in range(8):
                c = spec.CTRL["step_%d" % (s + 1)]
                x, y, w, h = [int(round(v)) for v in c["box"]]
                for opt, st in ((1, "saved"), (2, "on")):
                    f = once("ds_step_%d_%s.png" % (s + 1, st), lambda c=c, st=st, w=w, h=h: art.tile(c["text"], w, h, st, art.F_BIG))
                    P.add("Step", f, x, y, w, h, [("stp_%d" % (s + 1), opt)])
        jacks = [j for j in spec.JACKS if j["page"] == page]
        nsrc = len(spec.OUTS) + 1
        # HOMICIDE's cables (0.2.2): every input's cable switches on its src_ (the output feeding it). Same page: the whole
        # cable. Other page: on the input's page the cable comes in from the edge toward the output's page; on the
        # output's page a cable leaves by the edge toward the input's page (xo_). Cut into 128 px tiles.
        for j in jacks:
            if j["kind"] != "in":
                continue
            jx, jy = spec.jack_xy(j)
            for n, o in enumerate(spec.OUTS):
                col = spec.CABLE_COLOURS[n]
                cond = [("src_" + j["key"], n + 1)]
                if o["page"] == page:
                    ox, oy = spec.jack_xy(o)
                    im, x0, y0 = art.hm_cable(art.cable_points((ox, oy), (jx, jy), floor=art.HM_FLOOR), col)
                    pre = "ds_c_%s_%s" % (o["key"], j["key"])
                else:
                    side = "r" if spec.PAGE_ORDER[o["page"]] > spec.PAGE_ORDER[page] else "l"
                    im, x0, y0 = art.hm_edge((jx, jy), side, art.src_y(n), col)
                    pre = "ds_xi_%s_%s" % (o["key"], j["key"])
                for t, (piece, px, py) in enumerate(tile_pieces(im, x0, y0, 192)):
                    name = "%s_%d.png" % (pre, t)
                    once(name, lambda piece=piece: piece)
                    P.add("Cable", name, px, py, piece.width, piece.height, cond)
        for o, pg in spec.XO:
            if o["page"] != page:
                continue
            n = out_i[o["key"]]
            side = "r" if spec.PAGE_ORDER[pg] > spec.PAGE_ORDER[page] else "l"
            im, x0, y0 = art.hm_edge(spec.jack_xy(o), side, art.page_y(pg), spec.CABLE_COLOURS[n])
            for t, (piece, px, py) in enumerate(tile_pieces(im, x0, y0, 192)):
                name = "ds_xo_%s_%s_%d.png" % (o["key"], pg.lower(), t)
                once(name, lambda piece=piece: piece)
                P.add("Cable", name, px, py, piece.width, piece.height, [("xo_%s_%s" % (o["key"], pg.lower()), 1)])
        # the picked jack's ring (HOMICIDE's sel)
        rf = once("ds_ring.png", lambda: rings)
        for j in jacks:
            if j["kind"] not in ("in", "out"):
                continue
            jx, jy = spec.jack_xy(j)
            k = [x["key"] for x in spec.SEL_JACKS].index(j["key"]) + 1
            P.add("Held", rf, jx - rings.width // 2, jy - rings.height // 2, rings.width, rings.height,
                  [("sel", k)])
        pages[page] = P
    return pages


def write_picklists(skin):
    """the sockets' pick lists: every option redrawn as a big Bold tile (the framework's list font is far too small)"""
    f = art.font("Bold", 26)
    done = set()
    for key, d in skin.defs.items():
        m = re.match(r"shPopOpt_\d+_(.+)_(\d+)$", key)
        if not m or m.group(1) not in skin.index:
            continue
        text = skin.params[skin.index[m.group(1)]]["options"][int(m.group(2))]
        if text == "-":
            text = "UNPLUG"
        b = d["componentsData"][0]["componentData"]["data"]
        if b["offImage"] in done:
            continue
        done.add(b["offImage"])
        _, _, w, h = [int(v) for v in d["componentsData"][0]["bounds"]["bounds"].split()]
        skin.png(b["offImage"], art.tile(text, w, h, "off", f).convert("RGB"))
        skin.png(b["onImage"], art.tile(text, w, h, "on", f).convert("RGB"))


def main():
    folder = sys.argv[1]
    preview = sys.argv[sys.argv.index("--preview") + 1] if "--preview" in sys.argv else None
    skin = Skin(folder)
    if [t.split("|")[0] for t in skin.tabs] != spec.PAGES:
        raise SystemExit("post_skin: tabs %s, expected %s" % (skin.tabs, spec.PAGES))
    bad = []
    for i, page in enumerate(spec.PAGES):
        p = art.page_art(page)
        bad += [(page,) + b for b in p.overlaps()]
        pg = skin.page(page)
        bgname = pg["componentsData"][0]["componentData"]["data"]["image"]
        skin.png(bgname, p.finish().convert("RGB"))
        pg["componentsData"] = [c for c in pg["componentsData"] if c["componentData"]["name"] != "Mode"]
    if bad:
        raise SystemExit("post_skin: overlaps on the panel: %s" % bad)
    radii = write_knobs(skin)
    write_tiles(skin)
    write_buttons(skin)
    pics = write_pictures(skin)
    n = 0
    for page in spec.PAGES:
        pg = skin.page(page)
        comps = pics[page].components()
        allc = pg["componentsData"]
        touch = [c for c in allc if (skin.param_of(c) or "").startswith("tap_")]
        rest = [c for c in allc if c not in touch]
        pg["componentsData"] = rest + comps + touch
        n += len(comps)
    # images the skin no longer uses
    used = set(re.findall(r'"([^"]+\.png)"', json.dumps(skin.tui)))
    for name in os.listdir(folder):
        if name.endswith(".png") and (name.startswith("sh_") or name.startswith("ds_")) and name not in used:
            os.remove(os.path.join(folder, name))
    skin.save()
    print("post_skin: %d pages, knob radii %s, %d pictures" % (len(spec.PAGES), radii, n))
    if preview:
        import preview as pv
        pv.render_all(folder, preview)


if __name__ == "__main__":
    main()
