#!/usr/bin/env python3
"""Q552: the measured numbers in a Base page's build badges (rec.procedural_badge, rec.geom_src), taken from the page's own meshes at every
build. The texts were written once by the round that made each mesh; later rounds moved meshes and left the numbers behind (the brachial
plexus cords printed 0.2562 cm3 for a mesh of 0.1711 cm3).

  PRESENT-TENSE numbers are replaced: cord volume and end-to-end span, rule-based tube length and volume, fat / soft-tissue class volume (badge
  and geom_src), closed vessel volume. "This page" and "this mesh" are what these sentences are about.
  RECORDS of a build step ("volume A -> B cm3", "after the fit", "after the registration scale", a share of her CT breast) stay as written;
  one sentence with the present volume is added after them.

A number is touched only where it is more than TOL off the mesh. A volume is only given where the signed volume means something: the surface is
closed up to pinholes (|sum of the area vectors| x half the box diagonal / 3, the most an opening can change it, <= LEAK of the volume) and no
separate piece is wound the other way round (<= 1 % of the volume); the rest are counted as "not measurable" and keep their text. Tube length = the line through the ring centres (tubes are made of 10-point rings plus two cap centres).
Idempotent; only the manifest literal is rewritten; geometry is read, never written.

    python3 scripts/zanatomy/patch_manifest_measured_q552.py <page_dir>... [--check] [-v]"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/anatomy/q340")); sys.path.insert(0, str(REPO / "scripts/zanatomy"))
from conform_palm_q340 import dec, read_page, stem_of  # noqa: E402
from patch_manifest_relabel_q362 import KEY, LIT, ser  # noqa: E402

TOL = 0.01          # rule-based: 1 %, above the rounding of the texts and the mesh quantisation
LEAK = 0.002        # rule-based
RING = 10           # points per ring of the rule-based tubes
N = r"(\d+(?:\.\d+)?)"
CORD = re.compile(rf"(Volume on this page ){N}( cm3, end-to-end span ){N}( mm)")
TUBE = re.compile(rf"(\bLength ){N}( mm, (?:cross-sectional area [\d.]+ mm2, )?volume ){N}( cm3 \(closed mesh\))")
REPLACE = {"class": re.compile(rf"(Volume ){N}( cm3 \(voxels)"), "vessel": re.compile(rf"(closed surface, volume ){N}( cm3, model tube)")}
GEOM = re.compile(rf"((?:fat from imaging|empty space): ){N}( cm3)")
RECORD = [re.compile(rf"[vV]olume [\d.]+ -> {N} cm3"), re.compile(rf"Volume {N} cm3 after the fit"), re.compile(rf"{N} cm3 after the registration scale"),
          re.compile(rf"Volume {N} cm3 = [\d.]+ % of her CT breast")]
NOW = re.compile(rf" Measured at this build: the mesh on this page encloses {N} cm3\.")


def measure(parts):
    """-> (volume cm3 or None, end-to-end span mm); parts = [(V, F)] of one structure"""
    V = np.vstack([v for v, _ in parts]).astype(float); o = np.cumsum([0] + [len(v) for v, _ in parts])
    F = np.vstack([f.astype(np.int64) + k for (_, f), k in zip(parts, o)])
    c = V - V.mean(0); span = float(np.ptp(c @ np.linalg.svd(c, full_matrices=False)[2][0]))
    p, q, r = c[F[:, 0]], c[F[:, 1]], c[F[:, 2]]
    vf = np.einsum("ij,ij->i", p, np.cross(q, r)) / 6000; v = abs(float(vf.sum()))
    leak = float(np.linalg.norm(np.cross(q - p, r - p).sum(0) / 2) * np.linalg.norm(np.ptp(V, axis=0)) / 2 / 3000)
    if v <= 0 or leak > LEAK * v:
        return None, span
    _, w = np.unique(np.round(V, 3), axis=0, return_inverse=True); W = w.reshape(-1)[F]; n = int(W.max()) + 1
    lab = connected_components(coo_matrix((np.ones(2 * len(W)), (np.r_[W[:, 0], W[:, 1]], np.r_[W[:, 1], W[:, 2]])), shape=(n, n)), directed=False)[1][W[:, 0]]
    comp = np.bincount(lab, vf)
    return (v if min(comp[comp > 0].sum(), -comp[comp < 0].sum()) <= 0.01 * v else None), span


def tube_length(V):
    if (len(V) - 2) % RING or len(V) < 2 * RING + 2:
        return None
    R = V[:-2].astype(float).reshape(-1, RING, 3); c = R.mean(1); d = np.linalg.norm(R - c[:, None], axis=2)
    return float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum()) if d.std() < 0.25 * d.mean() else None


def like(old, x):
    """x with as many decimals as the old text had, more where that would leave under three figures"""
    d = len(old.partition(".")[2])
    while d < 4 and x and round(x, d) < 100 * 10 ** -d:
        d += 1
    return f"{x:.{d}f}"


def off(old, x):
    return x is not None and abs(x - float(old)) > max(TOL * float(old), 0.51 * 10 ** -len(old.partition(".")[2]))


def patch_record(rec, parts, tally):
    """new (badge, geom_src) of one structure"""
    badge, geom = rec.get("procedural_badge") or "", rec.get("geom_src") or ""
    if not any(p.search(badge) for p in (CORD, TUBE, *REPLACE.values(), *RECORD)) and not GEOM.search(geom):
        return badge, geom
    vol, span = measure(parts)

    def put(kind, old, x):
        tally[kind, "not measurable" if x is None else "off" if off(old, x) else "agree"] += 1
        return like(old, x) if off(old, x) else old

    badge = CORD.sub(lambda m: m[1] + put("cord volume", m[2], vol) + m[3] + put("cord span", m[4], span) + m[5], badge)
    badge = TUBE.sub(lambda m: m[1] + put("tube length", m[2], tube_length(parts[0][0]) if len(parts) == 1 else None) + m[3] + put("tube volume", m[4], vol) + m[5], badge)
    for k, rx in REPLACE.items():
        badge = rx.sub(lambda m: m[1] + put(k + " volume", m[2], vol) + m[3], badge)
    geom = GEOM.sub(lambda m: m[1] + put("geom_src volume", m[2], vol) + m[3], geom)
    base = NOW.sub("", badge)
    old = [x for rx in RECORD for x in rx.findall(base)]
    if old:
        tally["build record", "not measurable" if vol is None else "off" if off(old[-1], vol) else "agree"] += 1
        badge = base + (f" Measured at this build: the mesh on this page encloses {like(old[-1], vol)} cm3." if off(old[-1], vol) else "")
    return badge, geom


def patch_page(d, check=False, verbose=False):
    man, blob, _ = read_page(d, stem_of(d)); by, tally, new = {}, Counter(), {}
    for m in man["meshes"]:
        by.setdefault(m["id"], []).append(m)
    for sid, ms in by.items():
        rec = ms[0].get("rec") or {}
        if not (rec.get("procedural_badge") or rec.get("geom_src")):
            continue
        t = patch_record(rec, [dec(m, blob) for m in ms] if re.search(r"cm3", (rec.get("procedural_badge") or "") + (rec.get("geom_src") or "")) else [], tally)
        if t != (rec.get("procedural_badge") or "", rec.get("geom_src") or ""):
            new[sid] = t
            if verbose:
                print("  ", sid)
    for p in [] if check else [x for x in (*d.glob("atlas_viewer_*.html"), d / "index.html") if x.exists()]:
        t = p.read_text(encoding="utf-8"); mm = LIT.search(t)
        if not mm or not new:
            continue
        man = json.loads(mm.group(1))
        for m in man["meshes"]:
            if m["id"] in new and m.get("rec"):
                for k, v in zip(("procedural_badge", "geom_src"), new[m["id"]]):
                    if v:
                        m["rec"][k] = v
        p.write_text(LIT.sub(lambda _m: "window.__ANATOMY_MANIFEST__=" + ser(man) + ";", t, count=1), encoding="utf-8")
    print(f"{d.name}: {len(new)} records {'to update' if check else 'updated'}; " + "; ".join(f"{k} {s} {n}" for (k, s), n in sorted(tally.items())))
    return len(new)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--check", action="store_true"); ap.add_argument("-v", action="store_true")
    a = ap.parse_args(argv)
    n = sum(patch_page(d, a.check, a.v) for d in map(Path, a.dirs) if d.name in KEY)
    return 1 if (a.check and n) else 0


if __name__ == "__main__":
    sys.exit(main())
