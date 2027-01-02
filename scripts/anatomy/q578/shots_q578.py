#!/usr/bin/env python3
"""Q578: pictures of hip, trunk and forearm poses on built pages (muscles, fasciae, bones), one sheet, a row per page and build.

    python3 scripts/anatomy/q578/shots_q578.py OUT.png LABEL=PAGE_DIR [LABEL=PAGE_DIR ...] [--skin]"""
import argparse
import io
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

H = lambda *q: {"j": {"hip_r": list(q), "hip_l": list(q)}}  # noqa: E731
HIP, TRUNK, ARM = ([0, -30, 20], 620), ([0, 150, 0], 700), ([0, 230, 40], 900)
# name, pose, (centre, width mm), azimuths
SHOTS = [("hip 90", H(90, 0, 0), HIP, (0, 90, 180)), ("hip 132", H(132, 0, 0), HIP, (0, 90, 180)), ("hip abduction 39", H(5, 39, 0), HIP, (0, 180)),
         ("lumbar 60", {"r": {"lumbar": [60, 0, 0]}}, TRUNK, (0, 90)), ("supination -84", {"j": {"forearm_r": [-84], "forearm_l": [-84]}}, ARM, (0, 180))]
CLOSE = [("lumbar %d" % x, {"r": {"lumbar": [x, 0, 0]}}, TRUNK, (0, 40)) for x in (40, 50, 60)] + [("hip %d" % x, H(x, 0, 0), HIP, (90, 120)) for x in (90, 110, 132)]     # belly crease; back of the thigh from the side


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("pages", nargs="+"); ap.add_argument("--skin", action="store_true"); ap.add_argument("--close", action="store_true"); a = ap.parse_args(); rows = []
    with sync_playwright() as pw:
        for x in a.pages:
            lab, d = x.split("=", 1); srv, b, pg = V.open_page(pw, Path(d), 640, 640); row = []
            pg.wait_for_function("() => window.__q339 && window.__q508E && window.__poseApi && __poseApi.ready()", timeout=300000); pg.wait_for_timeout(1500)
            pg.add_style_tag(content="body *{visibility:hidden!important} [data-zz]{visibility:visible!important}"); pg.evaluate("()=>{__q339.api().canvas.setAttribute('data-zz','1')}")
            keep = ["bone", "cartilage", "muscle", "insertion", "joint", "fascia"] + (["skin"] if a.skin else [])
            pg.evaluate("(c)=>{const L=__q339.api().list();__q508E.setHidden(L.map(r=>r.id),false);__q508E.setHidden(L.filter(r=>!c.includes(r.cat)&&!(c.includes('fascia')&&/fascia/.test(r.id))).map(r=>r.id),true)}", keep); az0 = 0.0
            for n, p, (c, w), azs in (CLOSE if a.close else SHOTS):
                pg.evaluate("(p)=>{__poseApi.reset();__poseApi.apply(p)}", p); pg.wait_for_timeout(2500)
                for az in azs:
                    pg.evaluate("([d,c,w])=>{const api=__q339.api();api.orbit(d);api.focus(c,w,1);}", [math.radians(az) - az0, c, w]); az0 = math.radians(az); pg.wait_for_timeout(1400)
                    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB").resize((400, 400)); ImageDraw.Draw(im).text((6, 4), "%s | %s | %d deg" % (lab, n, az), fill=(200, 30, 30)); row.append(im)
            rows.append(row); b.close(); srv.terminate()
    o = Image.new("RGB", (400 * max(map(len, rows)), 400 * len(rows)), "white")
    for y, r in enumerate(rows):
        for k, im in enumerate(r):
            o.paste(im, (400 * k, 400 * y))
    o.save(a.out); print("SHOTS_Q578_OK", a.out)


if __name__ == "__main__":
    main()
