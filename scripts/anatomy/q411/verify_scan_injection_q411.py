#!/usr/bin/env python3
"""Q411: the injection point and an automatic path INSIDE the scan mode (Base pages).

Owner, 2026-12-03: "in the scan mode I did not find the option to choose the injection point of a neuromuscular injection" and
"an automatic option: mark additional tissues that may be on the way, and the system offers an injection path".

Checked in headless Chromium (software rendering) on a built page that carries the current private add-ons, from a fresh load with
NO prior planning, as a user would (real clicks on the menu's own controls):

  * the scan mode's menu has the 'inj' group; opening it shows the section (target search, tissues on the way, path);
  * a muscle with documented motor points is found by the search and picked: its motor points are listed as chips, each with the
    point's own badge (title) and the rule-based tag when the badge says so;
  * a chip sets the TIP at that documented point (< 0.5 mm);
  * a tissue near the target is marked from the 'near the target' chips (measured list);
  * 'Suggest' lists candidates: for every listed candidate the clearance to the marked tissue is recomputed HERE, independently
    (own point-triangle code on the page's current mesh, the segment sampled every 0.05 mm), and is >= the stated figure minus
    the sampling bound; no listed candidate crosses the marked tissue (own segment-triangle test);
  * 'Best path -> show in scan': the top candidate is adopted, the clip row is shown and names the target, the scan plane holds
    the path (both ends within 0.05 mm of the plane, the Q325 check), the clip's tip ends at the target;
  * unmark: the list is measured again; it changes, or the reason it cannot change is stated (the mark dropped no candidate);
  * blocking: a marked tissue that holds the tip (e.g. the enclosing fascia) leaves no candidate, and says so (when there is one);
  * scenario B, a deep muscle: a tissue its best unmarked path crosses is marked through the search box -> the answer changes
    (candidates dropped and counted, or the axis moved), no listed candidate crosses it (recomputed here), and unmarking brings
    the first answer back;
  * the empty case: a needle too short to reach the skin says why and offers the longer needle;
  * every control of the section can be scrolled to and is not covered (elementFromPoint), at the given size;
  * no page errors.

    python3 scripts/anatomy/q411/verify_scan_injection_q411.py <build dir> [--size 1400x800] [--shots DIR]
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
MUSCLES = ["biceps_brachii_r", "gastrocnemius_r", "flexor_carpi_radialis_r", "biceps_brachii_l"]
DEEP = ["brachialis_r", "soleus_r", "flexor_digitorum_profundus_r", "tibialis_posterior_r", "supinator_r", "brachialis_l", "soleus_l"]


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


# independent geometry (not the tool's): closest point on a triangle (Ericson), segment / triangle intersection (Moller-Trumbore)
GEOM = r"""
window.__q411g = (function () {
  const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]], dot = (a, b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  function cp(p, a, b, c) {
    const ab = sub(b, a), ac = sub(c, a), ap = sub(p, a), d1 = dot(ab, ap), d2 = dot(ac, ap);
    if (d1 <= 0 && d2 <= 0) return a;
    const bp = sub(p, b), d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return b;
    const vc = d1*d4 - d3*d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1/(d1-d3); return [a[0]+ab[0]*v, a[1]+ab[1]*v, a[2]+ab[2]*v]; }
    const pc = sub(p, c), d5 = dot(ab, pc), d6 = dot(ac, pc); if (d6 >= 0 && d5 <= d6) return c;
    const vb = d5*d2 - d1*d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2/(d2-d6); return [a[0]+ac[0]*w, a[1]+ac[1]*w, a[2]+ac[2]*w]; }
    const va = d3*d6 - d5*d4; if (va <= 0 && (d4-d3) >= 0 && (d5-d6) >= 0) { const w = (d4-d3)/((d4-d3)+(d5-d6)); return [b[0]+(c[0]-b[0])*w, b[1]+(c[1]-b[1])*w, b[2]+(c[2]-b[2])*w]; }
    const den = 1/(va+vb+vc), v = vb*den, w = vc*den; return [a[0]+ab[0]*v+ac[0]*w, a[1]+ab[1]*v+ac[1]*w, a[2]+ab[2]*v+ac[2]*w];
  }
  function tri(g, f) { const I = g.idx, P = g.pos, q = k => [P[3*I[f+k]], P[3*I[f+k]+1], P[3*I[f+k]+2]]; return [q(0), q(1), q(2)]; }
  function crosses(g, A, B) {   // does segment A-B intersect any triangle (Moller-Trumbore, t in [0, 1])
    const d = sub(B, A);
    for (let f = 0; f < g.idx.length; f += 3) {
      const [a, b, c] = tri(g, f), e1 = sub(b, a), e2 = sub(c, a), p = cross(d, e2), det = dot(e1, p);
      if (Math.abs(det) < 1e-12) continue;
      const inv = 1/det, s = sub(A, a), u = dot(s, p)*inv; if (u < 0 || u > 1) continue;
      const q = cross(s, e1), v = dot(d, q)*inv; if (v < 0 || u+v > 1) continue;
      const t = dot(e2, q)*inv; if (t >= 0 && t <= 1) return true;
    }
    return false;
  }
  function segDist(g, A, B, step) {   // min over samples of the segment of the exact point-to-mesh distance (>= the true segment distance)
    const L = Math.hypot(...sub(B, A)), n = Math.max(1, Math.ceil(L / step)), tris = [];
    for (let f = 0; f < g.idx.length; f += 3) tris.push(tri(g, f));
    let best = Infinity;
    for (let k = 0; k <= n; k++) {
      const t = k/n, p = [A[0]+(B[0]-A[0])*t, A[1]+(B[1]-A[1])*t, A[2]+(B[2]-A[2])*t];
      for (const [a, b, c] of tris) { const q = cp(p, a, b, c), d = Math.hypot(p[0]-q[0], p[1]-q[1], p[2]-q[2]); if (d < best) best = d; }
    }
    return best;
  }
  return {crosses, segDist};
})();
"""

PROBE = r"""async ([muscles, phase]) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const T = window.NMSKClinicalTool, U = window.NMSKUltrasound, G = window.__q411g;
  const Q = s => document.querySelector(s), QA = s => Array.from(document.querySelectorAll(s));
  const dist = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1], a[2]-b[2]);
  const vis = e => !!e && e.offsetParent !== null && !e.hidden;
  const out = {};
  if (phase === 'pick') {
    const m = muscles.find(id => T.byId[id] && T.planMotorPoints(T.recs[T.byId[id][0]]).length > 0);
    if (!m) return {err: 'no test muscle with motor points on this page'};
    out.muscle = m; out.priorPlan = T.q411();
    const r = T.recs[T.byId[m][0]], inp = Q('[data-q411="target-q"]');
    inp.value = r.name; inp.dispatchEvent(new Event('input')); await sleep(150);
    out.resBtn = !!Q('[data-q411-target="' + m + '"]');
    return out;
  }
  if (phase === 'afterPick') {
    const s = T.q411();
    out.plan = s.plan; out.mps = s.mps; out.target = s.target;
    out.chips = QA('[data-q411-mp]').map(b => ({k: +b.dataset.q411Mp, title: b.title, text: b.textContent}));
    return out;
  }
  if (phase === 'afterChip') {
    const s = T.q411(); out.target = s.target; out.mp0 = s.mps[0];
    out.d = s.target && s.mps[0] ? dist(s.target.p, s.mps[0].pos) : null;
    out.badge = (Q('[data-q411="badge"]') || {}).textContent || '';
    out.near = QA('[data-q411="near"] button').map(b => ({id: b.dataset.q411Keep, text: b.textContent, kind: T.keepKind(T.byId[b.dataset.q411Keep][0])}));
    return out;
  }
  if (phase === 'measure') {   // independent re-measure of every listed candidate against the marked tissue(s)
    const s = T.q411(), sec = document.querySelectorAll('[data-q411-cand]').length;
    out.keep = s.keep; out.msg = s.sugg.msg; out.kx = s.sugg.kx; out.kAxis = s.sugg.kAxis; out.nListed = sec; out.nCands = s.sugg.n;
    const ks = s.keep.map(id => T.byId[id][0]), Tp = T.target.p;
    out.cands = s.listed.map(c => {
      const per = ks.map(i => { const g = T.geom(i); return {id: T.recs[i].id, d: G.segDist(g, c.E, Tp, 0.05), crosses: G.crosses(g, c.E, Tp)}; });
      return {E: c.E, L: c.L, minD: c.minD, kNear: c.kNear, per};
    });
    out.listedText = QA('[data-q411-cand]').map(e => e.textContent.slice(0, 200));
    return out;
  }
  if (phase === 'clip') {
    const st = U.needleClip.state(), row = Q('#us-root .us-clip'), tx = Q('#us-root .us-clip .us-clip-t');
    return {on: st.on, plane: st.plane, tip: st.tip, target: st.target, tgt: T.target ? T.target.p : null, entry: T.entry ? T.entry.p : null,
            offered: st.offered, rowVisible: vis(row), rowText: tx ? tx.textContent : '', pxIn: st.pxIn};
  }
  if (phase === 'tissues') {   // what the best listed candidate passes through (the tool's own crossings over every structure), with facts measured here
    const c = T.q411().listed[0]; if (!c) return {via: [], targetI: T.target.i};
    return {targetI: T.target.i, via: T.pathTissues(c.E, T.target.p).map(x => ({i: x.i, id: x.id, name: T.recs[x.i].name, kind: x.kind,
      fat: /(^|_)fat(_|$)|subcutane|adipose/.test(x.id) || T.recs[x.i].cat === 'fat', holdsTip: T.insideMesh(x.i, T.target.p)}))};
  }
  if (phase === 'state') return T.q411();
  return {err: 'phase?'};
}"""

REACH = r"""(sel) => {   // scroll the control into view inside its scrolling menu and check that it is the element under its centre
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
    a = ap.parse_args()
    d = Path(a.build_dir).resolve()
    W, H = (int(x) for x in a.size.split("x"))
    srv, port = serve(d)
    errs: list[str] = []
    page_errors: list[str] = []

    def check(label, cond):
        ok = bool(cond)
        print(("  OK   " if ok else "  FAIL ") + label)
        if not ok:
            errs.append(label)

    def shot(pg, tag):
        if a.shots:
            Path(a.shots).mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(Path(a.shots) / f"q411_{d.name}_{W}x{H}_{tag}.png"))

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            pg = b.new_page(viewport={"width": W, "height": H})
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
            html = sorted(d.glob("atlas_viewer*.html"))
            print(f"=== {d.name} @ {W}x{H} ===")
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
            P = lambda ph: pg.evaluate(PROBE, [MUSCLES, ph])

            def click(sel, wait=600):
                pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sel)
                pg.click(sel, timeout=30000)
                pg.wait_for_timeout(wait)

            grp = pg.query_selector('#us-menu details[data-g="inj"]')
            check("the scan menu has the injection group", grp)
            if not grp:
                raise RuntimeError("no injection group")
            s0 = P("state")
            check("fresh load: nothing planned before (no target, no entry, nothing marked)", not s0["target"] and not s0["entry"] and not s0["keep"])
            click('#us-menu details[data-g="inj"] > summary')
            check("the injection group opens", pg.evaluate("() => document.querySelector('#us-menu details[data-g=\"inj\"]').open"))
            check("the section is visible (target search shown)", pg.evaluate("() => { const e = document.querySelector('[data-q411=\"target-q\"]'); return !!e && e.offsetParent !== null; }"))
            r = P("pick")
            if r.get("err"):
                raise RuntimeError(r["err"])
            m = r["muscle"]
            check(f"the search finds {m}", r["resBtn"])
            click(f'[data-q411-target="{m}"]', 1500)
            r = P("afterPick")
            check(f"picked: the needle tool's plan is {m} ({r['plan']})", r["plan"] == m)
            check(f"its motor points are listed as chips ({len(r['chips'])} chips / {len(r['mps'])} documented points)", len(r["chips"]) == len(r["mps"]) > 0)
            check("each chip carries its point's own badge (title = the data's badge)",
                  all(c["title"] == (r["mps"][c["k"]]["badge"] or "") for c in r["chips"]))
            check("a rule-based point is tagged as such on its chip",
                  all(("מבוסס-כלל" in c["text"]) == (r["mps"][c["k"]]["badge"] or "").lower().startswith("rule-based") for c in r["chips"]))
            check("no target is set by picking the muscle alone (nothing placed for the user)", not r["target"])
            shot(pg, "1_pick")
            click('[data-q411-mp="0"]', 1200)
            r = P("afterChip")
            check(f"the chip sets the tip at the documented point ({r['d']} mm, kind {r['target'] and r['target']['kind']})", r["d"] is not None and r["d"] < 0.5)
            check("the chosen point's badge / source is shown", len(r["badge"]) > 20)
            check(f"tissues near the target are offered for marking ({len(r['near'])})", len(r["near"]) > 0)
            if not r["near"]:
                raise RuntimeError("nothing to mark")
            # 1) the unmarked suggestion; 2) mark a tissue the best unmarked path CROSSES (not the skin / fat / target, not one the tip
            #    lies in): the answer must change; else (none crossed) a nerve / tendon near the target from the 'near' chips
            click('[data-q411="suggest"]', 2500)
            ms0 = P("measure")
            tis = P("tissues")
            print(f"     unmarked: listed {ms0['nListed']} of {ms0['nCands']}; best path passes {[x['id'] + ':' + x['kind'] for x in tis['via']]}")
            check("unmarked: candidates are listed", ms0["nListed"] > 0)
            crossed = [x for x in tis["via"] if x["kind"] not in ("skin",) and not x["fat"] and not x["holdsTip"] and x["i"] != tis["targetI"]]
            via_search = bool(crossed)
            if crossed:
                mark = crossed[0]["id"]
                print(f"     marking {mark} ({crossed[0]['kind']}), crossed by the best unmarked path, through the search box")
                pg.fill('[data-q411="keep-q"]', crossed[0]["name"]); pg.wait_for_timeout(300)
                click(f'[data-q411-res="{mark}"]', 2500)
            else:
                pref = ["nerve", "tendon", "bursa", "ligament", "capsule", "artery", "vein"]   # a nerve or tendon first (the brief), never the enclosing fascia
                nr = sorted(r["near"], key=lambda x: pref.index(x["kind"]) if x["kind"] in pref else len(pref))[0]
                mark = nr["id"]
                print(f"     marking {mark} ({nr['kind']}) from the near chips: {nr['text']}")
                click(f'[data-q411="near"] button[data-q411-keep="{mark}"]', 900)
            s1 = P("state")
            check(f"{mark} is marked on the way", s1["keep"] == [mark])
            click('[data-q411="suggest"]', 2500)
            ms = P("measure")
            print(f"     marked: listed {ms['nListed']} of {ms['nCands']} candidates; dropped for crossing the mark: {ms['kx']}; axis {ms['kAxis']}; msg: {ms['msg'][:160]}")
            check("candidates are listed (or the reason is stated)", ms["nListed"] > 0 or ms["msg"])
            if via_search:
                top0 = tuple(round(v, 3) for v in ms0["cands"][0]["E"]) if ms0["cands"] else None
                top1 = tuple(round(v, 3) for v in ms["cands"][0]["E"]) if ms["cands"] else None
                check(f"marking a tissue the best path crossed changes the answer (dropped {ms['kx']['n'] if ms['kx'] else 0}, axis {ms['kAxis']}, top changed {top0 != top1})",
                      top0 != top1 and ((ms["kx"] or {}).get("n", 0) > 0 or ms["kAxis"] == "moved"))
                check("the dropped count is stated in the message", (ms["kx"] or {}).get("n", 0) == 0 or "were dropped" in (ms["msg"] or ""))
            for k, c in enumerate(ms["cands"][:ms["nListed"]]):
                for p in c["per"]:
                    stated = c["kNear"]["d"] if c["kNear"] and c["kNear"]["id"] == p["id"] else None
                    # sampled every 0.05 mm: the sampled minimum is at most 0.025 mm above the true segment distance
                    ok = (not p["crosses"]) and p["d"] > 0.75 and (stated is None and p["d"] > 40 - 0.03 or stated is not None and p["d"] >= stated - 1e-6 and p["d"] - stated <= 0.03)
                    check(f"candidate {k + 1}: does not cross {p['id']}; recomputed clearance {p['d']:.3f} mm vs stated {stated if stated is None else round(stated, 3)}", ok)
                check(f"candidate {k + 1}: overall clearance {c['minD']:.2f} <= the marked one", c["kNear"] is None or c["minD"] <= c["kNear"]["d"] + 1e-9)
            before = [tuple(round(v, 3) for v in c["E"]) for c in ms["cands"][:3]]
            shot(pg, "2_suggest")
            click('[data-q411="best"]', 1500)
            pg.evaluate("() => window.NMSKUltrasound.idle()")
            pg.wait_for_timeout(800)
            cl = P("clip")
            best_E = ms["cands"][0]["E"] if ms["cands"] else None
            check("Best path: the top candidate is the planned entry", best_E and cl["entry"] and max(abs(x - y) for x, y in zip(best_E, cl["entry"])) < 1e-6)
            check(f"Best path: the clip is on and its row shown ({cl['rowText']})", cl["on"] and cl["offered"] and cl["rowVisible"])
            check("the clip row names the target", " · " in cl["rowText"] and ("motor point" in cl["rowText"] or "innervation zone" in cl["rowText"]))
            pl_ = cl["plane"]
            check(f"the scan plane holds the path (ends {pl_} mm off the plane)", pl_ and abs(pl_["A"]) < 0.05 and abs(pl_["B"]) < 0.05)
            check("the clip's tip ends at the target", cl["tip"] and cl["tgt"] and max(abs(x - y) for x, y in zip(cl["tip"], cl["tgt"])) < 1e-6)
            check(f"the needle is in the image ({cl['pxIn']} px)", cl["pxIn"] > 20)
            shot(pg, "3_best")
            for sel in ['#us-root .us-clip button', '#us-root .us-clip button:last-of-type']:   # the clip row's first and last control, while it is on
                rr = pg.evaluate(REACH, sel)
                check(f"reachable {sel}: {rr}", rr.get("found") and rr.get("inView") and rr.get("top"))
            click(f'[data-q411="kept"] button[data-q411-keep="{mark}"]', 2500)
            ms2 = P("measure")
            after = [tuple(round(v, 3) for v in c["E"]) for c in ms2["cands"][:3]]
            check("unmark: nothing is marked any more", ms2["keep"] == [])
            dropped = (ms["kx"] or {}).get("n", 0)
            same_reason = dropped == 0 and ms["kAxis"] in (None, "same")
            check(f"unmark: the list is measured again and changes, or the reason it cannot is stated (dropped before: {dropped}, axis {ms['kAxis']}; changed: {before != after})",
                  before != after or same_reason)

            def mark_by_search(x):
                pg.fill('[data-q411="keep-q"]', x["name"]); pg.wait_for_timeout(300)
                click(f'[data-q411-res="{x["id"]}"]', 2500)

            def no_cross(msx, tag):
                for k, c in enumerate(msx["cands"]):
                    for p in c["per"]:
                        check(f"{tag} candidate {k + 1}: does not cross / touch {p['id']} (recomputed {p['d']:.3f} mm)", not p["crosses"] and p["d"] > 0.75)
            # the blocking case: a marked tissue the tip itself lies in (e.g. the muscle's enclosing fascia) -- every path crosses it
            encl = [x for x in tis["via"] if x["holdsTip"] and x["kind"] != "skin" and x["i"] != tis["targetI"]]
            if encl:
                mark_by_search(encl[0])
                click('[data-q411="suggest"]', 2500)
                bl = P("measure")
                shown = pg.evaluate("() => { const m = document.querySelector('[data-q411=\"msg\"]'); return {hidden: m.hidden, text: m.textContent, n: document.querySelectorAll('[data-q411-cand]').length}; }")
                check(f"blocked by a marked tissue that holds the tip ({encl[0]['id']}): no candidate, and the reason is stated ({shown['text'][:120]})",
                      shown["n"] == 0 and not shown["hidden"] and "הקצה עצמו נמצא" in shown["text"] and "the tip itself lies in" in (bl["msg"] or ""))
                click(f'[data-q411="kept"] button[data-q411-keep="{encl[0]["id"]}"]', 2500)
            else:
                print("     (no crossed tissue holds the tip here: blocking case not exercised on this muscle)")
            # scenario B: a DEEP muscle, whose best path crosses another tissue -- marking that tissue must change the answer
            rb = pg.evaluate(PROBE, [DEEP, "pick"])
            if rb.get("err"):
                check("scenario B: a deep muscle with motor points exists on this page", False)
            else:
                click(f'[data-q411-target="{rb["muscle"]}"]', 1500)
                click('[data-q411-mp="0"]', 1200)
                click('[data-q411="suggest"]', 2500)
                b0 = P("measure"); tb = P("tissues")
                print(f"     B {rb['muscle']}: best path passes {[x['id'] + ':' + x['kind'] for x in tb['via']]}")
                cr = [x for x in tb["via"] if x["kind"] != "skin" and not x["fat"] and not x["holdsTip"] and x["i"] != tb["targetI"]]
                check(f"scenario B: the best unmarked path into {rb['muscle']} crosses another tissue to mark ({[x['id'] for x in cr]})", cr)
                if cr:
                    mark_by_search(cr[0])
                    sB = P("state")
                    check(f"scenario B: {cr[0]['id']} marked through the search box", sB["keep"] == [cr[0]["id"]])
                    click('[data-q411="suggest"]', 2500)
                    b1 = P("measure")
                    t0 = tuple(round(v, 3) for v in b0["cands"][0]["E"]) if b0["cands"] else None
                    t1 = tuple(round(v, 3) for v in b1["cands"][0]["E"]) if b1["cands"] else None
                    nd = (b1["kx"] or {}).get("n", 0)
                    print(f"     B marked {cr[0]['id']}: dropped {nd}, axis {b1['kAxis']}, listed {b1['nListed']}; msg {b1['msg'][:140]}")
                    check(f"scenario B: marking it changes the answer (top changed {t0 != t1}, dropped {nd}, axis {b1['kAxis']})", t0 != t1 and (nd > 0 or b1["kAxis"] == "moved"))
                    check("scenario B: the dropped count is stated", nd == 0 or "were dropped" in (b1["msg"] or ""))
                    check("scenario B: a path is still offered, or the reason is stated", b1["nListed"] > 0 or b1["msg"])
                    no_cross(b1, "scenario B")
                    shot(pg, "2b_marked")
                    click(f'[data-q411="kept"] button[data-q411-keep="{cr[0]["id"]}"]', 2500)
                    b2 = P("measure")
                    t2 = tuple(round(v, 3) for v in b2["cands"][0]["E"]) if b2["cands"] else None
                    check(f"scenario B: unmarked, the first answer comes back ({t2 == t0})", t2 == t0)
            # the empty case: a needle that cannot reach the skin
            pg.evaluate("() => { window.NMSKClinicalTool.len = 5; }")
            click('[data-q411="suggest"]', 2500)
            em = pg.evaluate("() => ({msg: (document.querySelector('[data-q411=\"msg\"]') || {}).textContent || '', msgShown: !document.querySelector('[data-q411=\"msg\"]').hidden, longer: !document.querySelector('[data-q411=\"longer\"]').hidden, longerText: document.querySelector('[data-q411=\"longer\"]').textContent, n: document.querySelectorAll('[data-q411-cand]').length})")
            check(f"empty case: no candidate, the reason is said ({em['msg'][:90]})", em["n"] == 0 and em["msgShown"] and len(em["msg"]) > 10)
            check(f"empty case: the longer needle is offered ({em['longerText']})", em["longer"])
            click('[data-q411="longer"]', 2500)
            em2 = pg.evaluate("() => ({n: document.querySelectorAll('[data-q411-cand]').length, len: window.NMSKClinicalTool.len})")
            check(f"the longer needle ({em2['len']} mm) gives candidates again ({em2['n']})", em2["n"] > 0)
            pg.evaluate("() => { window.NMSKClinicalTool.len = 60; }")
            # every control can be reached (scrolled to, not covered)
            sels = ['[data-q411="target-q"]', '[data-q411-mp="0"]', '[data-q411="keep-q"]', '[data-q411="keep-tap"]', '[data-q411="best"]', '[data-q411="suggest"]', '[data-q411="free"]',
                    ]
            for sel in sels:
                rr = pg.evaluate(REACH, sel)
                check(f"reachable {sel}: {rr}", rr.get("found") and rr.get("inView") and rr.get("top"))
            shot(pg, "4_end")
            # the planning mode's step card: the same marked set, the same automatic suggestion ("one feature, not two")
            pg.evaluate("() => window.NMSKModes.enter('inj')"); pg.wait_for_timeout(2500)
            ic = pg.evaluate("""async (id) => {
              const sleep = ms => new Promise(r => setTimeout(r, ms)), T = window.NMSKClinicalTool;
              const c = document.querySelector('.mc-pick .mc-close'); if (c) c.click(); await sleep(150);
              if (!T.target) { T.planPick(T.byId[id][0]); await sleep(300); }
              const z = T.plan.zone; if (z && z.mps.length && !T.target) { T.useMotorPoint(z.mps[0]); }
              await sleep(600);
              const w = document.querySelector('.mc-right [data-q411="keep"]'), near = document.querySelector('.mc-right [data-q411="near"] button');
              const out = {card: !!w && w.offsetParent !== null, near: near ? near.dataset.q411Keep : null};
              if (near) { near.click(); await sleep(400); }
              out.keep = T.q411().keep;
              const pb = Array.from(document.querySelectorAll('.mc-right button')).find(b => b.textContent === 'הצע נקודות כניסה');
              if (pb) { pb.click(); await sleep(2500); }
              out.kx = T.sugg.kx || null; out.kept = Array.from(document.querySelectorAll('.mc-right [data-q411="kept"] button')).map(b => b.dataset.q411Keep);
              out.tag = Array.from(document.querySelectorAll('.mc-left .mc-drow')).some(r => r.textContent.indexOf('מסומן') >= 0);
              out.inR = T.corr.items.some(it => it.keep);
              T.keepClear(); await sleep(300); out.after = T.q411().keep;
              return out;
            }""", MUSCLES[0] if MUSCLES[0] in pg.evaluate("() => Object.keys(window.NMSKClinicalTool.byId)") else MUSCLES[1])
            check(f"planning card: the 'tissues on the way' row is shown with a target ({ic})", ic["card"])
            check("planning card: a near chip marks the tissue (same set as the scan section)", ic["near"] and ic["keep"] == [ic["near"]] and ic["kept"] == [ic["near"]])
            check("planning card: 'הצע נקודות כניסה' honours the marked set (counted drops)", ic["kx"] is not None)
            check("planning card: the distance list tags the marked tissue when it is within R", ic["tag"] == ic["inR"])
            check("planning card: clear empties the set", ic["after"] == [])
            pg.evaluate("() => window.NMSKModes.exit()")
            b.close()
    except Exception as ex:   # noqa: BLE001
        check(f"run completed ({ex})", False)
    finally:
        srv.terminate()
    check(f"no page errors ({len(page_errors)})", not page_errors)
    for e in page_errors[:5]:
        print("     page error: " + e[:300])
    print()
    if errs:
        print(f"Q411_SCAN_INJECTION_FAIL {len(errs)}")
        return 1
    print("Q411_SCAN_INJECTION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
