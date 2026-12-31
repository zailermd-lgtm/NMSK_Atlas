#!/usr/bin/env python3
"""Q527 screenshots (deviceScaleFactor 1, 1400x900): neck / axilla front, inguinal / obturator region, arm, posterior
forearm (PFCN piece), on a built Base page. Run behind `flock /tmp/nmsk_browser.lock_c`.

    python3 scripts/anatomy/q527/shots_q527.py <tag> <out_dir> <page_dir> [<page_dir> ...]
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

VIEWS = {
    "neck_axilla_front": (0.0, ["zan_roots_of_brachial_plexus_r", "brachial_trunk_superior_r", "brachial_trunk_middle_r", "brachial_trunk_inferior_r",
                                "brachial_div_superior_ant_r", "brachial_div_superior_post_r", "brachial_div_middle_ant_r", "brachial_div_middle_post_r",
                                "brachial_div_inferior_ant_r", "brachial_div_inferior_post_r", "brachial_cord_lateral_r", "brachial_cord_medial_r",
                                "brachial_cord_posterior_r", "zan_axillary_artery_r"],
                          ["scalenus_anterior_r", "scalenus_medius_r", "clavicle_r", "zan_first_rib_r"]),
    "inguinal_obturator": (0.35, ["obturator_n_r", "femoral_n_r", "lumbar_root_T12_r", "lumbar_root_L3_r", "lateral_femoral_cutaneous_n_r",
                                  "genitofemoral_n_r", "zan_femoral_artery_r", "zan_external_iliac_artery_r"],
                           ["hip_bone_r", "zan_psoas_major_r", "zan_obturator_membrane_r", "inguinal_ligament_r"]),
    "arm_front": (0.0, ["median_n_lateral_root_r", "zan_brachial_artery_r", "ulnar_n_r", "musculocutaneous_n_r"], ["biceps_brachii_r", "humerus_r"]),
    "forearm_back_pfcn": (3.1416, ["posterior_femoral_cutaneous_n_r", "posterior_interosseous_n_r", "radial_n_superficial_branch_r"], ["radius_r", "ulna_r"]),
}
AIM = """([ids, back, ybox]) => { const api = __q339.api(), L = api.list(); let lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  L.filter(r => ids.includes(r.id)).forEach(r => { for (let i=0;i<3;i++){ lo[i]=Math.min(lo[i],r.bmin[i]); hi[i]=Math.max(hi[i],r.bmax[i]); } });
  if (ybox) { lo[1] = Math.max(lo[1], ybox[0]); hi[1] = Math.min(hi[1], ybox[1]); }
  const c=[0,1,2].map(i=>(lo[i]+hi[i])/2), s=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
  const az = __q339.cam().az; api.orbit(az - back); api.focus(c, s*1.35+30); return [lo, hi]; }"""
YBOX = {"neck_axilla_front": [490, 650], "inguinal_obturator": [-120, 290], "arm_front": [230, 540], "forearm_back_pfcn": [0, 280]}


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
    print("Q527_SHOTS_DONE", tag, {k: len(v.get("errors", [])) for k, v in res.items()})


if __name__ == "__main__":
    main()
