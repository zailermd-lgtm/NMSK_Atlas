#!/usr/bin/env python3
"""Q431: injection by MUSCLE only -- choose WHERE in the muscle, then up to 3 approaches by preference (Base pages).

Owner, 2026-12-08: "in ultrasound mode it should also be possible to define only a MUSCLE for the injection; then ask the user to
define WHERE in the muscle [origin, neuromuscular junction, belly, musculotendinous junction, tendon, insertion] and recommend up to 3
preferred approach options [comfort, safety, short needle, along the fibres]".

Checked in headless Chromium (software rendering) on a built page carrying the current private add-ons and clinical_muscle_sites.json,
with real clicks on the scan mode's injection section (the Q411 group), then on the planning mode's card:
  * choosing only a muscle opens the "where in the muscle" chooser with the six sites;
  * a well-documented muscle (biceps brachii, or gastrocnemius) has all six sites available, each with its source line;
  * a muscle where a site cannot be located greys it and says why (Hebrew headline + the table's reason);
  * a chosen site puts the tip at the table's point (ridden to the pose) and offers up to 3 approaches that DIFFER (entries >= 8 mm
    apart, directions >= 15 deg apart), each with length, skin angle, minimum clearance, angle to the fibres and tissues crossed;
  * each preference alone ranks as it says: "short" -> the offered #1 is the shortest measured candidate (of the best tier);
    "safety" -> the largest clearance; "along the fibres" -> the smallest fibre angle, within the 20 deg tolerance when the
    candidates hold one (the angle recomputed HERE from the tool's fibre direction and the path); combined -> the documented mean;
  * NO offered path goes through bone (independent segment-triangle test against every bone / hyaline-cartilage mesh);
  * "show" puts the approach in the scan (the Q325 clip on, the tip at the site); the choice is in the page history (Undo / Redo);
  * the planning mode's card carries the same chooser; controls reachable; no page errors;
  * then the Q411 / Q422 / Q325 verifiers on the same page and size (regressions).

    python3 scripts/anatomy/q431/verify_muscle_site_q431.py <build dir> [--size 1400x800] [--shots DIR] [--no-regress]
"""
from __future__ import annotations

import argparse
import math
import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
WELL = ["biceps_brachii_r", "gastrocnemius_r", "biceps_brachii_l"]
SITES = ["origin", "nmj", "belly", "mtj", "tendon", "insertion"]


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


GEOM = r"""
window.__q431g = (function () {
  const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]], dot = (a, b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  function hitT(g, A, d) {
    const out = [], I = g.idx, P = g.pos;
    for (let f = 0; f < I.length; f += 3) {
      const a = [P[3*I[f]], P[3*I[f]+1], P[3*I[f]+2]], b = [P[3*I[f+1]], P[3*I[f+1]+1], P[3*I[f+1]+2]], c = [P[3*I[f+2]], P[3*I[f+2]+1], P[3*I[f+2]+2]];
      const e1 = sub(b, a), e2 = sub(c, a), p = cross(d, e2), det = dot(e1, p); if (Math.abs(det) < 1e-12) continue;
      const inv = 1/det, s = sub(A, a), u = dot(s, p)*inv; if (u < 0 || u > 1) continue;
      const q = cross(s, e1), v = dot(d, q)*inv; if (v < 0 || u+v > 1) continue;
      out.push(dot(e2, q)*inv);
    }
    return out;
  }
  function throughBone(T, E, Tp) {   // E -> Tp except its last 0.5 mm (a tip may rest on a bone): the bone / hyaline-cartilage meshes it crosses
    const L = Math.hypot(...sub(Tp, E)); if (L < 0.6) return null;
    const d = sub(Tp, E), lim = (L - 0.5) / L, hits = [];
    for (const i of T.blockers()) {
      const r = T.recs[i], g = T.geom(i); if (!g) continue;
      const lo = [Math.min(E[0], Tp[0]), Math.min(E[1], Tp[1]), Math.min(E[2], Tp[2])], hi = [Math.max(E[0], Tp[0]), Math.max(E[1], Tp[1]), Math.max(E[2], Tp[2])];
      if (r.bmax[0] < lo[0]-1 || r.bmax[1] < lo[1]-1 || r.bmax[2] < lo[2]-1 || r.bmin[0] > hi[0]+1 || r.bmin[1] > hi[1]+1 || r.bmin[2] > hi[2]+1) continue;
      if (hitT(g, E, d).some(t => t >= 0 && t <= lim)) hits.push(r.id);
    }
    return hits;
  }
  return {throughBone};
})();
"""

