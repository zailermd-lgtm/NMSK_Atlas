#!/usr/bin/env python3
"""Q472: every structure in every scan-image module, and the ITB on MRI (owner: "I cannot find the ITB in the MRI imaging mode.
Check that ALL tissues exist in each of the modules").

One browser run per Base page at 1400x800, on the page's own imaging tool (window.NMSKImaging), the 3-D X-ray / CT / MRI render
style's tissue reference (window.NMSKTissue) and the ultrasound tool's tissue table:

  1. class coverage, per module: every structure with geometry maps to a tissue class by a rule of the imaging table
     (CT, MR and ultrasound share that classification -- the ultrasound tool reuses the imaging geometry package); the 3-D
     render style (X-ray / CT / MRI on the model) classifies every structure identically; every class has a CT number, MR
     relaxation pools and an ultrasound row. Unmapped = falls to the fallback; allowed only if listed with a reason in
     scripts/anatomy/q472/accepted_unmapped_q472.json.
  2. the ITB: mapped to the fibrous class and FILLED (not a sheet); on the MR T1 axial view through the mid-thigh it has pixels of
     its own (sid) with fat beside it and no air beside it, also when the view is zoomed to 150 mm (the Q472 border-leak fix),
     and on the default coronal view; on CT its pixels read the class value (fibrous ~70 HU) against fat.
  3. the ACL (stored as a doubled mesh): has pixels in the slice through its centre vertex (the Q472 duplicate-triangle fix).
  4. the table's CT/MR sheet thickness equals the ultrasound table's sheet_thickness (one source of numbers).

    python3 scripts/anatomy/q472/verify_tissue_coverage_q472.py BUILD/viewer_zan_atlas BUILD/viewer_base_female [--out DIR]
Prints OK / FAIL lines and Q472_COVERAGE_OK when every check passes on every page.
"""
from __future__ import annotations
import argparse, json, socket, subprocess, sys, time
from pathlib import Path

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
HERE = Path(__file__).resolve().parent
KEY = {"viewer_zan_atlas": "base_m", "viewer_base_female": "base_f"}

PROBE_JS = r"""
async (exc) => {
  const I = window.NMSKImaging, L = window.NMSKImagingLib; await I.ready();
  const g = I.geo(), C = I.C(), T = I.table(), out = {};
  const has = i => g.vStart[i + 1] > g.vStart[i];
  // 1. class coverage (CT / MR / ultrasound share geo.cls)
  const unm = [];
  for (let i = 0; i < g.n; i++) { if (!has(i)) continue; const c = L.classify(C, g.recs[i]); if (c.rule < 0) unm.push(g.recs[i].id); }
  out.unmapped = unm; out.unmapped_open = unm.filter(id => exc.indexOf(id) < 0); out.n = g.n; out.with_geometry = Array.from({length: g.n}, (_, i) => i).filter(has).length;
  // 3-D render style (X-ray / CT / MRI on the model)
  try { await NMSKTissue.load(); } catch (e) { out.tissue_err = String(e); }
  let mism = []; if (window.NMSKTissue && NMSKTissue.ready()) for (let i = 0; i < g.n; i++) { if (!has(i)) continue; const r = g.recs[i], a = NMSKTissue.classOf(r.cat, r.id, r.name, r.vt), b = T.classes[g.cls[i]].key; if (a !== b) mism.push([r.id, a, b]); }
  out.xray_mismatch = mism.slice(0, 20); out.xray_mismatch_n = mism.length; out.xray_ready = !!(window.NMSKTissue && NMSKTissue.ready());
  // ultrasound table: a row for every class
  let us = null; try { const e = document.getElementById("nmsk-ultrasound-tissues"); us = e ? JSON.parse(e.textContent) : null; } catch (e) { us = null; }
  out.us_table = !!us; out.class_gaps = T.classes.filter(c => !(typeof c.ct.hu === "number" && c.mri && c.mri.pools && c.mri.pools.length && us && us.classes[c.key] && us.classes[c.key].z != null)).map(c => c.key);
  out.sheet_same_as_us = !!(us && JSON.stringify(us.sheet_thickness.rules) === JSON.stringify(T.mapping_rules.sheet_thickness && T.mapping_rules.sheet_thickness.rules) && us.sheet_thickness.default_mm === T.mapping_rules.sheet_thickness.default_mm);
  // 2. the ITB
  const itb = []; for (let i = 0; i < g.n; i++) if (/iliotib/.test(g.recs[i].id) && has(i)) itb.push(i);
  out.itb = itb.map(i => ({i, id: g.recs[i].id, cls: T.classes[g.cls[i]].key, render: g.render[i]}));
  const k = itb.filter(i => g.recs[i].id.endsWith("_r"))[0]; if (k == null) return out;
  const y0 = g.bbox[6 * k + 1], y1 = g.bbox[6 * k + 4], ym = y0 + 0.45 * (y1 - y0); let best = 1e9, P = null;
  for (let v = g.vStart[k]; v < g.vStart[k + 1]; v++) { const d = Math.abs(g.pos[3 * v + 1] - ym); if (d < best) { best = d; P = [g.pos[3 * v], g.pos[3 * v + 1] + 0.3, g.pos[3 * v + 2]]; } }
  out.P = P;
  // 3. the ACL (doubled mesh)
  const acl = []; for (let i = 0; i < g.n; i++) if (/^anterior_cruciate_ligament_[lr]$/.test(g.recs[i].id) && has(i)) acl.push(i);
  out.acl = [];
  for (const a of acl) {
    // the plane through the mesh vertex nearest its centroid (the audit's plane; at mid-notch levels the ACL is still painted over by
    // the articular-cartilage mesh's fill -- an open item, see the Q472 hand-back)
    const m = [0, 0, 0], nv = g.vStart[a + 1] - g.vStart[a]; for (let v = g.vStart[a]; v < g.vStart[a + 1]; v++) for (let q = 0; q < 3; q++) m[q] += g.pos[3 * v + q] / nv;
    let bd = 1e30, c = null; for (let v = g.vStart[a]; v < g.vStart[a + 1]; v++) { const d = (g.pos[3 * v] - m[0]) ** 2 + (g.pos[3 * v + 1] - m[1]) ** 2 + (g.pos[3 * v + 2] - m[2]) ** 2; if (d < bd) { bd = d; c = [g.pos[3 * v], g.pos[3 * v + 1] + 0.05, g.pos[3 * v + 2]]; } }
    const r = await I.sliceNow({O: c, n: [0, 1, 0], W: 128, fov: 80});
    let px = 0; for (const s of r.sid) if (s === a) px++; out.acl.push({id: g.recs[a].id, px});
  }
  return out;
}"""

