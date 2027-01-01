#!/usr/bin/env python3
"""Q562: pictures of the posed shoulder on a built page (muscles, bones, joints; or the skin) - one file per pose and side.

    python3 scripts/anatomy/q562/shots_q562.py PAGE_DIR OUT_PREFIX [--poses abd90,abd120,...] [--skin]"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

AIM = """([az,k]) => { const api=__q339.api(), L=api.list(); let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
 L.filter(r=>/^(clavicle|scapula|sternum|body_of_sternum|manubrium)/.test(r.id)).forEach(r=>{for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],r.bmin[i]);hi[i]=Math.max(hi[i],r.bmax[i]);}});
 api.orbit(az-(window.__az||0)); window.__az=az; api.focus([0,(lo[1]+hi[1])/2-20,0],hi[0]-lo[0],k); api.focus([0,(lo[1]+hi[1])/2-20,0],(hi[0]-lo[0])*k); }"""
POSES = {"rest": None, **{"abd%d" % a: [0, a, 0] for a in (30, 60, 90, 120, 150, 180)}, **{"flex%d" % a: [a, 10, 0] for a in (45, 90, 120, 160, 179)},
         "ext60": [-60, 10, 0], "report": {"j": {"shoulder_r": [0, 150, 0], "shoulder_l": [160, 10, 0]}},
         "bend": {"r": {"lumbar": [0, 20, 5], "thoracic": [-10, 20, 20]}}, "lumbar60": {"r": {"lumbar": [60, 0, 0]}}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page"); ap.add_argument("out"); ap.add_argument("--poses", default="abd90,abd120,abd150,abd180,flex160")
    ap.add_argument("--skin", action="store_true"); ap.add_argument("--size", type=int, default=800); ap.add_argument("--zoom", type=float, default=1.9)
    a = ap.parse_args()
    with sync_playwright() as pw:
        srv, b, pg = V.open_page(pw, Path(a.page), a.size, a.size)
        pg.wait_for_function("() => window.__q339 && window.__q508E && window.__poseApi && __poseApi.ready()", timeout=300000); pg.wait_for_timeout(1500)
        pg.add_style_tag(content="body *{visibility:hidden!important} [data-zz]{visibility:visible!important}")
        pg.evaluate("()=>{__q339.api().canvas.setAttribute('data-zz','1')}")
        cats = ["bone", "cartilage", "muscle", "insertion", "joint"] + (["skin"] if a.skin else [])
        pg.evaluate("(c)=>{const L=__q339.api().list();__q508E.setHidden(L.map(r=>r.id),false);__q508E.setHidden(L.filter(r=>!c.includes(r.cat)).map(r=>r.id),true)}", cats)
        for n in a.poses.split(","):
            q = POSES[n]
            pg.evaluate("(p)=>{ if(p) __poseApi.apply(Array.isArray(p)?{j:{shoulder_r:p,shoulder_l:p}}:p); else __poseApi.reset(); }", q); pg.wait_for_timeout(2500)
            for side, az in (("front", 0.0), ("back", math.pi)):
                pg.evaluate(AIM, [az, a.zoom]); pg.wait_for_timeout(1300)
                pg.screenshot(path="%s_%s_%s.png" % (a.out, n, side))
        b.close(); srv.terminate()
    print("SHOTS_Q562_OK", a.out)


if __name__ == "__main__":
    main()