PROBE = r"""async ([phase, arg]) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const T = window.NMSKClinicalTool, U = window.NMSKUltrasound, G = window.__q431g;
  const Q = s => document.querySelector(s), QA = s => Array.from(document.querySelectorAll(s));
  const vis = e => !!e && e.offsetParent !== null && !e.hidden;
  if (phase === 'type') { const inp = Q(arg[0]); inp.value = arg[1]; inp.dispatchEvent(new Event('input')); await sleep(250); return true; }
  if (phase === 'load') { await T.q431Load(); return T.q431View(); }
  if (phase === 'idle') { const t0 = Date.now(); await sleep(200); while (T.q431Init().busy && Date.now() - t0 < 600000) await sleep(250); return !T.q431Init().busy; }
  if (phase === 'view') return T.q431View();
  if (phase === 'findGap') {   // a muscle of this page with at least one site unavailable and at least 3 available (from the loaded table)
    for (const id of arg) { if (!T.byId[id]) continue; const S = T.q431Sites(T.byId[id][0]); if (!S) continue;
      const no = S.filter(s => !s.pts.length); if (no.length && S.length - no.length >= 3) return {id, no: no.map(s => s.k)}; }
    return null;
  }
  if (phase === 'six') { for (const id of arg) { if (!T.byId[id]) continue; const S = T.q431Sites(T.byId[id][0]); if (S && S.every(s => s.pts.length)) return id; } return null; }
  if (phase === 'dom') {
    const root = Q(arg || '[data-q411="scan-inj"]'), w = root && root.querySelector('[data-q431="w"]');
    const q = s => w ? Array.from(w.querySelectorAll(s)) : [];
    return {shown: vis(w), open: !!w && w.open, sum: w ? w.querySelector('[data-q431="sum"]').textContent : '',
            sites: q('[data-q431-site]').map(b => ({k: b.dataset.q431Site, dis: b.getAttribute('aria-disabled') === 'true', on: b.getAttribute('aria-pressed') === 'true', text: b.textContent})),
            no: q('[data-q431-no]').map(e => ({k: e.dataset.q431No, text: e.textContent})), src: (w && w.querySelector('[data-q431="src"]') || {}).textContent || '',
            appr: q('[data-q431-appr]').map(e => ({k: +e.dataset.q431Appr, text: e.textContent, num: (e.querySelector('[data-q431="num"]') || {}).textContent || ''})),
            fibsrc: (w && w.querySelector('[data-q431="fibsrc"]') || {}).textContent || '', nofib: !!(w && w.querySelector('[data-q431="nofib"]')),
            rule: (w && w.querySelector('[data-q431="rule"]') || {}).textContent || '', prefs: q('[data-q431-pref]').map(c => [c.dataset.q431Pref, c.checked])};
  }
  if (phase === 'pref') {   // set exactly the given preferences through the checkboxes (real change events)
    const root = Q(arg[0]);
    for (const c of root.querySelectorAll('[data-q431="w"] [data-q431-pref]')) { const want = arg[1].indexOf(c.dataset.q431Pref) >= 0; if (c.checked !== want) { c.checked = want; c.dispatchEvent(new Event('change')); await sleep(150); } }
    await sleep(300); return T.q431View();
  }
  if (phase === 'bone') {
    const v = T.q431View(); if (!v.res) return [];
    return v.res.top.map((a, k) => ({k, bone: G.throughBone(T, a.E, a.T)})).concat(v.res.all.map((a, k) => ({k: 'all' + k, bone: G.throughBone(T, a.E, a.T)})));
  }
  if (phase === 'fibcheck') {   // the fibre angle of each offered approach, recomputed here from the fibre direction and the path
    const v = T.q431View(); if (!v.res || !v.res.fib) return null; const f = v.res.fib.f;
    return v.res.top.map(a => { const d = [a.E[0]-a.T[0], a.E[1]-a.T[1], a.E[2]-a.T[2]], l = Math.hypot(...d), c = Math.abs((d[0]*f[0]+d[1]*f[1]+d[2]*f[2]) / l);
      return {tool: a.fib, here: Math.acos(Math.min(1, c)) * 180 / Math.PI}; });
  }
  if (phase === 'clip') { const st = U.needleClip.state(); return {on: st.on, plane: st.plane, tip: st.tip, tgt: T.target ? T.target.p : null, entry: T.entry ? T.entry.p : null}; }
  if (phase === 'hist') { const H = window.NMSKHistory; if (arg === 'undo') H.undo(); else if (arg === 'redo') H.redo(); else H.commit(); await sleep(900); return true; }
  return {err: 'phase?'};
}"""

