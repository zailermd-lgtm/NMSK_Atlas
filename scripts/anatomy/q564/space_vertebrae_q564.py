#!/usr/bin/env python3
"""Q564: give the vertebrae of Base · Female their spaces back, with everything that hangs on them.

    python3 scripts/anatomy/q564/space_vertebrae_q564.py --src <root with viewer_base_female, patched IN PLACE> [--male DIR] [--check] [--report out.json]

Cause, targets and the field: spine_q564.py. Steps:
  1. L4 - T5 slide as RIGID bodies along the present curve of the column (T4 and up, L5 and down stay) until every space T4/5 - L4/5 is her own CT space + 0.76 mm (the same
     remainder at all 13 levels, because five lumbar vertebrae fill the length of her six: our convention). Sum of the spaces, length of the column, head and pelvis unchanged.
  2. Ribs 5 - 12 follow as rigid bodies (head, neck and tubercle with the vertebra, front end held by the sternum above, free below).
  3. Everything else through one smooth field of these motions (a structure on a bone moves with the bone).
  4. Lymph nodes move as whole nodes (mean shift of each). A nerve, vessel or ligament whose walls the field pushed together (folded area + 0.02) gets its own present
     cross-section back on the carried course (Q560 'tube' at scale 1, source = the same mesh before this step), if that is less folded and no deeper in the bones.
  5. 12 discs and 13 nuclei are filled again from the source mesh by the rule of Q560 (registrations of the two vertebrae, blended in a straight line). The L4/5 disc mesh of the
     source holds the L4/5 AND the L5/S1 disc in one piece (59 mm high): it cannot be filled between two vertebrae and is carried by the field.
Triangles, vertex order, ids and byte offsets stay; positions, min / span and card texts change. Refuses to write under build/ and to run twice."""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import numpy as np
import trimesh

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560"), str(REPO / "scripts/anatomy/q340")]
import repair_collapsed_q560 as q560  # noqa: E402
import spine_q564 as sp  # noqa: E402
from conform_palm_q340 import LIT, dec, pages_of, ser_manifest, stem_of  # noqa: E402

MIN_MOVE = 0.02


def discs(E):
    """level of the upper vertebra -> ids of disc and nucleus"""
    out = {}
    for u, l in zip(sp.UP_OF, sp.LOW_OF):
        out[u] = [i for i in (f"intervertebral_disc_{u}_{l}", f"zan_intervertebral_disc_{u}_{l}", f"zan_nucleus_pulposus_{u}_{l}") if i in E and "disc_l4_l5" not in i]
    return out


def put(m, blob, V):
    lo = np.round(V.min(0), 3) - 0.001; span = np.round(V.max(0) + 0.001 - lo, 3); q = np.clip(np.round((V - lo) / span * 65535), 0, 65535).astype("<u2").tobytes()
    assert len(q) == m["vc"] * 6
    blob[m["vo"]:m["vo"] + len(q)] = q; m["min"], m["span"] = [round(float(x), 3) for x in lo], [round(float(x), 3) for x in span]
    assert np.abs(dec(m, blob)[0] - V).max() < 0.01


def soft_field(E, blob, M, seed=0):
    """{id: displacement} of every mesh that is not a moved bone and moves more than MIN_MOVE; all other bones stay"""
    f = sp.Field(E, blob, M, seed); ids = [i for i, m in E.items() if m["sys"] != "bone"]; V = [dec(E[i], blob)[0] for i in ids]; n = np.cumsum([0] + [len(v) for v in V]); U = f(np.vstack(V))
    return {i: U[a:b] for i, a, b in zip(ids, n[:-1], n[1:]) if np.linalg.norm(U[a:b], axis=1).max() > MIN_MOVE}


Q560_NOW = re.compile(r"(Q560: [^|]*?Volume now )-?[\d.]+( cm3 [^|]*?deepest point in a bone )[\d.]+ mm")


class _One:
    """stands for the registration in q560.tube: the mesh is its own source, scale 1"""
    def sim(self, b): return (1.0, None, None)
    def nearest(self, c): return None


