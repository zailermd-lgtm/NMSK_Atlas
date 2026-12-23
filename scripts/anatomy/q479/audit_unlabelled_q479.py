#!/usr/bin/env python3
"""Q479 item 6: what the scan image's "Unlabelled soft tissue" is. The probe is seated over named muscles of every region (skin nearest the
muscle, two orientations); for every image pixel the tool gives to a `soft_unlabelled_*` filler, this asks the page's own meshes, with a
test that is independent of the tool's rasteriser (generalised winding number of the closed mesh at the pixel's 3-D point, |w| > 0.5):
is a NAMED solid there?  Also: the distance to the nearest named muscle's pixels in the same image.

    python3 scripts/anatomy/q479/audit_unlabelled_q479.py <build dir> [...] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_us_q479 import ARGS, serve  # noqa: E402

SITES = {
    "forearm": ["flexor_carpi_radialis", "flexor_digitorum_superficialis", "flexor_digitorum_profundus", "pronator_teres", "brachioradialis", "extensor_digitorum", "flexor_carpi_ulnaris", "supinator"],
    "arm": ["biceps_brachii", "brachialis", "triceps_brachii", "coracobrachialis"],
    "shoulder": ["deltoid", "supraspinatus", "infraspinatus", "subscapularis"],
    "hand": ["abductor_pollicis_brevis", "abductor_digiti_minimi_hand"],
    "thigh": ["rectus_femoris", "vastus_lateralis", "adductor_longus", "biceps_femoris", "semitendinosus", "sartorius"],
    "buttock": ["gluteus_maximus", "gluteus_medius"],
    "leg": ["tibialis_anterior", "soleus", "gastrocnemius", "fibularis_longus", "tibialis_posterior", "flexor_hallucis_longus"],
    "foot": ["abductor_hallucis", "flexor_digitorum_brevis"],
    "trunk": ["rectus_abdominis", "external_oblique", "erector_spinae", "latissimus_dorsi", "pectoralis_major", "iliocostalis", "longissimus", "quadratus_lumborum"],
    "neck": ["sternocleidomastoid", "trapezius", "splenius_capitis", "scalenus_anterior", "scalene_anterior", "anterior_scalene"],
}
JS = r"""() => { const U = window.NMSKUltrasound, g = U.geo(), v = U.views()[U.state().sel], f = v.fr, pl = f.plan, q = f.q440, u = f.pf.u, N = f.pf.N, O = f.O;
  const id = s => String(g.recs[s].id), cat = s => String(g.recs[s].cat), soft = s => /^soft_unlabelled_/.test(id(s));
  const X = k => { const x = pl.xo0 + (k % q.Wo + 0.5) * pl.px, y = pl.yo0 + (Math.floor(k / q.Wo) + 0.5) * pl.px; return [0, 1, 2].map(a => O[a] + u[a] * x - N[a] * y); };
  function wind(s, p) { let w = 0; const P = g.pos, I = g.idx;
    for (let t = g.tStart[s]; t < g.tStart[s + 1]; t++) { const a = 3 * I[3 * t], b = 3 * I[3 * t + 1], c = 3 * I[3 * t + 2];
      const ax = P[a] - p[0], ay = P[a + 1] - p[1], az = P[a + 2] - p[2], bx = P[b] - p[0], by = P[b + 1] - p[1], bz = P[b + 2] - p[2], cx = P[c] - p[0], cy = P[c + 1] - p[1], cz = P[c + 2] - p[2];
      const la = Math.hypot(ax, ay, az), lb = Math.hypot(bx, by, bz), lc = Math.hypot(cx, cy, cz);
      w += Math.atan2(ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx), la * lb * lc + (ax * bx + ay * by + az * bz) * lc + (bx * cx + by * cy + bz * cz) * la + (cx * ax + cy * ay + cz * az) * lb); }
    return w / (2 * Math.PI); }
  const din = (s, k) => { const d = Math.max(1, Math.round(0.7 / pl.px)); return [k, k - d, k + d, k - d * q.Wo, k + d * q.Wo].every(j => Math.abs(wind(s, X(j))) > 0.5); };   // at least 0.7 mm inside: not the rim pixel two rasterisations may differ on
  let deep = 0; const dh = {}; let body = 0, un = 0, mus = 0, fat = 0; const uk = [];
  for (let k = 0; k < q.os.length; k++) { const s = q.os[k]; if (f.sim.db[k] <= -150) continue; body++; if (s < 0) { fat++; continue; } if (soft(s)) { un++; uk.push(k); } else if (cat(s) === 'muscle') mus++; else if (/^fat_/.test(id(s))) fat++; }
  const step = Math.max(1, Math.floor(uk.length / 90)), hit = {}, dist = []; let tested = 0, named = 0, nm = 0;
  const M = []; for (let k = 0; k < q.os.length; k += 1) { const s = q.os[k]; if (s >= 0 && cat(s) === 'muscle') M.push(k); }
  for (let i = 0; i < uk.length; i += step) { const p = X(uk[i]); tested++; let got = null, gm = null;
    for (let s = 0; s < g.n; s++) { if (g.render[s] || g.skin[s] || cat(s) === 'fat') continue; const o = 6 * s; if (p[0] < g.bbox[o] || p[1] < g.bbox[o + 1] || p[2] < g.bbox[o + 2] || p[0] > g.bbox[o + 3] || p[1] > g.bbox[o + 4] || p[2] > g.bbox[o + 5]) continue;
      if (Math.abs(wind(s, p)) > 0.5) { got = id(s); if (cat(s) === 'muscle') gm = id(s); if (din(s, uk[i])) { dh[id(s)] = (dh[id(s)] || 0) + 1; } } }
    if (got) { named++; hit[got] = (hit[got] || 0) + 1; } if (gm) nm++;
    let b = 1e9; const x = uk[i] % q.Wo, y = Math.floor(uk[i] / q.Wo); for (let j = 0; j < M.length; j += 2) { const d = (M[j] % q.Wo - x) ** 2 + (Math.floor(M[j] / q.Wo) - y) ** 2; if (d < b) b = d; } dist.push(Math.sqrt(b) * pl.px); }
  dist.sort((a, b) => a - b);
  const lb = new Set((v.lbl || []).map(l => l.sid)), miss = q.list.filter(it => cat(it.sid) === 'muscle' && it.n >= 0.01 * body && !lb.has(it.sid)).map(it => id(it.sid) + ':' + (100 * it.n / body).toFixed(1));
  return {body, un, mus, fat, tested, named, nm, hit, deep: Object.values(dh).reduce((a, b) => a + b, 0), dh, gapNamed: (v.lbl || []).some(l => soft(l.sid)), missKey: U.q479 ? (U.q479().miss || []) : null, d50: dist[dist.length >> 1] || 0, d95: dist[Math.floor(dist.length * 0.95)] || 0, miss, nl: lb.size, over: dist.filter(d => d < 3).length / Math.max(1, dist.length)}; }"""


def open_page(pl, d, W=1400, H=800):
    srv, port = serve(d)
    b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
    pg = b.new_page(viewport={"width": W, "height": H})
    pg.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
    pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
    pg.wait_for_timeout(1500)
    pg.evaluate("el => el.click()", pg.query_selector('.mw-tile[data-mode="us"]')); pg.wait_for_timeout(2500)
    pg.evaluate("() => NMSKUltrasound.ready()")
    return srv, b, pg


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--json"); ap.add_argument("--sides", default="l"); ap.add_argument("--size", default="1400x800"); ap.add_argument("--labels", default="abbr"); a = ap.parse_args(); out = {}
    with sync_playwright() as pl:
        for d in a.dirs:
            d = Path(d).resolve(); srv, b, pg = open_page(pl, d, *(int(x) for x in a.size.split('x'))); E = pg.evaluate; rows = []
            E("(m) => { NMSKUltrasound.set({mode: 'sweep', n: 1, view: 'single', depthCm: 4}); NMSKUltrasound.q440.setLabels(m); }", a.labels)
            ids = set(E("() => NMSKUltrasound.geo().recs.map(r => String(r.id))"))
            for reg, L in SITES.items():
                for m in L:
                    for sd in a.sides:
                        sid = next((x for x in (f"{m}_{sd}", m) if x in ids), None)
                        if not sid:
                            continue
                        for rot in (0, 90):
                            E("([i, r]) => { NMSKUltrasound.q440.placeAt(i); NMSKUltrasound.set({rot: r}); }", [sid, rot]); E("() => NMSKUltrasound.idle()"); pg.wait_for_timeout(60)
                            r = E(JS); r.update(reg=reg, site=sid, rot=rot); rows.append(r)
            print(f"== {d.name}: {len(rows)} images\nregion    images  unlabelled%  muscle%  fat%  | of the unlabelled pixels: inside a named mesh  inside a named muscle | mm to nearest muscle p50/p95  <3mm%")
            for reg in SITES:
                R = [r for r in rows if r["reg"] == reg]
                if not R:
                    continue
                B = sum(r["body"] for r in R); t = max(1, sum(r["tested"] for r in R)); w = sum(r["un"] for r in R) or 1
                print(f"{reg:9s} {len(R):4d}   {100 * sum(r['un'] for r in R) / B:8.1f}  {100 * sum(r['mus'] for r in R) / B:8.1f} {100 * sum(r['fat'] for r in R) / B:6.1f}   | {100 * sum(r['named'] for r in R) / t:6.1f} %  {100 * sum(r['nm'] for r in R) / t:6.1f} % (n={t}) | {sum(r['d50'] * r['un'] for r in R) / w:.1f} / {sum(r['d95'] * r['un'] for r in R) / w:.1f}  {100 * sum(r['over'] * r['un'] for r in R) / w:.0f}")
            H = {}
            for r in rows:
                for k, n in r["hit"].items():
                    H[k] = H.get(k, 0) + n
            D = {}
            for r in rows:
                for k, n in r["dh"].items():
                    D[k] = D.get(k, 0) + n
            print(f"named solids >= 0.7 mm deep under 'unlabelled' pixels: {sum(D.values())} of {sum(r['tested'] for r in rows)} samples", D)
            print("named solids under 'unlabelled' pixels:", sorted(H.items(), key=lambda x: -x[1])[:25])
            mm = [(r["site"], r["rot"], x) for r in rows for x in r["miss"]]
            print(f"muscles >= 1 % of the image without a name on it: {len(mm)}", mm[:30], "\nworst images:", [(r["site"], r["rot"], round(100 * r["un"] / r["body"])) for r in sorted(rows, key=lambda r: -r["un"] / r["body"])[:10]], flush=True)
            out[d.name] = rows; b.close(); srv.terminate()
    if a.json:
        Path(a.json).write_text(json.dumps(out))


if __name__ == "__main__":
    main()