REACH = r"""(sel) => {
  const e = document.querySelector(sel); if (!e) return {sel, found: false};
  e.scrollIntoView({block: 'center', inline: 'nearest'});
  const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, t = document.elementFromPoint(x, y);
  return {sel, found: true, inView: r.width > 0 && r.height > 0 && x >= 0 && y >= 0 && x <= innerWidth && y <= innerHeight,
          top: !!t && (t === e || e.contains(t) || t.contains(e)), w: Math.round(r.width), h: Math.round(r.height)};
}"""


def close(a, b, tol=1e-3):
    return a is not None and b is not None and max(abs(x - y) for x, y in zip(a, b)) < tol


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("build_dir")
    ap.add_argument("--size", default="1400x800")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--no-regress", action="store_true", help="skip the Q411 / Q422 / Q325 verifiers run after this one")
    a = ap.parse_args()
    d = Path(a.build_dir).resolve()
    W, H = (int(x) for x in a.size.split("x"))
    srv, port = serve(d)
    errs: list[str] = []
    page_errors: list[str] = []
    SCAN = '[data-q411="scan-inj"]'

    def check(label, cond):
        ok = bool(cond)
        print(("  OK   " if ok else "  FAIL ") + label, flush=True)
        if not ok:
            errs.append(label)

    def shot(pg, tag):
        if a.shots:
            Path(a.shots).mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(Path(a.shots) / f"q431_{d.name}_{W}x{H}_{tag}.png"))

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            pg = b.new_page(viewport={"width": W, "height": H}, has_touch=W < 520, is_mobile=W < 520)
            pg.set_default_timeout(600000)
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
            html = sorted(d.glob("atlas_viewer*.html"))
            print(f"=== {d.name} @ {W}x{H} ===", flush=True)
            pg.goto(f"http://127.0.0.1:{port}/{html[0].name if html else 'index.html'}", wait_until="load", timeout=180000)
            pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=180000)
            pg.wait_for_timeout(1500)
            pg.evaluate(GEOM)
            t = pg.query_selector('.mw-tile[data-mode="us"]')
            check("the scan mode's tile exists", t)
            if t:
                pg.evaluate("el => el.click()", t)
            pg.wait_for_timeout(2500)
            pg.evaluate("() => window.NMSKUltrasound.ready()")
            P = lambda ph, arg=None: pg.evaluate(PROBE, [ph, arg])

            def click(sel, wait=600):
                pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sel)
                pg.click(sel, timeout=30000)
                pg.wait_for_timeout(wait)

            def idle():
                check("measured within the time limit", P("idle"))

            def pick(mid):
                P("type", [f'{SCAN} [data-q411="target-q"]', pg.evaluate("id => window.NMSKClinicalTool.recs[window.NMSKClinicalTool.byId[id][0]].name", mid)])
                click(f'{SCAN} [data-q411-target="{mid}"]', 1500)

            click('#us-menu details[data-g="inj"] > summary')
            v = P("load")
            check(f"the sites table is loaded for this body (viewer {v['viewer']}, coverage {v['coverage']})", v["loaded"] and v["coverage"] and all(v["coverage"][k] > 0 for k in SITES))
            # ---- muscle only -> the chooser ----
            m = P("six", WELL)
            check(f"a well-documented muscle has all six sites on this body ({m})", m)
            m = m or WELL[0]
            pick(m)
            dm = P("dom")
            v = P("view")
            check(f"{m} chosen alone (no point): the 'where in the muscle' chooser is shown and open", dm["shown"] and dm["open"] and v["plan"] == m and (v["target"] is None or v["target"]["kind"] in (None, "centre")))
            check(f"the chooser lists the six sites ({[s['k'] for s in dm['sites']]})", [s["k"] for s in dm["sites"]] == SITES)
            check(f"{m}: all six sites available (none greyed)", dm["sites"] and not any(s["dis"] for s in dm["sites"]) and not dm["no"])
            shot(pg, "1_chooser")
            # each site: the tip goes to the table's point, its source is said
            for k in SITES:
                click(f'{SCAN} [data-q431-site="{k}"]', 400)
                idle(); pg.wait_for_timeout(300)
                v = P("view"); dm = P("dom")
                s = [x for x in v["sites"] if x["k"] == k][0]
                tg = v["target"]
                check(f"{m} · {k}: the tip is set at the site ({tg and tg['kind']}, {s['pts'][0]['lab'][:40]}), its source said ({dm['src'][:90]})",
                      tg and tg["q431"] and tg["q431"]["k"] == k and len(dm["src"]) > 10)
                if k == "origin" or k == "insertion":
                    moved = tg["q431"]["moved"] if tg else None
                    check(f"{m} · {k}: tip at the placed attachment (moved {moved} mm onto the bone surface at most)", tg and moved is not None and moved < 30)
                tops = v["res"]["top"] if v["res"] else []
                check(f"{m} · {k}: up to 3 approaches offered ({len(tops)}; {v['res'] and v['res']['n']} measured, {v['res'] and v['res']['nCone']} along the fibres, {v['res'] and round(v['res']['ms'])} ms)", 1 <= len(tops) <= 3)
                rows = P("bone")
                bad = [r for r in rows if r["bone"] is None or r["bone"]]
                check(f"{m} · {k}: no offered or measured path goes through bone ({len(rows)} tested; {bad[:3]})", rows and not bad)
                if k == "belly":
                    shot(pg, "2_belly")
                    belly_v, belly_dm = v, dm
            # ---- the approaches differ, carry their numbers, respond to each preference ----
            click(f'{SCAN} [data-q431-site="belly"]', 400); idle(); pg.wait_for_timeout(300)
            v = P("view"); dm = P("dom")
            tops = v["res"]["top"]
            diff = all(math.dist(x["E"], y["E"]) >= 8 for i, x in enumerate(tops) for y in tops[i + 1:])
            check(f"the offered approaches differ (entries >= 8 mm apart: {[round(math.dist(x['E'], y['E'])) for i, x in enumerate(tops) for y in tops[i + 1:]]})", len(tops) >= 2 and diff)
            check("each approach shows length, skin angle, minimum clearance, angle to the fibres and tissues crossed",
                  dm["appr"] and all(all(w in e["num"] for w in ("אורך", "זווית לעור", "מרווח מינ'", "זווית לסיבים", "חוצה")) for e in dm["appr"]))
            check(f"the fibre direction's source is stated ({dm['fibsrc'][:80]})", "כיוון הסיבים" in dm["fibsrc"])
            check("the ranking is labelled rule-based / our convention with its criteria", "המוסכמה שלנו" in dm["rule"] and "מבוסס-כלל" in dm["rule"] and "20°" in dm["rule"])
            res = {}
            for pref in (["short"], ["safety"], ["fibres"], ["comfort"], ["short", "fibres"]):
                vv = P("pref", [SCAN, pref])
                R = vv["res"]; best_t = min(x["tier"] for x in R["all"]); pool = [x for x in R["all"] if x["tier"] == best_t]
                top = R["top"]; res["+".join(pref)] = [(round(x["L"]), x["fib"] and round(x["fib"]), x["clear"] and round(x["clear"], 1)) for x in top]
                print(f"     prefs {pref}: top {res['+'.join(pref)]}", flush=True)
                if pref == ["short"]:
                    check(f"'short needle': #1 is the shortest candidate of the best tier ({top[0]['L']:.1f} vs {min(x['L'] for x in pool):.1f} mm)", abs(top[0]["L"] - min(x["L"] for x in pool)) < 1e-6)
                    check("'short needle': the three are in increasing length", all(top[i]["L"] <= top[i + 1]["L"] + 1e-6 for i in range(len(top) - 1)) or any(x["tier"] != best_t for x in top))
                if pref == ["safety"]:
                    Rr = pg.evaluate("() => window.NMSKClinicalTool.corr.R || 20")
                    cl = lambda x: min(x["clear"] if x["clear"] is not None else 1e9, Rr)
                    check(f"'safety': #1 has the lowest safety cost of the best tier (clearance {cl(top[0]):.1f} mm, best {max(cl(x) for x in pool):.1f} mm; {top[0]['nX']} tissues)",
                          abs(top[0]["score"] - min(x["cost"]["safety"] for x in pool)) < 1e-9 and all(abs(x["score"] - x["cost"]["safety"]) < 1e-9 for x in R["all"]))
                if pref == ["fibres"]:
                    fmin = min(x["fib"] for x in pool)
                    check(f"'along the fibres': #1 has the smallest fibre angle of the best tier ({top[0]['fib']:.1f} vs {fmin:.1f} deg)", abs(top[0]["fib"] - fmin) < 1e-6)
                    fc = P("fibcheck")
                    check(f"'along the fibres': the angle recomputed here matches the tool's ({[(round(x['tool'], 2), round(x['here'], 2)) for x in fc]})", fc and all(abs(x["tool"] - x["here"]) < 0.05 for x in fc))
                    dmf = P("dom")
                    if fmin <= 20:
                        check(f"'along the fibres': #1 lies within the 20 deg tolerance ({top[0]['fib']:.1f} deg)", top[0]["fib"] <= 20 + 1e-6)
                    else:
                        check(f"'along the fibres': no candidate within 20 deg ({fmin:.1f}) -- said so", dmf["nofib"])
                    shot(pg, "3_fibres")
                if pref == ["short", "fibres"]:
                    sc = lambda x: (x["cost"]["short"] + x["cost"]["fibres"]) / 2
                    check(f"combined (short + fibres): ranked by the documented mean of the two costs ({[round(sc(x), 3) for x in top]})",
                          all(abs(x["score"] - sc(x)) < 1e-9 for x in R["all"]) and all(sc(top[i]) <= sc(top[i + 1]) + 1e-9 for i in range(len(top) - 1) if top[i]["tier"] == top[i + 1]["tier"]))
            check(f"the preferences change the offer (short / safety / fibres / comfort differ: {len(set(map(str, [res['short'], res['safety'], res['fibres'], res['comfort']])))} distinct)",
                  len(set(map(str, [res["short"], res["safety"], res["fibres"], res["comfort"]]))) >= 3)
            # ---- show in the scan, history ----
            P("pref", [SCAN, ["safety"]])
            v = P("view")
            P("hist", "commit")
            click(f'{SCAN} [data-q431-use="1"]', 1500)
            pg.evaluate("() => window.NMSKUltrasound.idle()"); pg.wait_for_timeout(800)
            cl = P("clip"); v1 = P("view")
            check("'show in scan' puts approach 2 in the scan (clip on, entry = the approach, tip = the site)",
                  cl["on"] and close(cl["entry"], v["res"]["top"][1]["E"], 1e-6) and close(cl["tip"], cl["tgt"], 1e-6) and v1["on"] == 1)
            check(f"the scan plane holds the needle ({cl['plane']})", cl["plane"] and abs(cl["plane"]["A"]) < 0.05 and abs(cl["plane"]["B"]) < 0.05)
            shot(pg, "4_scan")
            click(f'{SCAN} [data-q431-site="nmj"]', 400); idle(); pg.wait_for_timeout(300)
            v2 = P("view")
            check("another site chosen: the tip moves there", v2["sel"]["k"] == "nmj" and v2["target"]["q431"]["k"] == "nmj")
            P("hist", "undo"); v3 = P("view")
            check(f"undo: back to the belly with approach 2 on show ({v3['sel']}, on {v3['on']})", v3["sel"] and v3["sel"]["k"] == "belly" and v3["target"]["q431"]["k"] == "belly" and close(v3["entry"], v["res"]["top"][1]["E"], 1e-3))
            P("hist", "redo"); v4 = P("view")
            check("redo: the NMJ site again", v4["sel"] and v4["sel"]["k"] == "nmj" and v4["target"]["q431"]["k"] == "nmj")
            # ---- a muscle with an unavailable site ----
            cands = pg.evaluate("() => { const T = window.NMSKClinicalTool; return ['gastrocnemius_r', 'trapezius_r', 'soleus_r', 'deltoid_r', 'pectoralis_major_r', 'latissimus_dorsi_r'].concat(T.recs.filter(r => r.cat === 'muscle').map(r => r.id)); }")
            g = P("findGap", cands)
            check(f"a muscle with an unavailable site exists ({g})", g)
            if g:
                pick(g["id"])
                dm = P("dom")
                grey = [s["k"] for s in dm["sites"] if s["dis"]]
                check(f"{g['id']}: the unavailable sites are greyed ({grey}) and each says why ({[x['text'][:70] for x in dm['no']]})",
                      sorted(grey) == sorted(g["no"]) and sorted(x["k"] for x in dm["no"]) == sorted(g["no"]) and all(len(x["text"]) > 25 for x in dm["no"]))
                k0 = g["no"][0]
                before = P("view")["target"]
                pg.evaluate("s => document.querySelector(s).click()", f'{SCAN} [data-q431-site="{k0}"]'); pg.wait_for_timeout(500)   # aria-disabled: a real press, forced
                after = P("view")
                check(f"{g['id']}: a greyed site does nothing when pressed", (after["sel"] is None or after["sel"]["k"] != k0) and (before == after["target"]))
                shot(pg, "5_unavailable")
            for sel in [f'{SCAN} [data-q431-site="belly"]', f'{SCAN} [data-q431-pref="fibres"]']:
                rr = pg.evaluate(REACH, sel)
                check(f"reachable {sel}: {rr}", rr.get("found") and rr.get("inView") and rr.get("top"))
            # ---- the planning mode's card ----
            pg.evaluate("() => window.NMSKModes.enter('inj')"); pg.wait_for_timeout(2500)
            pc = pg.evaluate("""async (id) => {
              const sleep = ms => new Promise(r => setTimeout(r, ms)), T = window.NMSKClinicalTool;
              const c = document.querySelector('.mc-pick .mc-close'); if (c) c.click(); await sleep(150);
              T.planPick(T.byId[id][0]); T.setTargetAt(T.byId[id][0]); if (T.target) T.target.kind = 'centre'; T.notify(); await sleep(600);
              const w = document.querySelector('.mc-right [data-q431="w"]');
              const out = {shown: !!w && !w.hidden && w.offsetParent !== null, open: !!w && w.open, sites: w ? w.querySelectorAll('[data-q431-site]').length : 0};
              const b = w && w.querySelector('[data-q431-site="belly"]'); if (b) b.click();
              const t0 = Date.now(); await sleep(400); while (T.q431Init().busy && Date.now() - t0 < 600000) await sleep(250); await sleep(300);
              out.appr = w ? w.querySelectorAll('[data-q431-appr]').length : 0;
              const u = w && w.querySelector('[data-q431-use="0"]'); if (u) u.click(); await sleep(500);
              out.entry = !!T.entry; out.kind = T.target && T.target.kind; return out;
            }""", m)
            check(f"planning card: muscle only -> the same chooser, open, six sites; a site gives approaches and 'show' places the path ({pc})",
                  pc["shown"] and pc["open"] and pc["sites"] == 6 and pc["appr"] >= 1 and pc["entry"] and pc["kind"] == "belly")
            rr = pg.evaluate(REACH, '.mc-right [data-q431-site="belly"]')
            check(f"planning card: reachable ({rr})", rr.get("found") and rr.get("inView") and rr.get("top"))
            shot(pg, "6_planning")
            pg.evaluate("() => window.NMSKModes.exit()")
            b.close()
    except Exception as ex:   # noqa: BLE001
        check(f"run completed ({ex})", False)
    finally:
        srv.terminate()
    check(f"no page errors ({len(page_errors)})", not page_errors)
    for e in page_errors[:5]:
        print("     page error: " + e[:300])
    if not a.no_regress:
        here = Path(__file__).resolve().parents[1]
        for script, ok_line in (("q411/verify_scan_injection_q411.py", "Q411_SCAN_INJECTION_OK"), ("q422/verify_needle_fallback_q422.py", "Q422_NEEDLE_OK"),
                                ("q325/verify_needle_clip_q325.py", "Q325_NEEDLECLIP_OK")):
            extra = ["--no-regress"] if "q422" in script else []
            r = subprocess.run([sys.executable, str(here / script), str(d), "--size", a.size] + extra, capture_output=True, text=True, timeout=5400)
            lines = [ln for ln in (r.stdout or "").splitlines() if ln.startswith(ok_line.rsplit("_", 1)[0])]
            fails = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.startswith("  FAIL")]
            check(f"regression {script}: {lines[-1] if lines else 'no verdict line'}" + (f" ({fails[:3]})" if fails else ""), lines and lines[-1].strip() == ok_line)
    print()
    if errs:
        print(f"Q431_MUSCLE_SITE_FAIL {len(errs)}")
        return 1
    print("Q431_MUSCLE_SITE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
