#!/usr/bin/env python3
"""Q539 browser check and pictures on built Base pages. Run behind `flock /tmp/nmsk_browser.lock_b`.

    python3 scripts/anatomy/q539/check_shots_q539.py <tag> <out dir> <page dir> [<page dir> ...]      -> <tag>_result.json + png files"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

LR = lambda b: [f"{b}_r", f"{b}_l"]
LEV = LR("zan_iliococcygeus_muscle") + LR("zan_pubococcygeus_muscle") + LR("zan_pubo_analis_muscle")
ARCH = LR("levator_ani") + LR("tendinous_arch_levator_ani")
PEL = ["hip_bone_r", "sacrum", "coccyx"]
TH, LG = "lateral_intermuscular_septum_r", "posterior_intermuscular_septum_leg_r"
# name: (azimuth from the front, elevation, aimed at, context, zoom)
VIEWS = {"pelvis_inside": (-1.5708, 0.1, ["levator_ani_r", "zan_iliococcygeus_muscle_r"], ARCH[::2] + LEV[::2] + PEL + ["obturator_internus_r", "zan_obturator_internus_muscle_r"], 1.7),
         "pelvis_above": (0.0, 1.35, ["levator_ani_r", "levator_ani_l"], ARCH + LEV + PEL + ["hip_bone_l"], 1.7),
         "thigh_right": (0.6, 0.0, [TH], [TH, "femur_r", "zan_lateral_intermuscular_septum_of_arm_r", "humerus_r"], 1.2),
         "leg_right": (3.1416, 0.0, [LG], [LG, "tibia_r", "fibula_r", "zan_posterior_intermuscular_septum_of_leg_r"], 1.3)}
COL = {"levator_ani": "#ffe119", "tendinous_arch_levator_ani": "#00b5ff", "lateral_intermuscular_septum": "#e6194b", "posterior_intermuscular_septum_leg": "#e6194b",
       "zan_lateral_intermuscular_septum_of_arm": "#00b5ff", "zan_posterior_intermuscular_septum_of_leg": "#00b5ff"}
AIM = """([ids, az, el, z]) => { const L = __q339.api().list(); let lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  L.filter(r => ids.includes(r.id)).forEach(r => { for (let i=0;i<3;i++){ lo[i]=Math.min(lo[i],r.bmin[i]); hi[i]=Math.max(hi[i],r.bmax[i]); } });
  const c=[0,1,2].map(i=>(lo[i]+hi[i])/2), s=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]); __q334.cam({az, el, dist: s*z+120, tgt: c}); return [lo, hi]; }"""
SEARCH = """() => [...document.querySelectorAll('#list button.item')].map(e => e.title + ((e.parentNode.querySelector('[data-id]') || {getAttribute: () => null}).getAttribute('data-id') ? ' = ' + e.parentNode.querySelector('[data-id]').getAttribute('data-id') : '')).slice(0, 14)"""


def main():
    tag, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); res = {}
    with sync_playwright() as pw:
        for d in map(Path, sys.argv[3:]):
            srv, b, pg = V.open_page(pw, d, 1400, 900); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
            r = {}
            try:
                pg.wait_for_function("() => window.__q339 && window.NMSKSelectCtl && window.NMSKInnervation", timeout=240000); pg.wait_for_timeout(2500)
                pg.evaluate("() => document.querySelectorAll('.nt-x').forEach(x => x.click())"); front = pg.evaluate("() => __q339.cam().az")
                api = pg.evaluate("ids => __q339.api().list().filter(r => ids.includes(r.id)).map(r => [r.id, r.name, r.cat])", ARCH + LEV); r["records"] = api
                for q in ("levator ani", "tendinous arch of levator ani", "iliococcygeus"):
                    pg.evaluate("(q) => { const e = document.getElementById('search'); e.value = q; e.dispatchEvent(new Event('input', {bubbles: true})); }", q); pg.wait_for_timeout(1200)
                    r["search " + q] = pg.evaluate(SEARCH)
                pg.evaluate("() => { const e = document.getElementById('search'); e.value = ''; e.dispatchEvent(new Event('input', {bubbles: true})); }")
                for q in ("levator_ani", "iliococcygeus", "pubococcygeus"):
                    r["learn " + q] = pg.evaluate("(q) => { try { return (window.learnCtl.recsFor(q, 'r', null) || []).map(x => x.id || x); } catch (e){ return 'ERR ' + e; } }", q)
                for i in ("levator_ani_r", "zan_iliococcygeus_muscle_r", TH):
                    pg.evaluate("(i) => __q334.select(i)", i); pg.wait_for_timeout(900)
                    r["card " + i] = pg.evaluate("() => { const c = document.querySelector('#info, #infobox, .ibx-body, #card'); return c ? c.innerText.replace(/\\s+/g, ' ').slice(0, 1500) : null; }")
                    pg.screenshot(path=str(out / f"{tag}_{d.name}_card_{i}.png"))
                pg.evaluate("() => __q334.select(null)")
                for name, (az, el, aim, ctx, z) in VIEWS.items():
                    have = pg.evaluate("ids => { const L = __q339.api().list().map(r => r.id); return ids.filter(i => L.includes(i)); }", ctx)
                    pg.evaluate("() => NMSKSelectCtl.clear()"); pg.evaluate("ids => NMSKSelectCtl.markIds(ids)", have)
                    for i in have:
                        if i[:-2] in COL:
                            pg.evaluate("([h, i]) => NMSKSelectCtl.setUserColour(h, 'ids', [i])", [COL[i[:-2]], i])
                    pg.evaluate("() => { NMSKSelectCtl.setGroup('sel', 'show', true); NMSKSelectCtl.setGroup('oth', 'hide', true); }")
                    box = pg.evaluate(AIM, [aim, front + az, el, z]); pg.wait_for_timeout(1500)
                    pg.screenshot(path=str(out / f"{tag}_{d.name}_{name}.png")); r[name] = {"shown": have, "box": box}
                    pg.evaluate("() => NMSKSelectCtl.setGroup('oth', 'show', true)")
                pg.evaluate("() => NMSKSelectCtl.clear()")
                try:
                    pg.evaluate("() => NMSKAttach.open()"); pg.wait_for_timeout(2500); pg.fill("#att-q", "levator"); pg.wait_for_timeout(700)
                    r["attach levator"] = pg.evaluate("() => document.querySelector('#nm-att .att-res').innerText.replace(/\\s+/g, ' ').slice(0, 500)")
                    pg.fill("#att-q", "coccyg"); pg.wait_for_timeout(700)
                    r["attach coccyg"] = pg.evaluate("() => document.querySelector('#nm-att .att-res').innerText.replace(/\\s+/g, ' ').slice(0, 500)")
                except Exception as e:  # noqa: BLE001
                    r["attach levator"] = "ERR " + str(e)[:200]
                try:
                    pg.evaluate("() => NMSKModes.enter('inn')"); pg.wait_for_timeout(2500)
                    r["innervation levator"] = pg.evaluate("() => NMSKInnervation.search('levator')"); r["innervation coccygeus"] = pg.evaluate("() => NMSKInnervation.search('coccygeus')")
                except Exception as e:  # noqa: BLE001
                    r["innervation levator"] = "ERR " + str(e)[:200]
                r["errors"] = errs
            finally:
                res[d.name] = r; b.close(); srv.terminate()
    (out / f"{tag}_result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False)); print("Q539_CHECK_DONE", tag, {k: len(v.get("errors", ["incomplete"])) for k, v in res.items()})


if __name__ == "__main__":
    main()
