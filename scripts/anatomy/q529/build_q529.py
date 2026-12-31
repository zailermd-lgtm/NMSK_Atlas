#!/usr/bin/env python3
"""Q529: new nerve structures on a Base page (Base M / Base F only; frame mm, +y up, +z anterior, +x body right).

    python3 scripts/anatomy/q529/build_q529.py --key base_m --in build/q309 --out $Q/src --report $Q/logs/build_base_m.json

Reads <in>/<page dir> (never written), copies it to <out>/<page dir> and writes there the patched page (both html files and the
four geo files; the geo file set is unchanged). New structures are APPENDED to the manifest (existing indices unchanged).

1. LUMBAR PLEXUS ROOTS (lumbar_root_L1..L4_<s>, only where the page has none). Q260 (scripts/anatomy/q260/rule_limb_fill.py)
   started a root at the vertebra's most lateral vertices (the transverse-process tip) and ended it at the nearest psoas
   surface; on the Base pages that tip already touches psoas (< 3 mm), so Q260 held L1/L2/L4 (and L3 on M left / F).
   Q529 rule (RULE-BASED / OUR CONVENTION; relations from Gray's Anatomy for Students ch.6 and Moore ch.5 -- the lumbar ventral
   rami leave the intervertebral foramina and enter psoas major at once; the plexus forms within the muscle):
   a. FORAMEN: the intervertebral foramen Lk/Lk+1 is found on the page's own bones (vertebra Lk, vertebra Lk+1, disc Lk-Lk+1):
      1.5 mm grid, a free voxel is "enclosed" when bone lies within 15 mm above, below, in front and behind; the root starts at the
      centroid of the most lateral grid slab with >= 5 enclosed voxels (the foramen's outlet).
   b. ENTRY: the nearest psoas-interior point (1.5 mm grid, winding > 0.5) to the outlet; none -> the nearest psoas vertex.
   c. JUNCTION: the root ends in the tube of an existing plexus branch it contributes to (Gray's table: L1 -> iliohypogastric,
      ilioinguinal, genitofemoral; L2 -> genitofemoral, lateral femoral cutaneous, femoral, obturator; L3 -> lateral femoral
      cutaneous, femoral, obturator; L4 -> femoral, obturator, lumbosacral trunk): the branch vertex nearest the entry, cost =
      distance + 2 x its height above the foramen (roots run down and out), moved to the local centre of the branch (vertices within
      3 mm); a candidate inside psoas within 10 mm of the best cost is preferred. (The Z-Anatomy branch meshes are multi-piece and
      lie mostly outside psoas on these pages, so vertices are used, not centrelines.)
   d. COURSE: spline foramen -> entry -> junction; 2.0 mm round tube (Q260's calibre assumption), pushed out of bone (q259
      rulenerve.Builder).
   Error: foramen outlet +-3 mm (grid 1.5 mm, outlet slab choice), junction = existing Z-Anatomy branch course (unvalidated), so
   the badge states 10 mm.
2. POSTERIOR CUTANEOUS NERVE OF THE FOREARM (posterior_cutaneous_n_forearm_<s>): the connected pieces of the posterior femoral
   cutaneous nerve mesh whose centroid lies at |x| > 150 mm (the forearm, Q527 measure) are split off unchanged (same vertices,
   same faces) into their own structure; the posterior femoral cutaneous nerve keeps the rest. The split piece keeps the source
   badge of the mesh it came from (Z-Anatomy geometry, mislabelled in the source); identity from the repo's Q475 row
   (radial nerve, C5-C8).
Deterministic. Refuses a page that already carries Q529 structures.
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for p in ("scripts/anatomy/q388", "scripts/anatomy/q340", "scripts/anatomy/q259", "scripts/anatomy/q248", "scripts/anatomy/q249",
          "scripts/zanatomy"):
    sys.path.insert(0, str(REPO / p))
import lib388 as L  # noqa: E402
from conform_palm_q340 import LIT, ser_manifest, read_page, stem_of, dec  # noqa: E402
import build_zan_atlas_viewer as BZ  # noqa: E402

TAG = "Q529"
SG = {"r": 1.0, "l": -1.0}
DIRS = {"base_m": "viewer_zan_atlas", "base_f": "viewer_base_female"}
SOURCE = ("Gray's Anatomy for Students, 4th ed. (Drake, Vogl, Mitchell) ch.6; Moore KL, Dalley AF, Agur AMR, Clinically Oriented "
          "Anatomy, 8th ed. -- lumbar plexus sections (relations only, no position numbers)")
CONTRIB = {1: ("iliohypogastric_n", "ilioinguinal_n", "genitofemoral_n"),
           2: ("genitofemoral_n", "lateral_femoral_cutaneous_n", "femoral_n", "obturator_n"),
           3: ("lateral_femoral_cutaneous_n", "femoral_n", "obturator_n"),
           4: ("femoral_n", "obturator_n", "lumbosacral_trunk")}
ERR_MM = 10.0
FOREARM_X = 150.0
ROMAN = {1: "L1", 2: "L2", 3: "L3", 4: "L4"}


def r1(x):
    return round(float(x), 1)


def inside(E, k, P):
    V, F = E[k]["v"], E[k]["f"]
    lo, hi = V.min(0) - 1, V.max(0) + 1
    P = np.atleast_2d(P)
    box = np.all((P >= lo) & (P <= hi), 1)
    out = np.zeros(len(P), bool)
    if box.any():
        out[box] = np.abs(L.winding(V, F, P[box])) > 0.5
    return out


def disc_id(E, k):
    for c in (f"intervertebral_disc_l{k}_l{k + 1}", f"zan_intervertebral_disc_l{k}_l{k + 1}"):
        if c in E:
            return c
    return None


def foramen(E, k, s, h=1.5):
    """outlet centroid of the intervertebral foramen Lk/Lk+1 on side s (rule a)."""
    sg = SG[s]
    vA, vB, dk = f"zan_vertebra_l{k}", f"zan_vertebra_l{k + 1}", disc_id(E, k)
    bones = [b for b in (vA, vB, dk) if b and b in E]
    D = E[dk]["v"] if dk else E[vA]["v"]
    lo = np.array([5.0, D[:, 1].min() - 12, D[:, 2].min() - 35])
    hi = np.array([40.0, D[:, 1].max() + 22, D[:, 2].min() + 8])
    xs, ys, zs = (np.arange(lo[i], hi[i], h) for i in range(3))
    G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), -1).reshape(-1, 3)
    G[:, 0] *= sg
    occ = np.zeros(len(G), bool)
    for b in bones:
        occ |= inside(E, b, G)
    O = occ.reshape(len(xs), len(ys), len(zs))
    R = int(round(15 / h))

    def hit(axis, sign):
        out = np.zeros_like(O)
        for d in range(1, R + 1):
            sh = np.roll(O, -sign * d, axis=axis)
            # no wrap-around
            if sign > 0:
                sl = [slice(None)] * 3; sl[axis] = slice(O.shape[axis] - d, None); sh[tuple(sl)] = False
            else:
                sl = [slice(None)] * 3; sl[axis] = slice(0, d); sh[tuple(sl)] = False
            out |= sh
        return out
    enc = (~O) & hit(1, 1) & hit(1, -1) & hit(2, 1) & hit(2, -1)
    idx = np.argwhere(enc)
    if not len(idx):
        return None, dict(enclosed=0)
    cnt = np.bincount(idx[:, 0])
    good = np.where(cnt >= 5)[0]
    if not len(good):
        return None, dict(enclosed=int(len(idx)))
    xo = good.max()
    pts = G.reshape(len(xs), len(ys), len(zs), 3)[tuple(idx[idx[:, 0] == xo].T)]
    return pts.mean(0), dict(enclosed=int(len(idx)), outlet_slab_voxels=int(len(pts)), bones=bones)


def psoas_interior_near(E, ps, p, rad=25.0, h=2.0):
    g = np.arange(-rad, rad + 1e-6, h)
    G = p + np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    ins = inside(E, ps, G)
    if not ins.any():
        return None
    Q = G[ins]
    return Q[np.argmin(np.linalg.norm(Q - p, axis=1))]


def build_roots(key, page_root, report):
    import lmk
    from rulenerve import Builder as RBuilder
    S = lmk.Spine(key, root=str(page_root))
    E = S.E
    B = RBuilder(S)
    out = []
    for s in "rl":
        sw = "left" if s == "l" else "right"
        lat = "sinister" if s == "l" else "dexter"
        ps = f"zan_psoas_major_{s}"
        for k in (1, 2, 3, 4):
            nid = f"lumbar_root_L{k}_{s}"
            rec_r = report.setdefault(nid, {})
            if nid in E:
                rec_r["status"] = "exists (kept)"; continue
            F0, finfo = foramen(E, k, s)
            rec_r["foramen"] = finfo
            if F0 is None:
                rec_r["status"] = "held: foramen not found"; continue
            # entry into psoas: nearest psoas-interior grid point to the foramen outlet (else nearest psoas vertex)
            Ein = psoas_interior_near(E, ps, F0, rad=30.0, h=1.5)
            if Ein is None:
                pv = E[ps]["v"]; Ein = pv[np.argmin(np.linalg.norm(pv - F0, axis=1))]
            cand = []
            for b in CONTRIB[k]:
                bid = f"{b}_{s}"
                if bid not in E:
                    continue
                V = E[bid]["v"]
                dd = np.linalg.norm(V - Ein, axis=1) + 2.0 * np.maximum(0.0, V[:, 1] - F0[1])
                i_ = int(np.argmin(dd))
                loc = V[np.linalg.norm(V - V[i_], axis=1) < 3.0].mean(0)      # local centre of the branch tube
                cand.append((float(dd[i_]), bool(inside(E, ps, loc)[0]), bid, loc))
            if not cand:
                rec_r["status"] = "held: no contributing branch on the page"; continue
            best = min(cand, key=lambda c: c[0])
            inp = [c for c in cand if c[1] and c[0] <= best[0] + 10.0]
            if inp:
                best = min(inp, key=lambda c: c[0])
            J = best[3]
            mid = Ein
            name = f"Ventral ramus of L{k} (lumbar plexus root, {sw})"
            course = (f"ventral ramus of the L{k} spinal nerve: leaves the L{k}/L{k + 1} intervertebral foramen (outlet found on this page's own "
                      f"vertebrae L{k}, L{k + 1} and their disc), enters psoas major at once and runs down and out within it to join the "
                      f"{best[2][:-2].replace('_', ' ')} (its existing mesh), where the lumbar plexus forms -- Gray's Anatomy for Students ch.6 / "
                      f"Moore ch.5 relations.")
            e = B.mk(nid, name, f"Ramus ventralis nervi spinalis L{k} {lat}", s, [F0, mid, J], 2.0, region="abdomen", course=course,
                     calibre="no published isolated root diameter found; 2.0 mm = ASSUMPTION (Q260's value for the lumbar roots)",
                     calibre_kind="assumption", source=SOURCE, err_mm=ERR_MM,
                     err_text=("foramen outlet +-3 mm (1.5 mm grid, outlet-slab choice); the junction lies on the existing Z-Anatomy branch "
                               "course, which is not validated"),
                     len_range=(5, 90))
            # path measures
            Pth = trimesh.Trimesh(e["V"], e["F"], process=False)
            Cn = L.centreline(dict(V=e["V"], F=e["F"]), 40)
            if np.linalg.norm(Cn[0] - F0) > np.linalg.norm(Cn[-1] - F0):
                Cn = Cn[::-1]
            insP = inside(E, ps, Cn)
            seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Cn, axis=0), axis=1))]
            f2p = float(seg[np.argmax(insP)]) if insP.any() else None
            bone_ids = [i for i, x in E.items() if x["sys"] == "bone" and np.all(x["v"].min(0) - 5 < e["V"].max(0)) and np.all(x["v"].max(0) + 5 > e["V"].min(0))]
            vin = int(sum(inside(E, b, e["V"]).sum() for b in bone_ids))
            rep = e["report"]
            rec_r.update(status=e["status"], held=e["held"], foramen_point=[r1(x) for x in F0], junction=[r1(x) for x in J],
                         joins=best[2], junction_inside_psoas=best[1], length_mm=rep["length_mm"],
                         foramen_to_psoas_mm=None if f2p is None else r1(f2p),
                         path_fraction_in_psoas=r1(insP.mean()), verts_in_bone=vin, vertices=int(len(e["V"])),
                         push_out_max_mm=rep["push_out_displacement_max_mm"])
            if e["status"] != "ship":
                continue
            rec = dict(e["rec"])
            rec["procedural_badge"] = rec["procedural_badge"].replace(
                "RULE-BASED (Q259):", "RULE-BASED / OUR CONVENTION (Q529, built with the Q259 nerve-tube method):", 1)
            rec["notes"] = course
            out.append(dict(id=nid, name=name, side=s, V=e["V"], F=e["F"], rec=rec))
    return out


def split_pfcn(man, blob, report):
    out_new, replace = [], {}
    byid = {m["id"]: m for m in man["meshes"]}
    for s in "rl":
        src = f"posterior_femoral_cutaneous_n_{s}"
        nid = f"posterior_cutaneous_n_forearm_{s}"
        if nid in byid:
            raise SystemExit(f"Q529_REFUSED: {nid} already on the page")
        V, F = dec(byid[src], blob)
        M = trimesh.Trimesh(V, F, process=False)
        cc = trimesh.graph.connected_components(M.face_adjacency, min_len=1)
        cov = np.zeros(len(F), bool)
        for c in cc:
            cov[c] = True
        fa = np.zeros(len(F), bool)
        for c in cc:
            cen = V[np.unique(F[c])].mean(0)
            if abs(cen[0]) > FOREARM_X:
                fa[c] = True
        # isolated faces (no adjacency) count by their own centroid
        lone = ~cov
        if lone.any():
            fa[lone] = np.abs(V[F[lone]].mean(1)[:, 0]) > FOREARM_X

        def sub(mask):
            vi = np.unique(F[mask])
            remap = -np.ones(len(V), np.int64); remap[vi] = np.arange(len(vi))
            return vi, V[vi], remap[F[mask]]
        vi_a, Va, Fa = sub(fa)
        vi_k, Vk, Fk = sub(~fa)
        assert len(np.intersect1d(vi_a, vi_k)) == 0, "forearm piece shares vertices with the rest"
        rec0 = json.loads(json.dumps(byid[src].get("rec") or {}))
        rec_k = dict(rec0)
        note = (f" Q529: {int(fa.sum())} of {len(F)} faces of the source mesh (the connected pieces whose centroid lies in the forearm, |x| > "
                f"{FOREARM_X:g} mm, 5 mm under the posterior forearm skin from elbow to wrist) were split off into the posterior cutaneous nerve of "
                "the forearm; the posterior femoral cutaneous nerve keeps the rest, vertices unchanged.")
        rec_k["procedural_badge"] = ((rec_k.get("procedural_badge") or "") + note).strip()
        replace[src] = (Vk, Fk, rec_k)
        sw = "left" if s == "l" else "right"
        badge0 = (rec0.get("procedural_badge") or "").strip()
        rec_a = dict(name="Posterior cutaneous nerve of forearm", latin=f"Nervus cutaneus antebrachii posterior {'sinister' if s == 'l' else 'dexter'}",
                     folder="nerves", region="upper_limb",
                     source=("Z-Anatomy geometry (the forearm piece of its posterior femoral cutaneous nerve object); identity: Gray's Anatomy for "
                             "Students, 4th ed. ch.7 / Moore ch.3 -- radial nerve branch given off in the arm, C5-C8 (repo Q475 row)"),
                     targets="skin of the posterior forearm",
                     notes=("Branch of the radial nerve (C5-C8) given off in the arm; runs down the back of the forearm in the subcutaneous tissue "
                            "to the wrist. Geometry: the Z-Anatomy pieces that were carried under the posterior femoral cutaneous nerve's name."),
                     procedural_badge=("SOURCE GEOMETRY, SPLIT (Q529): these are the Z-Anatomy source mesh pieces, vertices and faces unchanged, that the "
                                       "source shipped inside its posterior femoral cutaneous nerve object although they lie 5 mm under the posterior "
                                       "forearm skin from the elbow to the wrist; Q529 split them off and named them by position (no geometry was "
                                       "built). Badge of the source mesh: " + (badge0 or "Z-Anatomy object, no procedural change")))
        entry = dict(name=f"Posterior cutaneous nerve of forearm ({sw})", id=nid, side=s, sys="nerve", rec=rec_a)
        out_new.append(dict(entry=entry, V=Va, F=Fa))
        report[nid] = dict(faces=int(fa.sum()), vertices=int(len(Va)), from_faces=int(len(F)), source_vertex_index=vi_a.tolist())
        report[src] = dict(faces_kept=int((~fa).sum()), vertices_kept=int(len(Vk)), kept_vertex_index=vi_k.tolist())
        ln = 0.0
        try:
            C = L.centreline(dict(V=Va, F=Fa), 60); ln = float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum())
        except Exception:  # noqa: BLE001
            pass
        report[nid]["length_mm"] = r1(ln)
        report[nid]["y_range"] = [r1(Va[:, 1].min()), r1(Va[:, 1].max())]
    return out_new, replace


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, choices=sorted(DIRS))
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    a = ap.parse_args(argv)
    d_in = Path(a.inp).resolve() / DIRS[a.key]
    d_out = Path(a.out).resolve() / DIRS[a.key]
    assert d_in != d_out
    if "/build/" in str(d_out) or str(d_out).startswith(str(REPO / "build")):
        raise SystemExit("Q529: refusing to write into build/")
    stem = stem_of(d_in)
    man, blob, files = read_page(d_in, stem)
    if any(m["id"].startswith("posterior_cutaneous_n_forearm") or TAG in json.dumps(m.get("rec") or {}) for m in man["meshes"]):
        print("Q529_REFUSED: page already carries Q529 structures"); return 2
    report = {"page": str(d_in), "key": a.key}
    roots = build_roots(a.key, Path(a.inp).resolve(), report.setdefault("roots", {}))
    pf_new, replace = split_pfcn(man, blob, report.setdefault("pfcn", {}))
    # repack: replace PFCN, append new structures
    meshes, chunks, off = [], [], 0
    for m in man["meshes"]:
        n = dict(m)
        if m["id"] in replace:
            v, f, rec = replace[m["id"]]
            fields, packed = BZ.pack_mesh(np.asarray(v, float), np.asarray(f), off)
            n.update(fields); n["rec"] = rec
            chunks.append(packed); off += len(packed)
        else:
            pos = blob[m["vo"]: m["vo"] + m["vc"] * 6]; idx = blob[m["io"]: m["io"] + m["ic"] * 6]
            n["vo"], n["io"] = off, off + len(pos)
            chunks += [pos, idx]; off += len(pos) + len(idx)
        meshes.append(n)
    added = []
    for r in roots:
        added.append((dict(name=r["name"], id=r["id"], side=r["side"], sys="nerve", rec=r["rec"]), r["V"], r["F"]))
    for p in pf_new:
        added.append((p["entry"], p["V"], p["F"]))
    for entry, v, f in added:
        fields, packed = BZ.pack_mesh(np.asarray(v, float), np.asarray(f), off)
        n = dict(entry); n.update(fields)
        meshes.append(n); chunks.append(packed); off += len(packed)
    blob2 = b"".join(chunks)
    man2 = dict(man); man2["meshes"] = meshes
    t = json.loads(json.dumps(man["totals"]))
    t["meshes"] = len(meshes)
    for grp in ("by_layer", "by_category"):
        if isinstance(t.get(grp), dict) and "nerve" in t[grp]:
            t[grp]["nerve"] += len(added)
    man2["totals"] = t
    split = BZ.split_blob(blob2, stem)
    assert [n for n, _ in split] == [f["path"] for f in files], "geo file set would change"
    # write: copy the whole page dir, then the patched files
    if d_out.exists():
        shutil.rmtree(d_out)
    shutil.copytree(d_in, d_out)
    nf = [{"path": n, "bytes": len(c), "enc": "base64"} for n, c in split]
    for n, c in split:
        (d_out / n).write_bytes(base64.b64encode(c))
    for p in (d_in / f"{stem}.html", d_in / "index.html"):
        if not p.exists():
            continue
        tx = p.read_text(encoding="utf-8")
        assert LIT["manifest"].search(tx).group(1) == ser_manifest(man)
        t2 = LIT["manifest"].sub(lambda _m: "window.__ANATOMY_MANIFEST__=" + ser_manifest(man2) + ";", tx, count=1)
        t2 = LIT["files"].sub(lambda _m: "window.__ANATOMY_BIN_FILES__=" + json.dumps(nf) + ";", t2, count=1)
        (d_out / p.name).write_text(t2, encoding="utf-8")
    report["added"] = [e["id"] for e, _, _ in added]
    report["structures_before"] = len(man["meshes"]); report["structures_after"] = len(meshes)
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(report, indent=1, default=float))
    print("Q529_BUILD_DONE", a.key, "added", report["added"])
    for k, v in report["roots"].items():
        print(" ", k, {kk: vv for kk, vv in v.items() if kk not in ("foramen",)})
    for k, v in report["pfcn"].items():
        print(" ", k, {kk: vv for kk, vv in v.items() if not kk.endswith("vertex_index")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