def keep_shape(E, blob, new, E2, blob2):
    """step 4 -> {id: vertices}"""
    out, rep = {}, {}; bones = lambda E, b: q560.Body(E, b, [i for i, m in E.items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 620])  # noqa: E731
    page = bones(E2, blob2)
    for i, W in new.items():
        k = E[i]["sys"]; V, F = dec(E[i], blob); mv = np.linalg.norm(W - V, axis=1)
        if k == "lymph" and "node" in i:
            U = W.copy(); lab = q560.pieces(V, F)
            for c in np.unique(lab):
                j = lab == c
                if np.linalg.norm(np.ptp(V[j], axis=0)) < 40:
                    U[j] = V[j] + (W[j] - V[j]).mean(0)
            out[i] = U
        elif k in ("nerve", "vessel", "joint", "ligament", "cns", "lymph") and mv.max() > .5:
            fo = lambda X: (lambda f: min(f, 1 - f))(q560.fold(X, F)[0])  # noqa: E731
            f0, f1 = fo(V), fo(W)
            if f1 <= f0 + .02:
                continue
            d = lambda X: np.maximum(page.depth(X), 0)  # noqa: E731
            dw, lab, best = d(W), q560.pieces(V, F), (f1, None, None)
            for sig in (2.0, 3.0, 4.0, 6.0, 9.0):
                U = q560.tube(_One(), V, W, lab, sig); f = fo(U)
                if f < best[0] - .005 and d(U).max() <= max(dw.max(), .3) + .3 and np.linalg.norm(U - W, axis=1).max() < 6:
                    best = (f, U, sig)
            rep[i] = (round(f0, 3), round(f1, 3), round(best[0], 3), best[2])
            if best[1] is not None:
                out[i] = best[1]
    return out, rep


def refill(S, sblob, E, blob, ids_by_level):
    """disc / nucleus = source mesh between the registrations of its two vertebrae on THIS page (Q560 'blend')"""
    bones = [sp.vid(l) for l in ["t4"] + sp.MOVED + ["l5"]]; src, page = q560.Body(S, sblob, bones), q560.Body(E, blob, bones); reg = q560.Registration(src, page); out = {}
    for u, l in zip(sp.UP_OF, sp.LOW_OF):
        for i in ids_by_level[u]:
            V, F = dec(S[i], sblob); W, F1 = dec(E[i], blob)
            if len(V) != len(W) or not (F == F1).all():
                raise SystemExit(f"Q564_REFUSED: {i} is not the source mesh")
            out[i] = q560.between(reg, V, sp.vid(l), sp.vid(u), "blend")
    return out