VIEW_JS = r"""
(a) => { const [key, k] = a, I = window.NMSKImaging, v = I.views()[key], T = I.table();
  if (!v || !v.sid || !v.labels.length) return {err: "no view " + key};
  const W = v.W, H = v.H, lab = v.labels[v.mid], sid = v.sid, val = v.val, own = [], nb = {}; let sOwn = 0, sFat = 0, nFat = 0;
  for (let p = 0; p < W * H; p++) if (sid[p] === k) own.push(p);
  const ownS = new Set(own);
  for (const p of own) { sOwn += val[p]; const x = p % W, y = (p - x) / W;
    for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) { const xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue; const q = yy * W + xx; if (ownS.has(q)) continue; const c = T.classes[lab[q]].key; nb[c] = (nb[c] || 0) + 1; if (c === "fat") { sFat += val[q]; nFat++; } } }
  return {px: own.length, nb, mean_itb: own.length ? sOwn / own.length : null, mean_fat_beside: nFat ? sFat / nFat : null, W, fov: +(v.px * W).toFixed(1), name: own.length ? (I.geo().names[k]) : null};
}"""


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pages", nargs="+"); ap.add_argument("--out", default=None); a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    exc_doc = json.loads((HERE / "accepted_unmapped_q472.json").read_text())
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
    fails: list[str] = []; dump = {}

    def check(page, label, cond, extra=""):
        ok = bool(cond); print(("  OK   " if ok else "  FAIL ") + label + (("  " + extra) if extra else ""), flush=True)
        if not ok: fails.append(f"{page}: {label}")

    for pdir in a.pages:
        d = Path(pdir).resolve(); key = KEY.get(d.name, d.name)
        exc = [e["id"] for e in exc_doc["exceptions"] if key in e["pages"]]
        srv, port = serve(d); errs: list[str] = []
        print(f"=== {d.name} ({key}) @ 1400x800 ===", flush=True)
        try:
            with sync_playwright() as pl:
                b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
                ctx = b.new_context(viewport={"width": 1400, "height": 800})
                ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
                pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
                html = sorted(d.glob("atlas_viewer*.html"))
                pg.goto(f"http://127.0.0.1:{port}/{html[0].name}#mode=anat", wait_until="load", timeout=240000)   # anatomy mode: the mode chooser does not cover the screenshots
                pg.wait_for_function("window.NMSKImaging && window.NMSKUltrasound && window.__poseApi && window.__poseApi.ready()", timeout=240000)
                r = pg.evaluate(PROBE_JS, exc); dump[key] = {"probe": r}
                check(key, f"CT/MR/US: every structure with geometry maps to a class ({r['with_geometry']} structures; unmapped {len(r['unmapped'])}, of which accepted exceptions {len(r['unmapped']) - len(r['unmapped_open'])})", not r["unmapped_open"], str(r["unmapped_open"][:8]))
                check(key, f"X-ray/CT/MRI 3-D style classifies every structure as the scan tools do (mismatches {r['xray_mismatch_n']})", r["xray_ready"] and r["xray_mismatch_n"] == 0, str(r["xray_mismatch"][:4]))
                check(key, "every tissue class has a CT number, MR pools and an ultrasound row", r["us_table"] and not r["class_gaps"], str(r["class_gaps"]))
                check(key, "CT/MR sheet thickness = the ultrasound table's sheet_thickness", r["sheet_same_as_us"])
                check(key, "ITB: both sides mapped to tendon_ligament and FILLED (not a sheet)", len(r["itb"]) == 2 and all(x["cls"] == "tendon_ligament" and x["render"] == 0 for x in r["itb"]), json.dumps(r["itb"]))
                check(key, "ACL (doubled mesh, 0 px at every slice before): pixels in the slice through its centre vertex", r["acl"] and all(x["px"] > 0 for x in r["acl"]), json.dumps(r["acl"]))
                kr = [x["i"] for x in r["itb"] if x["id"].endswith("_r")][0]
                E = pg.evaluate
                E("() => window.NMSKImaging.open()"); pg.wait_for_timeout(1500)
                E("(P) => window.NMSKImaging.set({layout: 'mpr', modality: 'mri', P: P})", r["P"]); E("() => window.NMSKImaging.set({seq: 't1_se'})")
                E("() => window.NMSKImaging.idle()"); pg.wait_for_timeout(800); E("() => window.NMSKImaging.idle()")
                ax = E(VIEW_JS, ["ax", kr]); co = E(VIEW_JS, ["co", kr]); dump[key]["mr_ax"] = ax; dump[key]["mr_co"] = co
                check(key, f"MR T1 axial mid-thigh (FOV {ax.get('fov')} mm): ITB has {ax.get('px')} px of its own, readout name '{ax.get('name')}'", ax.get("px", 0) >= 3)
                check(key, "  ... fat beside it, no air beside it, darker than the fat", ax.get("nb", {}).get("fat", 0) > 0 and ax.get("nb", {}).get("air", 0) == 0 and ax.get("mean_itb") is not None and ax.get("mean_fat_beside") is not None and ax["mean_itb"] < 0.5 * ax["mean_fat_beside"],
                      f"neighbours {ax.get('nb')} signal itb {ax.get('mean_itb')} fat {ax.get('mean_fat_beside')}")
                check(key, f"MR T1 coronal (FOV {co.get('fov')} mm): ITB has {co.get('px')} px", co.get("px", 0) >= 10)
                try:
                    pg.locator("#img-root").screenshot(path=str(Path(a.out) / f"q472_{key}_mr.png")) if a.out else None
                except Exception as e:  # noqa: BLE001
                    dump[key]["shot_err"] = str(e)
                E("() => window.NMSKImaging.set({fov: {cut: 150, ax: 150, co: 150, sa: 150}})"); E("() => window.NMSKImaging.idle()"); pg.wait_for_timeout(800); E("() => window.NMSKImaging.idle()")
                z = E(VIEW_JS, ["ax", kr]); dump[key]["mr_ax_zoom"] = z
                check(key, f"MR T1 axial ZOOMED (FOV {z.get('fov')} mm, border inside the body): ITB {z.get('px')} px, fat beside it, no air", z.get("px", 0) >= 3 and z.get("nb", {}).get("fat", 0) > 0 and z.get("nb", {}).get("air", 0) == 0, f"neighbours {z.get('nb')}")
                if a.out:
                    try: pg.locator("#img-root").screenshot(path=str(Path(a.out) / f"q472_{key}_mr_zoom.png"))
                    except Exception as e: dump[key]["shot_err2"] = str(e)  # noqa: E701
                E("() => window.NMSKImaging.set({modality: 'ct'})"); E("() => window.NMSKImaging.idle()"); pg.wait_for_timeout(500)
                c = E(VIEW_JS, ["ax", kr]); dump[key]["ct_ax_zoom"] = c
                check(key, "CT: ITB pixels read the fibrous class value, well above the fat beside it", c.get("px", 0) >= 3 and c["mean_itb"] > 20 and c["mean_fat_beside"] < -40, f"HU itb {c.get('mean_itb')} fat {c.get('mean_fat_beside')}")
                E("() => window.NMSKImaging.close()")
                check(key, "no page errors", not errs, str(errs[:3]))
                b.close()
        finally:
            srv.terminate()
    if a.out:
        (Path(a.out) / "q472_coverage.json").write_text(json.dumps(dump, indent=1))
    if fails:
        print("Q472_COVERAGE_FAIL", len(fails)); [print("  -", f) for f in fails]; return 1
    print("Q472_COVERAGE_OK"); return 0


if __name__ == "__main__":
    sys.exit(main())
