#!/usr/bin/env python3
"""Q422: the needle planner never dead-ends, and a plan of 2+ injections (Base pages).

Owner, 2026-12-04: "if something is impossible or incorrect or for any reason -- one can always stay on the tissue or tissues
chosen, and then a preferred approach is proposed [and if it is better to split into 2 injections or more, for comfort, safety and
the like -- allow that too]".

Checked in headless Chromium (software rendering) on a built page carrying the current private add-ons, with real clicks on the
scan mode's injection section (the Q411 group) -- from a fresh load:

  * impossible case 1 (a marked tissue holds the tip): the suggestion lists nothing, the fallback says why (Hebrew), the chosen
    tissue and the marked set stay as they were, and ranked approaches are still offered, each with its tier ("least bad" when it
    crosses a marked tissue -- the crossed tissue named) and its measured trade-offs; one can be shown in the scan (clip on, tip at
    the target);
  * impossible case 2 (the needle too short): approaches are offered in the "needs a longer needle" tier, the length stated;
  * NO offered path goes through bone: every approach, every alternative point, every proposed and accepted injection is tested
    HERE against every bone / hyaline-cartilage mesh with an independent segment-triangle test (the last 0.5 mm, where a tip may
    rest on a bone, excepted -- the tool's TIP_TOUCH_MM);
  * a split is proposed for an elongated target (a muscle >= 100 mm long with < 2 documented motor points: one injection per
    100 mm, the length re-measured here), each site inside the muscle (own parity test), labelled rule-based / our convention;
    and for a muscle with 2+ documented motor points (one per point, the data's citation shown);
  * accept -> the plan holds one injection per site, drawn in 3-D; show injection 2 -> the working needle and the scan clip are
    that injection; edit (a new tip by a tap) re-measures it; add the path on show; reorder; remove; ignore a proposal;
  * the plan is in the page history: Undo takes the last change back, Redo restores it;
  * the planning mode's card carries the same plan and the same fallback;
  * controls reachable (scrolled to, not covered) at the given size; no page errors.

    python3 scripts/anatomy/q422/verify_needle_fallback_q422.py <build dir> [--size 1400x800] [--shots DIR]
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
MP_MUSCLES = ["biceps_brachii_r", "gastrocnemius_r", "deltoid_r", "biceps_brachii_l"]
LONG = ["sartorius_r", "gracilis_r", "semitendinosus_r", "rectus_femoris_r", "tibialis_anterior_r", "brachioradialis_r", "sartorius_l", "gracilis_l"]


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


# independent geometry (not the tool's): segment / triangle intersection (Moller-Trumbore), parity inside test, PCA length
GEOM = r"""
window.__q422g = (function () {
  const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]], dot = (a, b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  function hitT(g, A, d) {   // every t (in units of |d|) where the ray A + t d meets a triangle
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
  function throughBone(T, E, Tp) {   // E -> Tp, except its last 0.5 mm: does it cross any bone / hyaline cartilage mesh?
    const L = Math.hypot(...sub(Tp, E)); if (L < 0.6) return null;
    const d = sub(Tp, E), lim = (L - 0.5) / L, hits = [];
    for (const i of T.blockers()) {
      const r = T.recs[i], g = T.geom(i); if (!g) continue;
      let lo = [Math.min(E[0], Tp[0]), Math.min(E[1], Tp[1]), Math.min(E[2], Tp[2])], hi = [Math.max(E[0], Tp[0]), Math.max(E[1], Tp[1]), Math.max(E[2], Tp[2])];
      if (r.bmax[0] < lo[0]-1 || r.bmax[1] < lo[1]-1 || r.bmax[2] < lo[2]-1 || r.bmin[0] > hi[0]+1 || r.bmin[1] > hi[1]+1 || r.bmin[2] > hi[2]+1) continue;
      if (hitT(g, E, d).some(t => t >= 0 && t <= lim)) hits.push(r.id);
    }
    return hits;
  }
  function inside(g, p) { return hitT(g, p, [0.31, 0.83, 0.46]).filter(t => t > 1e-5).length % 2 === 1; }
  function length(g) {   // the vertex extent along the principal axis (covariance, Jacobi-free power iteration)
    const P = g.pos, n = P.length / 3, c = [0, 0, 0];
    for (let k = 0; k < P.length; k += 3) { c[0] += P[k]/n; c[1] += P[k+1]/n; c[2] += P[k+2]/n; }
    const C = [[0,0,0],[0,0,0],[0,0,0]];
    for (let k = 0; k < P.length; k += 3) { const d = [P[k]-c[0], P[k+1]-c[1], P[k+2]-c[2]]; for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) C[a][b] += d[a]*d[b]; }
    let v = [0.3, 0.7, 0.65]; for (let it = 0; it < 200; it++) { const w = [dot(C[0], v), dot(C[1], v), dot(C[2], v)], l = Math.hypot(...w); v = w.map(x => x/l); }
    let lo = Infinity, hi = -Infinity; for (let k = 0; k < P.length; k += 3) { const t = (P[k]-c[0])*v[0]+(P[k+1]-c[1])*v[1]+(P[k+2]-c[2])*v[2]; if (t < lo) lo = t; if (t > hi) hi = t; }
    return hi - lo;
  }
  return {throughBone, inside, length};
})();
"""

PROBE = r"""async ([phase, arg]) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const T = window.NMSKClinicalTool, U = window.NMSKUltrasound, G = window.__q422g;
  const Q = s => document.querySelector(s), QA = s => Array.from(document.querySelectorAll(s));
  const dist = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1], a[2]-b[2]);
  const vis = e => !!e && e.offsetParent !== null && !e.hidden;
  if (phase === 'findMp') return arg.find(id => T.byId[id] && T.planMotorPoints(T.recs[T.byId[id][0]]).length >= 2) || null;
  if (phase === 'findLong') {
    for (const id of arg) { if (!T.byId[id]) continue; const i = T.byId[id][0], g = T.geom(i); if (!g) continue;
      const n = T.planMotorPoints(T.recs[i]).length, L = G.length(g); if (n < 2 && L >= 100) return {id, n, L}; }
    return null;
  }
  if (phase === 'type') { const inp = Q(arg[0]); inp.value = arg[1]; inp.dispatchEvent(new Event('input')); await sleep(200); return true; }
  if (phase === 'idle') { const t0 = Date.now(); while (T.q422Init().busy && Date.now() - t0 < 300000) await sleep(250); return !T.q422Init().busy; }
  if (phase === 'view') return T.q422View();
  if (phase === 'q411') return T.q411();
  if (phase === 'bone') {   // every path the Q422 state offers or holds, tested here against every bone mesh
    const v = T.q422View(), rows = [];
    if (v.fb) { v.fb.list.forEach((a, k) => rows.push({w: 'fb' + k, E: a.E, T: v.fb.T})); v.fb.alt.forEach((x, k) => x.a && rows.push({w: 'alt' + k, E: x.a.E, T: x.p})); }
    if (v.prop) v.prop.sites.forEach((s, k) => s.a && rows.push({w: 'site' + k, E: s.a.E, T: s.p}));
    v.inj.forEach(it => it.a && rows.push({w: 'inj' + it.id, E: it.a.ep, T: it.tp, tier: it.a.tier}));
    return rows.map(r => Object.assign(r, {bone: G.throughBone(T, r.E, r.T)}));
  }
  if (phase === 'inside') {   // each proposed site inside its muscle (parity test here)
    const v = T.q422View(); return v.prop ? v.prop.sites.map(s => ({id: s.id, kind: s.kind, inside: G.inside(T.geom(s.i), s.p)})) : [];
  }
  if (phase === 'dom') {
    const fb = Q('[data-q411="scan-inj"] [data-q422="fb"]') || Q('[data-q422="fb"]');
    return {fbShown: vis(fb), fbText: fb ? fb.textContent : '', appr: QA('[data-q411="scan-inj"] [data-q422-appr]').map(e => ({k: e.dataset.q422Appr, tier: e.dataset.tier, text: e.textContent.slice(0, 260)})),
            why: QA('[data-q411="scan-inj"] [data-q422="why"]').map(e => e.textContent), prop: (Q('[data-q411="scan-inj"] [data-q422="prop"]') || {}).textContent || '',
            rule: (Q('[data-q411="scan-inj"] [data-q422="rule"]') || {}).textContent || '', cites: (Q('[data-q411="scan-inj"] [data-q422="cites"]') || {}).textContent || '',
            inj: QA('[data-q411="scan-inj"] [data-q422-inj]').map(e => +e.dataset.q422Inj), sum: (Q('[data-q411="scan-inj"] [data-q422="split-sum"]') || {}).textContent || '',
            msg: (Q('[data-q411="msg"]') || {}).textContent || '', cands: QA('[data-q411-cand]').length, drawn: T.q422Init().drawn.length};
  }
  if (phase === 'clip') {
    const st = U.needleClip.state();
    return {on: st.on, plane: st.plane, tip: st.tip, tgt: T.target ? T.target.p : null, entry: T.entry ? T.entry.p : null, pxIn: st.pxIn};
  }
  if (phase === 'tapTip') {   // the armed tap, as the canvas click delivers it (tool.armFn), at the muscle's inside centre
    const i = T.byId[arg][0], c = T.centreOf(i); if (!T.armFn) return {err: 'not armed'};
    T.armFn({p: c.p.slice(), i: i}); return {p: c.p};
  }
  if (phase === 'hist') { const H = window.NMSKHistory; if (arg === 'undo') H.undo(); else if (arg === 'redo') H.redo(); else H.commit(); await sleep(900); return H.state ? H.state() : null; }
  return {err: 'phase?'};
}"""

REACH = r"""(sel) => {
  const e = document.querySelector(sel); if (!e) return {sel, found: false};
  e.scrollIntoView({block: 'center', inline: 'nearest'});
  const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, t = document.elementFromPoint(x, y);
  return {sel, found: true, inView: r.width > 0 && r.height > 0 && x >= 0 && y >= 0 && x <= innerWidth && y <= innerHeight,
          top: !!t && (t === e || e.contains(t) || t.contains(e)), w: Math.round(r.width), h: Math.round(r.height)};
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("build_dir")
    ap.add_argument("--size", default="1400x800")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--no-regress", action="store_true", help="skip the Q411 / Q325 verifiers run after this one")
    a = ap.parse_args()
    d = Path(a.build_dir).resolve()
    W, H = (int(x) for x in a.size.split("x"))
    srv, port = serve(d)
    errs: list[str] = []
    page_errors: list[str] = []

    def check(label, cond):
        ok = bool(cond)
        print(("  OK   " if ok else "  FAIL ") + label, flush=True)
        if not ok:
            errs.append(label)

    def shot(pg, tag):
        if a.shots:
            Path(a.shots).mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(Path(a.shots) / f"q422_{d.name}_{W}x{H}_{tag}.png"))

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            pg = b.new_page(viewport={"width": W, "height": H})
            pg.set_default_timeout(300000)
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

            def no_bone(tag):
                rows = P("bone")
                bad = [r for r in rows if r["bone"] is None or r["bone"]]
                check(f"{tag}: none of the {len(rows)} offered / held paths goes through bone (independent test: {[(r['w'], r['bone']) for r in bad][:4]})", rows and not bad)
                return rows

            click('#us-menu details[data-g="inj"] > summary')
            v0 = P("view")
            check("fresh load: no plan, no fallback", not v0["inj"] and not v0["fb"] and not v0["prop"])
            m = P("findMp", MP_MUSCLES)
            if not m:
                raise RuntimeError("no muscle with 2+ motor points")
            P("type", ['[data-q411="target-q"]', pg.evaluate("id => window.NMSKClinicalTool.recs[window.NMSKClinicalTool.byId[id][0]].name", m)])
            click(f'[data-q411-target="{m}"]', 1500)
            click('[data-q411-mp="0"]', 1200)
            # ---- impossible case 1: a marked tissue holds the tip ----
            click('[data-q411="suggest"]', 2500)
            via = pg.evaluate("""() => { const T = window.NMSKClinicalTool, c = T.q411().listed[0]; if (!c) return [];
              return T.pathTissues(c.E, T.target.p).filter(x => x.kind !== 'skin' && x.i !== T.target.i && T.insideMesh(x.i, T.target.p) && !/(^|_)fat(_|$)|subcutane|adipose/.test(x.id)).map(x => ({id: x.id, name: T.recs[x.i].name})); }""")
            print(f"     {m}: tissues on the best path holding the tip: {[x['id'] for x in via]}", flush=True)
            if via:
                hold = via[0]
                P("type", ['[data-q411="keep-q"]', hold["name"]])
                click(f'[data-q411-res="{hold["id"]}"]', 2000)
            else:   # no enclosing tissue on this body: mark every tissue the near chips offer that lies within 1 mm of the tip
                hold = None
                pg.evaluate("() => { const T = window.NMSKClinicalTool; T.keepNear(3, 12).filter(x => x.d < 0.75).forEach(x => T.keepMark(x.i, true)); }")
            q0 = P("q411")
            click('[data-q411="suggest"]', 2500)
            idle()
            pg.wait_for_timeout(800)
            dm = P("dom"); v = P("view"); q1 = P("q411")
            print(f"     case 1: marked {q1['keep']}; listed {dm['cands']}; why {dm['why']}", flush=True)
            if q1["keep"]:
                check("case 1: the ordinary suggestion lists nothing (every path crosses the marked tissue)", dm["cands"] == 0)
                check("case 1: the fallback is shown and says why, in Hebrew", dm["fbShown"] and dm["why"] and any("הקצה עצמו" in w or "רקמה שסימנתם" in w for w in dm["why"]))
                check("case 1: the chosen tissue stays chosen and the marked set stays marked", q1["plan"] == m and q1["keep"] == q0["keep"] and q1["target"] and q0["target"] and q1["target"]["p"] == q0["target"]["p"])
                check(f"case 1: approaches are still offered ({len(v['fb']['list']) if v['fb'] else 0} ranked, {len(v['fb']['alt']) if v['fb'] else 0} in the same tissue)",
                      v["fb"] and (v["fb"]["list"] or v["fb"]["alt"]))
                tiers = [x["tier"] for x in v["fb"]["list"]]
                check(f"case 1: ranked by tier ({tiers})", tiers == sorted(tiers))
                check("case 1: an approach that crosses a marked tissue is labelled least-bad and names it, never 'meets the rules'",
                      all((x["tier"] >= 2) == bool(x["kx"]) for x in v["fb"]["list"]) and all(("הפחות גרוע" in e["text"]) == (int(e["tier"]) >= 2) for e in dm["appr"]))
                check("case 1: each approach states its measured trade-offs (depth, angle, vessel/nerve distance)", dm["appr"] and all("עומק" in e["text"] and "כלי-דם/עצב" in e["text"] for e in dm["appr"]))
                no_bone("case 1")
                shot(pg, "1_fallback")
                click('[data-q411="scan-inj"] [data-q422-use="a0"]', 1500)
                pg.evaluate("() => window.NMSKUltrasound.idle()")
                pg.wait_for_timeout(800)
                cl = P("clip")
                E0 = v["fb"]["list"][0]["E"] if v["fb"]["list"] else None
                check("case 1: 'show' puts the approach in the scan (clip on, entry = the approach, tip at the target)",
                      cl["on"] and E0 and cl["entry"] and max(abs(x - y) for x, y in zip(E0, cl["entry"])) < 1e-6 and cl["tip"] and max(abs(x - y) for x, y in zip(cl["tip"], cl["tgt"])) < 1e-6)
                check(f"case 1: the scan plane holds it ({cl['plane']})", cl["plane"] and abs(cl["plane"]["A"]) < 0.05 and abs(cl["plane"]["B"]) < 0.05)
                pg.evaluate("() => window.NMSKClinicalTool.keepClear()"); pg.wait_for_timeout(1200)
            else:
                check("case 1: a tissue holding the tip could be marked on this page", False)
            # ---- impossible case 2: the needle too short ----
            click('[data-q411-mp="0"]', 1200)
            pg.evaluate("() => { window.NMSKClinicalTool.len = 5; }")
            click('[data-q411="suggest"]', 2500)
            idle(); pg.wait_for_timeout(600)
            dm = P("dom"); v = P("view")
            check(f"case 2 (5 mm needle): the fallback says the shortest path is longer than the needle ({dm['why']})", dm["fbShown"] and any("ארוך יותר מהמחט" in w for w in dm["why"]))
            check(f"case 2: approaches offered, all in the 'longer needle' tier ({[x['tier'] for x in v['fb']['list']] if v['fb'] else None})",
                  v["fb"] and v["fb"]["list"] and all(x["tier"] in (1, 3) for x in v["fb"]["list"]))
            no_bone("case 2")
            pg.evaluate("() => { window.NMSKClinicalTool.len = 60; }")
            # ---- split: a muscle with 2+ documented motor points ----
            click('[data-q411="scan-inj"] [data-q422="split"] > summary', 600)
            check("the plan section opens (collapsible)", pg.evaluate("() => document.querySelector('[data-q411=\"scan-inj\"] [data-q422=\"split\"]').open"))
            click('[data-q411="scan-inj"] [data-q422="propose"]', 1000)
            idle(); pg.wait_for_timeout(500)
            v = P("view"); dm = P("dom")
            pr = v["prop"]
            print(f"     {m}: proposal {pr and pr['reasons']} sites {pr and [(s['kind'], s['a'] and s['a']['tier']) for s in pr['sites']]}", flush=True)
            check(f"{m}: a split is proposed by the documented motor points ({pr and pr['reasons']})", pr and pr["triggered"] and "mp" in pr["reasons"] and len(pr["sites"]) >= 2)
            check(f"{m}: one injection per documented point, at the point", pr and all(s["kind"] == "mp" for s in pr["sites"]))
            check("the proposal is labelled rule-based / our convention, with its criteria", "מבוסס-כלל" in dm["rule"] and "המוסכמה שלנו" in dm["rule"] and "100" in dm["rule"])
            check(f"the motor-point data's citation is shown ({dm['cites'][:120]})", len(dm["cites"]) > 20)
            no_bone("split (motor points)")
            # ---- split: an elongated muscle ----
            lg = P("findLong", LONG)
            if not lg:
                check("an elongated muscle with < 2 motor points exists on this page", False)
            else:
                P("type", ['[data-q411="target-q"]', pg.evaluate("id => window.NMSKClinicalTool.recs[window.NMSKClinicalTool.byId[id][0]].name", lg["id"])])
                click(f'[data-q411-target="{lg["id"]}"]', 1500)
                dm = P("dom")
                check(f"{lg['id']} ({lg['L']:.0f} mm, {lg['n']} motor points): the plan's summary suggests checking a split before anything is measured ({dm['sum']})", "כדאי לבדוק פיצול" in dm["sum"])
                click('[data-q411="scan-inj"] [data-q422="propose"]', 1000)
                idle(); pg.wait_for_timeout(500)
                v = P("view"); pr = v["prop"]
                n_exp = min(4, max(2, -(-int(lg["L"] * 1000) // 100000)))
                print(f"     {lg['id']}: proposal {pr and pr['he']} sites {pr and [(s['kind'], s['a'] and s['a']['tier']) for s in pr['sites']]}", flush=True)
                check(f"{lg['id']}: a split is proposed for the elongated target ('long', {pr and len(pr['sites'])} sites, expected {n_exp} by length {lg['L']:.1f} mm)",
                      pr and pr["triggered"] and "long" in pr["reasons"] and len(pr["sites"]) >= 2)
                ins = P("inside")
                check(f"{lg['id']}: every split site lies inside the muscle (own parity test: {ins})", ins and all(x["inside"] for x in ins))
                check("each split site has its own measured approach", pr and all(s["a"] for s in pr["sites"]))
                no_bone("split (elongated)")
                shot(pg, "2_proposal")
                # ---- accept / show / edit / add / reorder / remove / undo / ignore ----
                click('[data-q411="scan-inj"] [data-q422="accept"]', 1200)
                v = P("view"); dm = P("dom")
                n_acc = len([s for s in pr["sites"] if s["a"]])
                check(f"accept: the plan holds one injection per site ({len(v['inj'])} / {n_acc}), listed ({len(dm['inj'])}) and drawn in 3-D ({dm['drawn']} overlays)",
                      len(v["inj"]) == n_acc and len(dm["inj"]) == n_acc and dm["drawn"] == 2 * n_acc and v["st"] == "accepted")
                ids = [it["id"] for it in v["inj"]]
                click(f'[data-q411="scan-inj"] [data-q422-inj="{ids[1]}"] [data-q422-act="show"]', 1500)
                pg.evaluate("() => window.NMSKUltrasound.idle()"); pg.wait_for_timeout(800)
                cl = P("clip"); it1 = v["inj"][1]
                check("show injection 2: the working needle is that injection (tip and entry)", cl["tgt"] and max(abs(x - y) for x, y in zip(cl["tgt"], it1["tp"])) < 1e-6 and max(abs(x - y) for x, y in zip(cl["entry"], it1["a"]["ep"])) < 1e-6)
                check(f"show injection 2: the scan clip shows it (on {cl['on']}, plane {cl['plane']})", cl["on"] and cl["plane"] and abs(cl["plane"]["A"]) < 0.05 and abs(cl["plane"]["B"]) < 0.05)
                shot(pg, "3_injection2")
                click(f'[data-q411="scan-inj"] [data-q422-inj="{ids[0]}"] [data-q422-act="show"]', 1500)
                cl0 = P("clip")
                check("switch to injection 1: the needle follows", cl0["tgt"] and max(abs(x - y) for x, y in zip(cl0["tgt"], v["inj"][0]["tp"])) < 1e-6)
                h0 = P("hist", "commit")
                click(f'[data-q411="scan-inj"] [data-q422-inj="{ids[0]}"] [data-q422-act="edit"]', 600)
                tp = P("tapTip", lg["id"])
                idle(); pg.wait_for_timeout(500)
                v2 = P("view"); e1 = [it for it in v2["inj"] if it["id"] == ids[0]][0]
                check(f"edit: a tapped new tip replaces injection 1's tip and is measured again (tier {e1['a'] and e1['a']['tier']})",
                      e1["a"] and max(abs(x - y) for x, y in zip(e1["tp"], tp["p"])) < 1e-3 and e1["tp"] != v["inj"][0]["tp"])
                P("hist", "commit")
                click('[data-q411="scan-inj"] [data-q422="add-cur"]', 900)
                v3 = P("view")
                check(f"add: the path on show becomes a manual injection ({len(v3['inj'])})", len(v3["inj"]) == n_acc + 1 and v3["inj"][-1]["src"] == "manual" and v3["inj"][-1]["a"])
                P("hist", "commit")
                last = v3["inj"][-1]["id"]
                click(f'[data-q411="scan-inj"] [data-q422-inj="{last}"] [data-q422-act="up"]', 700)
                v4 = P("view")
                check("reorder: ↑ moves the injection one place earlier", [it["id"] for it in v4["inj"]][-2] == last)
                no_bone("the plan")
                P("hist", "commit")
                P("hist", "undo")
                v5 = P("view")
                check("undo: the reorder is taken back (page history)", [it["id"] for it in v5["inj"]] == [it["id"] for it in v3["inj"]])
                P("hist", "undo")
                v6 = P("view")
                check(f"undo again: the added injection goes ({len(v6['inj'])})", len(v6["inj"]) == n_acc)
                P("hist", "redo"); P("hist", "redo")
                v7 = P("view")
                check("redo twice: the plan comes back as it was", [it["id"] for it in v7["inj"]] == [it["id"] for it in v4["inj"]])
                dm = P("dom")
                check("the list and the 3-D marks follow the history", len(dm["inj"]) == len(v7["inj"]) and dm["drawn"] == 2 * len(v7["inj"]))
                click(f'[data-q411="scan-inj"] [data-q422-inj="{last}"] [data-q422-act="rm"]', 700)
                check("remove: the injection goes", len(P("view")["inj"]) == n_acc)
                click('[data-q411="scan-inj"] [data-q422="propose"]', 1000)
                idle()
                click('[data-q411="scan-inj"] [data-q422="ignore"]', 700)
                v8 = P("view"); dm = P("dom")
                check("ignore: the proposal is put away, the accepted plan kept", v8["st"] == "ignored" and len(v8["inj"]) == n_acc and "נדחתה" in dm["prop"])
                for sel in ['[data-q411="scan-inj"] [data-q422="propose"]', '[data-q411="scan-inj"] [data-q422="add-tap"]', '[data-q411="scan-inj"] [data-q422="add-cur"]',
                            f'[data-q411="scan-inj"] [data-q422-inj="{ids[0]}"] [data-q422-act="show"]', f'[data-q411="scan-inj"] [data-q422-inj="{ids[0]}"] [data-q422-act="rm"]']:
                    rr = pg.evaluate(REACH, sel)
                    check(f"reachable {sel}: {rr}", rr.get("found") and rr.get("inView") and rr.get("top"))
                shot(pg, "4_plan")
            # ---- the planning mode's card: the same plan, the same fallback ----
            pg.evaluate("() => window.NMSKModes.enter('inj')"); pg.wait_for_timeout(2500)
            pc = pg.evaluate("""async (id) => {
              const sleep = ms => new Promise(r => setTimeout(r, ms)), T = window.NMSKClinicalTool;
              const c = document.querySelector('.mc-pick .mc-close'); if (c) c.click(); await sleep(150);
              if (!T.target) { T.planPick(T.byId[id][0]); await sleep(300); const z = T.plan.zone; if (z && z.mps.length) T.useMotorPoint(z.mps[0]); await sleep(400); }
              const sp = document.querySelector('.mc-right [data-q422="split"]');
              const out = {split: !!sp && !sp.hidden, rows: document.querySelectorAll('.mc-right [data-q422-inj]').length, inj: T.q422View().inj.length};
              T.len = 5;
              const pb = Array.from(document.querySelectorAll('.mc-right button')).find(b => b.textContent === 'הצע נקודות כניסה');
              if (pb) pb.click();
              const t0 = Date.now(); await sleep(400); while (T.q422Init().busy && Date.now() - t0 < 300000) await sleep(250); await sleep(400);
              const fb = document.querySelector('.mc-right [data-q422="fb"]');
              out.fb = !!fb && !fb.hidden && fb.offsetParent !== null; out.appr = document.querySelectorAll('.mc-right [data-q422-appr]').length;
              T.len = 60; return out;
            }""", m)
            check(f"planning card: the same plan is listed there ({pc})", pc["split"] and pc["rows"] == pc["inj"])
            check("planning card: a suggestion with nothing valid (5 mm needle) shows the same fallback with approaches", pc["fb"] and pc["appr"] > 0)
            shot(pg, "5_planning")
            pg.evaluate("() => window.NMSKModes.exit()")
            b.close()
    except Exception as ex:   # noqa: BLE001
        check(f"run completed ({ex})", False)
    finally:
        srv.terminate()
    check(f"no page errors ({len(page_errors)})", not page_errors)
    for e in page_errors[:5]:
        print("     page error: " + e[:300])
    if not a.no_regress:   # the existing verifiers of the section this builds on (Q411) and of the injection clip (Q325), same page, same size
        here = Path(__file__).resolve().parents[1]
        for script, ok_line in (("q411/verify_scan_injection_q411.py", "Q411_SCAN_INJECTION_OK"), ("q325/verify_needle_clip_q325.py", "Q325_NEEDLECLIP_OK")):
            r = subprocess.run([sys.executable, str(here / script), str(d), "--size", a.size], capture_output=True, text=True, timeout=3600)
            lines = [ln for ln in (r.stdout or "").splitlines() if ln.startswith(ok_line.rsplit("_", 1)[0])]
            fails = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.startswith("  FAIL")]
            check(f"regression {script}: {lines[-1] if lines else 'no verdict line'}" + (f" ({fails[:3]})" if fails else ""), lines and lines[-1].strip() == ok_line)
    print()
    if errs:
        print(f"Q422_NEEDLE_FAIL {len(errs)}")
        return 1
    print("Q422_NEEDLE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
