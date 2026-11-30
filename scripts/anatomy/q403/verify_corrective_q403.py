#!/usr/bin/env python3
"""Q403 verifier: the axillary pose-space correctives on the page (Base · Male / Base · Female).

    python3 scripts/anatomy/q403/verify_corrective_q403.py --page-dir DIR [--rig RIG.json] [--timing-only]

On a copy of the (regenerated) page, in headless Chromium:
  1. the page's rig carries one corrective per shoulder (src shoulder_l / shoulder_r) and its corrective block decodes;
  2. both shoulders at flexion 120 (the census state sh_flex), abduction 120 (sh_abd) and the arm / elbow state: the posed
     vertices of the structures the correctives move (the 16 with the largest offsets, by id) equal the numpy port
     (pose_replica_q384 with the rig's correctives, fk.py cor_*) within 0.05 mm, and the correctives do move them (> 1 mm);
  3. back at rest every one of those structures is its rest geometry exactly;
  4. no posed vertex is non-finite;
  5. slider step time (stats().ms) while the right shoulder's flexion is dragged 60 -> 120 deg: reported (median, max).
Prints Q403_CORRECTIVE_OK / Q403_CORRECTIVE_FAIL (--timing-only: Q403_TIMING with the numbers, no verdict on 1-4)."""
from __future__ import annotations

import argparse, base64, json, sys, tempfile, shutil, zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in ("q338", "q384", "q241", "q394"):
    sys.path.insert(0, str(HERE.parent / _p))
import pagehook_q338 as PH  # noqa: E402
import verify_pose_q384 as VP  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402
import fk as FK  # noqa: E402

STATES = {"sh_flex": {"shoulder_l": {"flex": 120}, "shoulder_r": {"flex": 120}},
          "sh_abd": {"shoulder_l": {"abd": 120}, "shoulder_r": {"abd": 120}},
          "arm_elbow": {"shoulder_r": {"abd": 90, "flex": 30}, "elbow_r": {"flex": 120}, "elbow_l": {"flex": 120}}}
TOL = 0.05
NPICK = 16


def live(pg, i):
    s = pg.evaluate("(i) => window.__q384.b64(i)", i)
    return None if s is None else np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(np.float64)


def rest(pg, i):
    s = pg.evaluate("""(i) => { const a = window.__poseRestPos(i); if (!a) return null; const u = new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
        let s = ''; for (let k = 0; k < u.length; k += 0x8000) s += String.fromCharCode.apply(null, u.subarray(k, k + 0x8000)); return btoa(s); }""", i)
    return None if s is None else np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(np.float64)


