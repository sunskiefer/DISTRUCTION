#!/usr/bin/env python3
"""Writes the DISTRUCTION Panel Editor: one HTML file, opened in any browser, to place every control yourself before
the plugin is built.

    python3 tools/panel_editor.py            -> build/DISTRUCTION-panel-editor.html

What it does: the five pages on their real panel (module, screens, jack strip; the jacks keep their grid so every
page matches); every knob, the TYPE encoder, every tile, value box and button as the picture the plugin shows,
dragged where you want; every name as its own piece of text, dragged on its own; knob sizes; align and spread a
selection; a red outline where something overlaps another part, a screw or the jack strip; the approved panel under
it to compare; EXPORT writes userlayout.json. Put that file in art/ and build: tools/spec.py reads it, and the art,
the skin and the touch areas all follow.
"""
import base64
import io
import json
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art  # noqa: E402
import spec  # noqa: E402


def data_url(im, fmt="PNG", q=84):
    b = io.BytesIO()
    if fmt == "JPEG":
        im.convert("RGB").save(b, "JPEG", quality=q)
    else:
        im.save(b, "PNG")
    return "data:image/%s;base64,%s" % (fmt.lower(), base64.b64encode(b.getvalue()).decode())


def stepper_picture(c):
    w, h = int(c["w"]), int(c["h"])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    art.rr(im, (0, 0, w - 1, h - 1), 8, fill=art.BOX + (255,), outline=art.TILE_EDGE + (255,), width=2)
    for d, x in (("prev", 0), ("next", w - 42)):
        im.alpha_composite(art.arrow(d, 42, h), (x, 0))
    if c.get("options"):
        txt = c["options"][int(c["default"])]
    else:
        txt = "%d" % c["default"]
    ImageDraw.Draw(im).text((w / 2, h / 2), txt, font=art.font("Bold", 28), fill=(236, 236, 236, 255), anchor="mm")
    return im


def items():
    out = []
    for c in spec.CONTROLS:
        k = c["kind"]
        it = {"page": c["page"], "key": c["key"], "kind": k, "label": c["label"] or ""}
        if k in ("knob", "att"):
            it.update(cx=c["cx"], cy=c["cy"], r=c["r"])
            it["knk"] = art.knob_kind(c["r"])
            if k == "knob":
                it["lxy"] = list(c.get("label_xy") or (c["cx"], c["cy"] + c["r"] + spec.KNOB_LABEL_DY))
        elif k == "encoder":
            it.update(cx=c["cx"], cy=c["cy"], r=c["r"])
            enc = art.scaled(art.part("encoder.png"), art.ENC_F)
            it["pics"] = {str(c["r"]): data_url(enc)}
            it["lxy"] = list(c.get("label_xy") or (c["cx"], c["cy"] + c["r"] + spec.KNOB_LABEL_DY))
        elif k == "step":
            it.update(cx=c["cx"], top=c["top"], w=c["w"], h=c["h"])
            it["pic"] = data_url(stepper_picture(c))
            it["lxy"] = list(c.get("label_xy") or (c["cx"], c["top"] + spec.STEP_LABEL_DY))
        elif k == "tiles":
            it["boxes"] = [list(b) for b in c["boxes"]]
            it["pics"] = [data_url(art.tile(o, int(b[2]), int(b[3]), "on" if i == c["default"] else "off",
                                            art.font("Bold", c.get("size", 30)))) for i, (o, b) in enumerate(zip(c["options"], c["boxes"]))]
            if c.get("label_xy"):
                it["lxy"] = list(c["label_xy"])
        elif k in ("tile", "button"):
            x, y, w, h = c["box"]
            it["box"] = [x, y, w, h]
            if k == "tile":
                txt, st = (c["text_on"], "on") if c["default"] else (c["text_off"], "off")
            else:
                txt, st = c["text"], "off"
            it["pic"] = data_url(art.tile(txt, int(w), int(h), st, art.F_BIG if c["key"].startswith("step_") else
                                          art.font("Bold", c.get("size", 30))))
            if c.get("label_xy"):
                it["lxy"] = list(c["label_xy"])
        out.append(it)
    return out


def main():
    pages = {}
    for n in spec.PAGES:
        pages[n] = {"bare": data_url(art.page_art(n, controls=False).finish(), "JPEG", 86),
                    "built": data_url(art.page_art(n).finish(), "JPEG", 80)}
    knobs = {"med": {str(r): data_url(art.knob_still(r, 0.5)) for r in range(36, 72, 2)},
             "small": {str(r): data_url(art.knob_still(r, 0.5)) for r in range(20, 36, 2)}}
    data = {"knobs": knobs, "W": spec.W, "H": spec.H, "strip": spec.STRIP_Y, "screws": [list(s) for s in spec.SCREWS],
            "pages": spec.PAGES, "bg": pages, "items": items(), "accent": "#%02x%02x%02x" % art.ACCENT,
            "screens": {k: list(v[:4]) for k, v in spec.SCREENS.items()}, "diag": spec.DIAG_BOX}
    tpl = open(os.path.join(spec.ROOT, "tools", "panel_editor_template.html")).read()
    html = tpl.replace("__FONT__", data_url_font()).replace("__DATA__", json.dumps(data))
    out = os.path.join(spec.ROOT, "build", "DISTRUCTION-panel-editor.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write(html)
    print("panel editor -> %s (%d KB)" % (out, len(html) // 1024))


def data_url_font():
    raw = open(os.path.join(art.FONTS, "TitilliumWeb-SemiBold.ttf"), "rb").read()
    return "data:font/ttf;base64," + base64.b64encode(raw).decode()


if __name__ == "__main__":
    main()
