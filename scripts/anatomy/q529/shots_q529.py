#!/usr/bin/env python3
"""Q529 screenshots (deviceScaleFactor 1, 1400x900): lumbar plexus from the front (only plexus + bones shown; + psoas), and the
posterior forearm, roots / new nerves in distinct user colours, on a built Base page. Run behind `flock /tmp/nmsk_browser.lock_c`.

    python3 scripts/anatomy/q529/shots_q529.py <tag> <out_dir> <page_dir> [<page_dir> ...]
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

LR = lambda b: [f"{b}_r", f"{b}_l"]
ROOTS = sum((LR(f"lumbar_root_{x}") for x in ("T12", "L1", "L2", "L3", "L4")), [])
BR = sum((LR(b) for b in ("iliohypogastric_n", "ilioinguinal_n", "genitofemoral_n", "lateral_femoral_cutaneous_n", "femoral_n", "obturator_n",
                          "lumbosacral_trunk")), [])
BONES = [f"zan_vertebra_l{i}" for i in range(1, 6)] + ["zan_vertebra_t12", "sacrum"] + LR("hip_bone")
VIEWS = {
    "lumbar_plexus_front": (0.0, ROOTS + BR, BONES),
    "lumbar_plexus_front_psoas": (0.0, ROOTS + BR, BONES + LR("zan_psoas_major")),
    "forearm_back": (3.1416, ["posterior_cutaneous_n_forearm_r", "posterior_femoral_cutaneous_n_r", "posterior_interosseous_n_r",
                              "radial_n_superficial_branch_r", "radial_n_r"], ["radius_r", "ulna_r", "humerus_r"]),
}
COL = {"lumbar_root_T12": "#9e9e9e", "lumbar_root_L1": "#e6194b", "lumbar_root_L2": "#f58231", "lumbar_root_L3": "#ffe119",
       "lumbar_root_L4": "#911eb4", "posterior_cutaneous_n_forearm": "#00b5ff", "posterior_femoral_cutaneous_n": "#e6194b"}
AIM = """([ids, back, ybox]) => { const api = __q339.api(), L = api.list(); let lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  L.filter(r => ids.includes(r.id)).forEach(r => { for (let i=0;i<3;i++){ lo[i]=Math.min(lo[i],r.bmin[i]); hi[i]=Math.max(hi[i],r.bmax[i]); } });
  if (ybox) { lo[1] = Math.max(lo[1], ybox[0]); hi[1] = Math.min(hi[1], ybox[1]); }
  const c=[0,1,2].map(i=>(lo[i]+hi[i])/2), s=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
  const az = __q339.cam().az; api.orbit(az - back); api.focus(c, s*1.35+30); return [lo, hi]; }"""
YBOX = {"lumbar_plexus_front": [60, 300], "lumbar_plexus_front_psoas": [60, 300], "forearm_back": [0, 300]}


def main():
    tag, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    res = {}
    with sync_playwright() as pw:
        for d in map(Path, sys.argv[3:]):
            srv, b, pg = V.open_page(pw, d, 1400, 900)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
            try:
                pg.wait_for_function("() => window.__q339 && window.NMSKSelectCtl", timeout=240000); pg.wait_for_timeout(2500)
                pg.evaluate("() => { document.querySelectorAll('.nt-x').forEach(x => x.click()); }"); pg.wait_for_timeout(300)
                r = {}
                for name, (back, nerves, ctx) in VIEWS.items():
                    have = pg.evaluate("ids => { const L = __q339.api().list().map(r => r.id); return ids.filter(i => L.includes(i)); }", nerves + ctx)
                    pg.evaluate("() => NMSKSelectCtl.clear()"); pg.wait_for_timeout(200)
                    pg.evaluate("ids => NMSKSelectCtl.markIds(ids)", have)
                    for i in have:
                        c = COL.get(i[:-2])
                        if c:
                            pg.evaluate("([h, i]) => NMSKSelectCtl.setUserColour(h, 'ids', [i])", [c, i])
                    pg.evaluate("() => NMSKSelectCtl.setGroup('sel', 'show', true)")     # own / user colours, not the solid highlight
                    pg.evaluate("() => NMSKSelectCtl.setGroup('oth', 'hide', true)")
                    box = pg.evaluate(AIM, [[i for i in have if i in nerves], back, YBOX[name]]); pg.wait_for_timeout(1500)
                    pg.screenshot(path=str(out / f"{tag}_{d.name}_{name}.png"))
                    r[name] = {"shown": have, "box": box}
                    pg.evaluate("() => NMSKSelectCtl.setGroup('oth', 'show', true)")
                r["errors"] = errs
                res[d.name] = r
            finally:
                b.close(); srv.terminate()
    (out / f"{tag}_result.json").write_text(json.dumps(res, indent=1))
    print("Q529_SHOTS_DONE", tag, {k: len(v.get("errors", [])) for k, v in res.items()})


if __name__ == "__main__":
    main()