def set_pose(pg, st):
    pg.evaluate("() => window.__poseApi.reset()")
    for jid, d in st.items():
        for k, v in d.items():
            pg.evaluate("(a) => window.__poseApi.set(a[0], a[1], a[2])", [jid, k, v])
    pg.wait_for_timeout(900)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--timing-only", action="store_true")
    a = ap.parse_args(argv)
    d = Path(a.page_dir).resolve()
    import make_pose_rig as MK
    import model as MD
    key = MK.DIRKEY[d.name]
    rigp = Path(a.rig) if a.rig else REPO / f"data/anatomy/pose_rig_{key}.json"
    from playwright.sync_api import sync_playwright
    tmp = Path(tempfile.mkdtemp(prefix="q403v_"))
    fails, errs = [], []
    try:
        copy = PH.test_copy(d, tmp / d.name)
        with sync_playwright() as pl:
            srv, b, pg = PH.open_page(pl, copy, w=1400, h=900, errs=errs)
            try:
                VP.open_pose(pg, panel=False)
                # 5. timing first (nothing else queued)
                ms = pg.evaluate("""async () => { const P = window.__poseApi, out = [], raf = () => new Promise(r => requestAnimationFrame(() => r()));
                    P.reset(); await raf(); await raf();
                    for (let v = 60; v <= 120; v += 4){ P.set('shoulder_r', 'flex', v); await raf(); await raf(); out.push(P.stats().ms); }
                    P.reset(); await raf(); await raf(); return out; }""")
                ms = sorted(ms)
                print(f"  slider step (right shoulder flexion 60-120, {len(ms)} steps): median {ms[len(ms) // 2]:.1f} ms, max {ms[-1]:.1f} ms", flush=True)
                if a.timing_only:
                    print(f"Q403_TIMING {d.name}: median {ms[len(ms) // 2]:.1f} ms, max {ms[-1]:.1f} ms")
                    return 0
                rig = pg.evaluate("() => { const r = window.__poseApi.rig(); return {c: (r.correctives || []).concat(r.correctives_1d || []).map(c => [c.id, c.src, c.ent.length])}; }")
                print(f"  1. correctives on the page: {rig['c']}", flush=True)
                if not {"shoulder_l", "shoulder_r"} <= {c[1] for c in rig["c"]}:      # Q404: more joints may carry correctives too
                    fails.append("1 correctives missing")
                os = __import__("os"); os.environ["Q241_SRC_" + key] = str(d)
                S = MD.Model(key).S
                r0, b0 = PR.load_rig(rigp)
                W = PR.decode_all(r0, b0, S); blend = PR.blend_of(r0)
                src = json.loads(rigp.read_text(encoding="utf-8"))
                dec = FK.cor_decode(r0, zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
                mag = {si: max(float(np.abs(D).max()) for _, _, _, D in L) for si, L in dec.items()}
                pick = sorted(mag, key=lambda s: (-mag[s], s))[:NPICK]
                RP = {si: rest(pg, si) for si in pick}            # the page's own rest geometry (skin welded at load time)
                for si in pick:
                    S[si] = dict(S[si], v=RP[si])
                W = PR.decode_all(r0, b0, S)
                worst, moved, nonfin = 0.0, 0.0, 0
                for sn, st in STATES.items():
                    set_pose(pg, st)
                    M = PR.fk(r0, st)
                    Mn = PR.Ms(list(M))          # the same pose without correctives
                    P1 = PR.posed(S, W, M, set(pick), blend); P0 = PR.posed(S, W, Mn, set(pick), blend)
                    e = m_ = 0.0
                    for si in pick:
                        L = live(pg, si)
                        if L is None:
                            continue
                        nonfin += int((~np.isfinite(L)).sum())
                        e = max(e, float(np.abs(L - P1[si]).max())); m_ = max(m_, float(np.linalg.norm(P1[si] - P0[si], axis=1).max()))
                    worst = max(worst, e); moved = max(moved, m_)
                    print(f"  2. {sn}: page vs numpy port (with correctives) max {e:.4f} mm over {len(pick)} structures; corrective moves them up to {m_:.1f} mm", flush=True)
                if worst > TOL:
                    fails.append(f"2 page != port ({worst:.3f} mm)")
                if moved < 1.0:
                    fails.append("2 correctives do not move anything")
                pg.evaluate("() => window.__poseApi.reset()"); pg.wait_for_timeout(900)
                rest_bad = 0
                for si in pick:
                    L = live(pg, si)
                    if L is not None and not np.array_equal(L, RP[si]):
                        rest_bad += 1
                print(f"  3. rest: {len(pick) - rest_bad} of {len(pick)} structures exactly at their rest geometry", flush=True)
                if rest_bad:
                    fails.append(f"3 rest differs ({rest_bad})")
                print(f"  4. non-finite posed vertices: {nonfin}", flush=True)
                if nonfin:
                    fails.append("4 non-finite")
            finally:
                b.close(); srv.terminate()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if errs:
        print("  page errors:", errs[:3])
    print(("Q403_CORRECTIVE_OK" if not fails else "Q403_CORRECTIVE_FAIL") + f" {d.name}" + (f": {fails}" if fails else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