def scale_note(t, ra, rv):
    """the Q250 sentence gives the area / volume ratio to the source: multiply by the change of this step"""
    f = lambda r: (lambda m: m.group(1) + f"{float(m.group(2)) * r:.3f}")  # noqa: E731
    t = re.sub(r"(surface area x)(\d+\.\d+)", f(ra), t, count=1); return re.sub(r"(enclosed volume x)(-?\d+\.\d+)", f(rv), t, count=1) if rv else t


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--male"); ap.add_argument("--check", action="store_true"); ap.add_argument("--report")
    a = ap.parse_args(argv); d = Path(a.src).resolve() / "viewer_base_female"
    male = next(p for p in ([Path(a.male)] if a.male else [d.parent / "viewer_zan_atlas", REPO / "build/q309/viewer_zan_atlas"]) if p.is_dir())
    if "/build/" in str(d) + "/" and not a.check:
        raise SystemExit("Q564: refusing to write into build/")
    E, blob, man, files = sp.load(d); S, sblob, _, _ = sp.load(male)
    C = sp.column(E, blob, ["t3", "t4"] + sp.MOVED + ["l5", "s1"]); g = {u: sp.gap(C[u], C[l])[3] for u, l in zip(sp.UP_OF, sp.LOW_OF)}; bad = [u for u in g if abs(g[u] - sp.HER_GAP[u]) > 1.5]
    if a.check:
        print("gaps", {k: round(v, 2) for k, v in g.items()}); print("Q564_OK" if not bad else f"Q564_WRONG {' '.join(bad)}"); return int(bool(bad))
    if "Q564:" in ((E["zan_vertebra_t9"].get("rec") or {}).get("procedural_badge") or "") or not bad:
        print("Q564_NOTHING_TO_DO"); return 0
    M, info = sp.motions(E, blob, C); blob2 = bytearray(blob); man2 = dict(man, meshes=[dict(m) for m in man["meshes"]]); E2 = {m["id"]: m for m in man2["meshes"]}
    U = soft_field(E, blob, M); new = {i: dec(E[i], blob)[0] + u for i, u in U.items()}
    for i, (R, t) in M.items():
        new[i] = dec(E[i], blob)[0] @ R.T + t
    for i, V in new.items():
        put(E2[i], blob2, V)
    shaped, shape_rep = keep_shape(E, blob, {i: new[i] for i in U}, E2, blob2); print("fold before, carried, kept shape, width:", shape_rep)
    for i, V in shaped.items():
        put(E2[i], blob2, V)
    fill = refill(S, sblob, E2, blob2, discs(E2))
    for i, V in fill.items():
        put(E2[i], blob2, V)
    add, rep = info["add"], {}; page = q560.Body(E2, blob2, [i for i, m in E2.items() if m["sys"] == "bone"])
    for i in {**new, **fill}:
        V, F = dec(E[i], blob); W = dec(E2[i], blob2)[0]; u = np.linalg.norm(W - V, axis=1); mv, mx = float(u.mean()), float(u.max()); m = E2[i]; r = m["rec"] = dict(m.get("rec") or {"name": m["name"]})
        A0, A1, v0, v1 = q560.area(V, F), q560.area(W, F), q560.volume(V, F), q560.volume(W, F); rep[i] = dict(sys=m["sys"], mean_mm=round(mv, 2), max_mm=round(mx, 2), area=round(A1 / max(A0, 1e-9), 3))
        if mx >= .05 and Q560_NOW.search(r.get("procedural_badge") or ""):      # the card of Q560 states the volume and the depth of the mesh: of the mesh as it is now
            r["procedural_badge"] = Q560_NOW.sub(lambda h: f"{h.group(1)}{abs(v1):.3f}{h.group(2)}{round(max(0.0, float(page.depth(W).max())), 2)} mm", r["procedural_badge"], count=1)
        if mx < 0.5:
            continue
        if i in fill:
            u_ = next(k for k, v in discs(E2).items() if i in v); l_ = sp.LOW_OF[sp.UP_OF.index(u_)]
            t = (f"Q564: RULE-BASED / our convention: the space {u_.upper()}/{l_.upper()} of this page was {info['now'][u_]:.1f} mm high and is {info['goal'][u_]:.1f} mm now = {sp.HER_GAP[u_]:.1f} mm, measured in the "
                 f"CT of the woman the skeleton comes from, + {add:.2f} mm, the same remainder at the 13 levels T4/5 - L4/5 (she has six lumbar vertebrae, the model five in the same length); error about 1 mm. "
                 f"The shape is the source mesh, carried by the registrations of the two vertebrae and blended in a straight line: volume {v0:.3f} -> {v1:.3f} cm3; it fills the space and is not a measured outline.")
        elif i in M:
            what = "slid along the curve of the column as one rigid body" if "vertebra" in i else "moved with its vertebra as one rigid body (how far the front end follows is part of the rule)"
            t = (f"Q564: RULE-BASED / our convention: this bone {what}: mean {mv:.1f} mm, max {mx:.1f} mm; size and shape unchanged. Reason: the woman the skeleton comes from has six "
                 f"lumbar vertebrae and the model five, so the spaces T12/L1 - L2/3 were two to three times too high and T4/5 - T11/12 too low (T5/6: {info['now']['t5']:.1f} mm). Each space is now her own CT space + "
                 f"{add:.2f} mm (error about 1 mm); the length of the column, head and pelvis are unchanged.")
        else:
            t = f"Q564: carried with the vertebrae and ribs when their spacing was corrected (rule-based / our convention: smooth field, bone-bound parts move with their bone): mean {mv:.1f} mm, max {mx:.1f} mm."
            if r.get("build_note"):
                r["build_note"] = scale_note(r["build_note"], A1 / max(A0, 1e-9), v1 / v0 if abs(v0) > 1e-3 and .3 < v1 / v0 < 3 else 0)
        if i in fill and r.get("build_note"):
            s = dict(area_cm2=q560.area(*dec(S[i], sblob)), volume_cm3=abs(q560.volume(*dec(S[i], sblob)))); r["build_note"] = q560.refresh_ratios(r["build_note"], s, dict(area_cm2=A1, volume_cm3=abs(v1)))
        r["procedural_badge"] = (r["procedural_badge"].rstrip().rstrip("|").rstrip() + " || " if r.get("procedural_badge") else "") + t
    blob2 = bytes(blob2); off, changed = 0, []
    for f in files:
        raw = base64.b64decode((d / f["path"]).read_bytes()); n = blob2[off:off + len(raw)]; off += len(raw)
        if n != raw:
            (d / f["path"]).write_bytes(base64.b64encode(n)); changed.append(f["path"])
    for p in pages_of(d, stem_of(d)):
        s = p.read_text(encoding="utf-8"); old = LIT["manifest"].search(s).group(1); assert old == ser_manifest(man), f"{p.name}: another manifest"
        p.write_text(s.replace(old, ser_manifest(man2), 1), encoding="utf-8"); changed.append(p.name)
    if a.report:
        out = dict(round="Q564", page="viewer_base_female", her_ct_gap_mm=sp.HER_GAP, remainder_mm=round(add, 3), gap_before_mm={k: round(v, 2) for k, v in info["now"].items()},
                   gap_goal_mm={k: round(v, 2) for k, v in info["goal"].items()}, slide_mm={k: round(float(v), 2) for k, v in info["slide"].items()},
                   motion={i: dict(R=np.round(R, 7).tolist(), t=np.round(t, 4).tolist()) for i, (R, t) in M.items()}, kept_shape=shape_rep, structures=rep)
        Path(a.report).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"Q564_SPACED {len(M)} bones, {len(fill)} discs and nuclei, {len(U)} other meshes: " + " ".join(changed)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
