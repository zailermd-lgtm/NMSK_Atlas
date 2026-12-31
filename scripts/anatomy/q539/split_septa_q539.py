#!/usr/bin/env python3
"""Q539: take the duplicate pieces out of the two merged right-side septum meshes of a Base page, and keep the pose rig aligned.

    python3 scripts/anatomy/q539/split_septa_q539.py --key base_m --src <root with the page dirs, patched IN PLACE> \
        --rig data/anatomy/pose_rig_base_m.json --report out.json

  lateral_intermuscular_septum_r        = lateral femoral septum + a copy of the lateral septum of the arm
  posterior_intermuscular_septum_leg_r  = transverse septum of the leg + a copy of the posterior septum of the leg
The copied structure has its own mesh on the page (OTHER). A face is a duplicate only when its three vertices each lie within
MATCH_MM of a vertex of that mesh and the three partners are a face there; the patch refuses unless every face of the other mesh is
matched exactly once, the median distance is < 0.2 mm, and what is left equals the mirrored left-side septum (MIRROR, < 0.1 mm).
The kept vertices keep their order. Ids, names and every other mesh stay; only the byte offsets of later meshes move.
Rig: the kept vertices keep their decoded weights (encoded one control per vertex, exact); a pose corrective that touches only
removed vertices is dropped, one that touches only kept vertices is re-indexed, a mixed one is refused. `nv` follows the new counts.
--src may never be in build/. Refuses a page already patched."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
for p in ("scripts/anatomy/q388", "scripts/anatomy/q340", "scripts/anatomy/q392", "scripts/zanatomy"):
    sys.path.insert(0, str(REPO / p))
from conform_palm_q340 import LIT, ser_manifest, read_page, stem_of, dec  # noqa: E402
import build_zan_atlas_viewer as BZ  # noqa: E402
from rig_weights_q392 import parse_skin, dense_controls, decode, encode_all  # noqa: E402

DIRS = {"base_m": "viewer_zan_atlas", "base_f": "viewer_base_female"}
JOBS = {  # merged mesh: (the mesh that already holds the duplicated structure, the left mesh of the structure that stays)
    "lateral_intermuscular_septum_r": ("zan_lateral_intermuscular_septum_of_arm_r", "zan_lateral_femoral_intermuscular_septum_l"),
    "posterior_intermuscular_septum_leg_r": ("zan_posterior_intermuscular_septum_of_leg_r", "zan_transverse_intermuscular_septum_of_leg_l"),
}
MATCH_MM = 3.0


def split(E, blob, sid):
    oth, mir = JOBS[sid]
    V, F = dec(E[sid], blob); Vo, Fo = dec(E[oth], blob); Vl, Fl = dec(E[mir], blob)
    d, ix = cKDTree(Vo).query(V)
    faces = {tuple(sorted(f)) for f in Fo.tolist()}
    dup = np.array([bool((d[f] < MATCH_MM).all()) and tuple(sorted(ix[f].tolist())) in faces for f in F])
    hit = [tuple(sorted(ix[f].tolist())) for f in F[dup]]
    vd = np.unique(F[dup]); keep = np.unique(F[~dup])
    dl = cKDTree(Vl * [-1, 1, 1]).query(V[keep])[0]
    left_o = oth[:-1] + "l"
    dm = cKDTree(dec(E[left_o], blob)[0] * [-1, 1, 1]).query(V[vd])[0] if left_o in E else np.array([np.nan])
    q = lambda x: dict(median=round(float(np.median(x)), 3), p95=round(float(np.percentile(x, 95)), 3), max=round(float(x.max()), 3), over_0_5mm=int((x > 0.5).sum()))
    rep = dict(vertices_before=len(V), faces_before=len(F), duplicate_vertices=len(vd), duplicate_faces=int(dup.sum()), duplicate_of=oth,
               duplicate_of_vertices=len(Vo), duplicate_of_faces=len(Fo), vertices_after=len(keep), faces_after=int((~dup).sum()),
               shared_vertices=int(len(np.intersect1d(vd, keep))), distance_mm=q(d[vd]), duplicate_to_mirrored_left=q(dm),
               kept_to_mirrored_left=dict(q(dl), mesh=mir, vertices=len(Vl), faces=len(Fl)))
    ok = (len(set(hit)) == len(hit) == len(Fo) and len(vd) == len(Vo) and np.median(d[vd]) < 0.2
          and len(keep) == len(Vl) and rep["faces_after"] == len(Fl) and dl.max() < 0.1)
    if not ok:
        raise SystemExit(f"Q539_REFUSED {sid}: the piece is not a copy of {oth}, or the rest is not the septum\n{json.dumps(rep, indent=1)}")
    mp = -np.ones(len(V), np.int64); mp[keep] = np.arange(len(keep))
    return V, V[keep], mp[F[~dup]], keep, vd, rep


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, choices=sorted(DIRS)); ap.add_argument("--src", required=True)
    ap.add_argument("--rig", required=True); ap.add_argument("--report", required=True)
    a = ap.parse_args(argv)
    d = Path(a.src).resolve() / DIRS[a.key]
    if "/build/" in str(d):
        raise SystemExit("Q539: refusing to write into build/")
    stem = stem_of(d); man, blob, files = read_page(d, stem)
    E = {m["id"]: m for m in man["meshes"]}; ids = [m["id"] for m in man["meshes"]]
    jobs = {s: split(E, blob, s) for s in JOBS}
    # ---- rig first (nothing is written if it refuses)
    src = json.loads(Path(a.rig).read_text(encoding="utf-8")); rig = src["rig"]; nseg = len(rig["segs"])
    assert rig["count"] == len(ids) and rig["nv"] == [m["vc"] for m in man["meshes"]], "the rig is not this page's"
    wb = zlib.decompress(base64.b64decode(src["weights_zlib_b64"])); cb = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    skin = {e[0]: e for e in rig["skin"]}; W, dropped = {}, []
    for sid, (Vb, _, _, keep, vd, rep) in jobs.items():
        n = ids.index(sid); ctrl, pi, wq, _ = parse_skin(skin[n], wb)
        W[n] = decode(Vb.astype(float), ctrl, dense_controls(pi, wq, skin[n][3], nseg))[keep]
        pos = {int(v): i for i, v in enumerate(keep)}
        for c in list(rig.get("correctives") or []) + list(rig.get("correctives_1d") or []):
            new = []
            for e in c["ent"]:
                if e[0] == n:
                    vi = np.frombuffer(bytes(cb[e[2]:e[2] + 4 * e[1]]), "<u4")
                    k = np.isin(vi, keep)
                    if not k.any():
                        dropped.append([sid, c["id"], int(e[1])]); continue
                    if not k.all():
                        raise SystemExit(f"Q539_RIG_REFUSED: corrective {c['id']} spans both pieces of {sid}")
                    cb[e[2]:e[2] + 4 * e[1]] = np.array([pos[int(v)] for v in vi], "<u4").tobytes()
                    rep.setdefault("correctives_kept", []).append([c["id"], int(e[1])])
                new.append(e)
            c["ent"] = new
        rig["nv"][n] = len(keep)
    chunks, off, sk = [], 0, []
    for e in rig["skin"]:
        if e[0] in W:
            pal, K, b = encode_all(W[e[0]]); sk.append([e[0], len(W[e[0]]), K, pal, off, len(W[e[0]])])
        else:
            ln = parse_skin(e, wb)[3]; b = wb[e[4]:e[4] + ln]; sk.append([e[0], e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    wb2 = b"".join(chunks); rig["skin"] = sk
    rig["q539"] = dict(rule="the duplicate pieces of two merged right-side septum meshes are out; the kept vertices keep their decoded weights (scripts/anatomy/q539/split_septa_q539.py)",
                       structures=sorted(jobs), correctives_dropped=dropped)
    src["weights_zlib_b64"] = base64.b64encode(zlib.compress(wb2, 9)).decode("ascii")
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(cb), 9)).decode("ascii")
    # ---- page
    meshes, out, off = [], [], 0
    for m in man["meshes"]:
        n = dict(m)
        if m["id"] in jobs:
            _, Vk, Fk, _, _, _ = jobs[m["id"]]
            fields, packed = BZ.pack_mesh(Vk.astype(float), Fk, off); n.update(fields); out.append(packed); off += len(packed)
        else:
            p_, i_ = blob[m["vo"]:m["vo"] + m["vc"] * 6], blob[m["io"]:m["io"] + m["ic"] * 6]
            n["vo"], n["io"] = off, off + len(p_); out += [p_, i_]; off += len(p_) + len(i_)
        meshes.append(n)
    man2 = dict(man, meshes=meshes); blob2 = b"".join(out); parts = BZ.split_blob(blob2, stem)
    assert [n for n, _ in parts] == [f["path"] for f in files], "geo file set would change"
    # ---- proof on the new data
    E2 = {m["id"]: m for m in meshes}; same = 0
    for m in man["meshes"]:
        if m["id"] in jobs:
            Vn, Fn = dec(E2[m["id"]], blob2); _, Vk, Fk, _, _, rep = jobs[m["id"]]
            rep["requantisation_max_mm"] = round(float(np.abs(Vn - Vk).max()), 4); assert (Fn == Fk).all() and rep["requantisation_max_mm"] < 0.02
        else:
            x = E2[m["id"]]
            assert blob2[x["vo"]:x["vo"] + x["vc"] * 6] == blob[m["vo"]:m["vo"] + m["vc"] * 6] and blob2[x["io"]:x["io"] + x["ic"] * 6] == blob[m["io"]:m["io"] + m["ic"] * 6]
            same += 1
    assert rig["nv"] == [m["vc"] for m in meshes]
    wmax = 0.0
    for e in sk:
        if e[0] in W:
            ctrl, pi, wq, _ = parse_skin(e, wb2); Vn = dec(E2[ids[e[0]]], blob2)[0].astype(float)
            wmax = max(wmax, float(np.abs(decode(Vn, ctrl, dense_controls(pi, wq, e[3], nseg)) - W[e[0]]).max()))
    assert wmax <= 1.5 / 255, wmax
    nf = [{"path": n, "bytes": len(c), "enc": "base64"} for n, c in parts]
    changed = []
    for n, c in parts:
        t = base64.b64encode(c)
        if (d / n).read_bytes() != t:
            (d / n).write_bytes(t); changed.append(n)
    for p in (d / f"{stem}.html", d / "index.html"):
        if not p.exists():
            continue
        tx = p.read_text(encoding="utf-8"); assert LIT["manifest"].search(tx).group(1) == ser_manifest(man)
        t2 = LIT["manifest"].sub(lambda _m: "window.__ANATOMY_MANIFEST__=" + ser_manifest(man2) + ";", tx, count=1)
        t2 = LIT["files"].sub(lambda _m: "window.__ANATOMY_BIN_FILES__=" + json.dumps(nf) + ";", t2, count=1)
        p.write_text(t2, encoding="utf-8"); changed.append(p.name)
    Path(a.rig).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    r = dict(key=a.key, septa={s: j[5] for s, j in jobs.items()}, meshes_byte_identical=same, rig=dict(nv_equals_page=True, weight_roundtrip_max=round(wmax, 5), correctives_dropped=dropped), files_changed=changed)
    Path(a.report).write_text(json.dumps(r, indent=1))
    print("Q539_SPLIT_OK", json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
