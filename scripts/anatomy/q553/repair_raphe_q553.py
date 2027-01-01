#!/usr/bin/env python3
"""Q553: give Base · Female's "Raphe of the urethral sphincter (CVH)" its source shape back.

    python3 scripts/anatomy/q553/repair_raphe_q553.py --src <root with viewer_base_female, patched IN PLACE> [--check] [--report out.json]

Found: the shipped surface encloses 0.007 cm3, its own card says 0.223. Q292 pushed every urethral mesh vertex by vertex out of the new
vagina and bladder (build_q292.py, lib292.push_out, 0.5 mm margin, up to 4.4 mm here) and then moved the whole urethral group 10 mm forward.
The raphe is a 5 mm thick strip whose back half lay in the vagina, so its back wall was pushed onto its front wall; the 10 mm step, which
cleared the vagina for the group, came after the flattening.

Repair, from the source mesh only: third_party/cvh_wu2015 mesh 32, every vertex through ONE similarity transform (rotation, one scale, shift), no vertex moved
on its own. The transform is the page's own Q235 / Q250 registration. Its parameters are read back from a sibling that came through the same
registration mostly untouched (bulbospongiosus: 83 % of the vertices fit to < 0.1 mm) and proved on a second one (submucous layer of the
urethra, which also carries the 10 mm step of the group). Triangles, vertex order, ids, byte offsets and the pose rig stay as they are; only
990 bytes of positions, the mesh's min / span and one sentence on its card change.
Refuses a page under build/, a mesh that is not collapsed, or a registration that does not prove itself."""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
for p in ("scripts/anatomy/q340", "scripts/anatomy/q235"):
    sys.path.insert(0, str(REPO / p))
import cvh  # noqa: E402
from conform_palm_q340 import LIT, dec, pages_of, read_page, ser_manifest, stem_of  # noqa: E402

MID, REF, PROOF = "urethral_sphincter_raphe_cvh", ("bulbospongiosus_cvh", 37), ("urethra_female_submucous_layer", 35)
SRC_INDEX, SX, GROUP_SHIFT_MM = 32, -1, 10.0          # Q292_base_f_report.json: urethral_group_anterior_shift_mm
NOTE = (" Q553: an earlier step of this project (Q292) had flattened this strip against the vagina (0.007 cm3 left of 0.223). It is the source shape again: "
        "every vertex of the source mesh through the one registration above, plus the 10 mm forward step of the whole urethral group; no vertex was moved on its own. "
        "It reaches up to 2.1 mm into this page's vagina, which comes from another woman.")


def volume(V, F):
    a = V[F]
    return float(np.einsum("ij,ij->i", a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() / 6000)


def similarity(A, B):
    a, b = A.mean(0), B.mean(0)
    U, s, Vt = np.linalg.svd((A - a).T @ (B - b)); D = np.array([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    Q = Vt.T @ np.diag(D) @ U.T; k = (s * D).sum() / ((A - a) ** 2).sum()
    return k, Q, b - k * Q @ a


def registration(A, B, tol=0.1):
    rng, best = np.random.default_rng(0), None
    for _ in range(400):
        i = rng.choice(len(A), 4, replace=False); k, Q, t = similarity(A[i], B[i])
        ok = np.linalg.norm(k * A @ Q.T + t - B, axis=1) < tol
        if best is None or ok.sum() > best.sum():
            best = ok
    return (*similarity(A[best], B[best]), float(best.mean()))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--check", action="store_true"); ap.add_argument("--report")
    a = ap.parse_args(argv)
    d = Path(a.src).resolve() / "viewer_base_female"
    if "/build/" in str(d) + "/" and not a.check:
        raise SystemExit("Q553: refusing to write into build/")
    stem = stem_of(d); man, blob, files = read_page(d, stem); E = {m["id"]: m for m in man["meshes"]}; m = E[MID]
    V0, F0 = dec(m, blob)
    sv, _ = cvh.load_raw(REF[1]); k, Q, t, share = registration(cvh.to_atlas(sv, SX), dec(E[REF[0]], blob)[0])
    pv, _ = cvh.load_raw(PROOF[1]); dev = np.linalg.norm(k * cvh.to_atlas(pv, SX) @ Q.T + t + [0, 0, GROUP_SHIFT_MM] - dec(E[PROOF[0]], blob)[0], axis=1)
    rv, rf = cvh.load_raw(SRC_INDEX)
    V = k * cvh.to_atlas(rv, SX) @ Q.T + t + [0, 0, GROUP_SHIFT_MM]
    same_tri = {tuple(sorted(f)) for f in rf.tolist()} == {tuple(sorted(f)) for f in F0.tolist()}
    rep = dict(volume_now_cm3=round(volume(V0, F0), 4), volume_repaired_cm3=round(volume(V, F0), 4), volume_on_card_cm3=0.223, registration_scale=round(float(k), 5),
               reference_mesh_fit_share=round(share, 3), proof_mesh_median_mm=round(float(np.median(dev)), 3), proof_mesh_p95_mm=round(float(np.percentile(dev, 95)), 3),
               vertices=len(V), same_triangles=same_tri, moved_mm=dict(median=round(float(np.median(np.linalg.norm(V - V0, axis=1))), 2), max=round(float(np.linalg.norm(V - V0, axis=1).max()), 2)))
    print(json.dumps(rep))
    if a.check:
        print("Q553_RAPHE_" + ("COLLAPSED" if rep["volume_now_cm3"] < 0.11 else "OK")); return 0 if rep["volume_now_cm3"] >= 0.11 else 1
    if rep["volume_now_cm3"] >= 0.11:
        raise SystemExit("Q553: the mesh is not collapsed; nothing to do")
    if not (share > 0.5 and rep["proof_mesh_median_mm"] < 0.05 and same_tri and abs(rep["volume_repaired_cm3"] - 0.223) < 0.002):
        raise SystemExit("Q553_REFUSED: the registration does not prove itself")
    lo = np.round(V.min(0), 3) - 0.001; span = np.round(V.max(0) + 0.001 - lo, 3)
    q = np.clip(np.round((V - lo) / span * 65535), 0, 65535).astype("<u2").tobytes(); assert len(q) == m["vc"] * 6
    # the geometry: only the positions of this mesh
    blob2 = blob[:m["vo"]] + q + blob[m["vo"] + len(q):]
    man2 = dict(man, meshes=[dict(x) for x in man["meshes"]]); m2 = next(x for x in man2["meshes"] if x["id"] == MID)
    m2["min"], m2["span"] = [round(float(x), 3) for x in lo], [round(float(x), 3) for x in span]
    m2["rec"] = dict(m2["rec"]); m2["rec"]["procedural_badge"] += NOTE
    got = dec(m2, blob2)[0]; rep["requantisation_max_mm"] = round(float(np.abs(got - V).max()), 5); assert rep["requantisation_max_mm"] < 0.002
    off, changed = 0, []
    for f in files:
        raw = base64.b64decode((d / f["path"]).read_bytes()); new = blob2[off:off + len(raw)]; off += len(raw)
        if new != raw:
            (d / f["path"]).write_bytes(base64.b64encode(new)); changed.append(f["path"])
    for p in pages_of(d, stem):
        s = p.read_text(encoding="utf-8"); old = LIT["manifest"].search(s).group(1); assert old == ser_manifest(man), f"{p.name}: another manifest"
        p.write_text(s.replace(old, ser_manifest(man2), 1), encoding="utf-8"); changed.append(p.name)
    rep["files_changed"] = changed
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print("Q553_RAPHE_REPAIRED " + " ".join(changed)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
