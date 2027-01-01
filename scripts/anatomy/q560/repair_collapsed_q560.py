#!/usr/bin/env python3
"""Q560: give the flattened / inside-out meshes of Base · Female their source shape back.

    python3 scripts/anatomy/q560/repair_collapsed_q560.py --src <root with viewer_base_female, patched IN PLACE> [--male DIR] [--only id,id] [--check] [--report out.json]

Found: Q250 put every bone of this page on the female skeleton by its OWN similarity (rotation, one scale, shift) and carried the soft parts with a field that (a) moves a vertex
within 1.5 mm of a bone with that bone and (b) pushes every vertex that ends inside a bone 0.4 mm out of it, one by one. Where two bones came closer together than in the source
(thoracic vertebrae T4-T12, clavicle / acromion, clavicle / sternum, condyle / fossa, humerus / scapula) the two walls of a part in between were pushed onto or through each other;
small parts beside a bone (lymph nodes, thin nerves and vessels) had one wall pushed onto the other. Test used: the share of the surface whose inward ray meets a wrongly facing
wall first ("fold"): 0 in the source meshes, 0.1 - 0.6 here.

The source mesh of each structure is the same Z-Anatomy mesh on Base · Male (same vertices, same triangles). Registrations are READ BACK from the page: every rigid bone is an exact
similarity image of its source (< 0.01 mm, asserted), no parameter is fitted by hand. Rules (PLAN):
  one     every vertex through ONE bone's similarity (the part is attached to that bone);
  blend   x -> (1 - h) S_a(x) + h S_b(x), h = one straight-line (linear) function over the part, 0 at bone a and 1 at bone b. The sacrum is not a rigid image: its own displacement
          (Gaussian mean of its vertices, 4 mm) stands for S;
  place   the same with h = the vertex' relative place between the two bones in the source (d_a / (d_a + d_b)); place3: that h smoothed over 3 mm;
  tube    thin nerve / vessel on its PRESENT course: source shape through a smooth field of local rotations and shifts fitted to the
          mesh itself (Gaussian 2 - 6 mm, outliers down-weighted), at the one scale of the nearest bone's registration;
  nodes   lymph nodes: a node that is folded, flattened or torn out is the source node again (nearest bone's rotation and scale) at the median position of its vertices.
"blend", "place" and "tube" are our convention, not a measurement: the card says "rule-based", with the volume and the error. Nothing is sculpted; a mesh is written only if it
is broken now, comes out unfolded and no deeper in the bones (guards in `judge`; the structures in PLAN that fail one are reported and left alone). Discs are NOT touched: they fill the space between this page's vertebrae.
Triangles, vertex order, ids, byte offsets and the pose rig stay; only the positions of the listed meshes, their min / span and their card text change. Refuses to write under build/."""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import trimesh
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q340"))
from conform_palm_q340 import LIT, dec, pages_of, read_page, ser_manifest, stem_of  # noqa: E402

T = [f"t{i}" for i in range(4, 13)]
PLAN = {f"zan_nucleus_pulposus_{a}_{b}": ("blend", f"zan_vertebra_{b}", f"zan_vertebra_{a}") for a, b in zip(T[:-1], T[1:])}
PLAN["zan_nucleus_pulposus_l5_s1"] = ("blend", "sacrum", "zan_vertebra_l5")
for s in "lr":
    PLAN.update({
        f"zan_articular_disc_of_acromioclavicular_joint_{s}": ("blend", f"clavicle_{s}", f"scapula_{s}"),
        f"zan_articular_capsule_of_acromioclavicular_joint_{s}": ("blend", f"clavicle_{s}", f"scapula_{s}"),
        f"zan_articular_disc_of_temporomandibular_joint_{s}": ("blend", "mandible", f"temporal_{s}"),
        f"zan_articular_capsule_of_temporomandibular_joint_{s}": ("blend", "mandible", f"temporal_{s}"),
        f"zan_lateral_temporomandibular_ligament_{s}": ("place", "mandible", f"temporal_{s}"),
        f"zan_stylomandibular_ligament_{s}": ("place3", "mandible", f"temporal_{s}"),
        f"subacromial_subdeltoid_bursa_{s}": ("place", f"humerus_{s}", f"scapula_{s}"),
        f"glenoid_labrum_{s}": ("place", f"scapula_{s}", f"humerus_{s}"),
        f"zan_cuneometatarsal_interosseous_ligaments_{s}": ("one", f"cuneiform_intermediate_{s}"),
    })
PLAN["sternoclavicular_ligament_l"] = ("one", "clavicle_l")
PLAN["sternoclavicular_ligament_r"] = ("place3", "clavicle_r", "sternum")
NODES = ["anterior_axillary_nodes_l", "anterior_axillary_nodes_r", "anterior_inferior_jugular_nodes_l", "brachiocephalic_nodes", "infraclavicular_nodes_l", "infraclavicular_nodes_r",
         "intercostal_nodes_l", "intercostal_nodes_r", "lateral_sacral_nodes_l", "lateral_sacral_nodes_r", "median_sacral_nodes", "prepericardial_nodes", "superficial_parotid_nodes_l",
         "superficial_parotid_nodes_r", "superior_gluteal_nodes_l", "superior_gluteal_nodes_r", "supratrochlear_nodes_l", "infra_auricular_nodes_l", "infra_auricular_nodes_r"]
PLAN.update({"zan_" + n: ("nodes",) for n in NODES})
TUBES = """
oculomotor_n_l oculomotor_n_r trochlear_n_l trochlear_n_r ulnar_n_l ulnar_n_r zan_costotransverse_ligament_l zan_costotransverse_ligament_r
zan_descending_branch_of_lateral_circumflex_femoral_artery_l zan_descending_branch_of_lateral_circumflex_femoral_artery_r zan_facial_nerve_vii_l zan_facial_nerve_vii_r
zan_inferior_subscapular_nerve_l zan_inferior_subscapular_nerve_r zan_internal_thoracic_veins_l zan_internal_thoracic_veins_r zan_meningeal_branch_of_maxillary_nerve_l
zan_meningeal_branch_of_maxillary_nerve_r zan_posterior_branch_of_medial_antebrachial_cutaneous_nerve_l zan_posterior_branch_of_medial_antebrachial_cutaneous_nerve_r
zan_posterior_circumflex_humeral_vein_l zan_posterior_circumflex_humeral_vein_r zan_posterior_septal_branches_of_sphenopalatine_artery_l
zan_posterior_septal_branches_of_sphenopalatine_artery_r zan_superficial_branch_of_transverse_cervical_artery_l zan_superficial_branch_of_transverse_cervical_artery_r
zan_superficial_temporal_veins_l zan_superficial_temporal_veins_r zan_superior_subscapular_nerve_l zan_superior_subscapular_nerve_r zan_sympathetic_trunk_l
zan_sympathetic_trunk_r zan_trigeminal_nerve_v_l""".split()
PLAN.update({n: ("tube",) for n in TUBES})
NON_RIGID = ("sacrum", "coccyx", "hip_bone_l", "hip_bone_r")
TINY = ("oa_", "malleus", "incus", "stapes")


# ------------------------------------------------------------------ geometry
def volume(V, F):
    a = V[F] - V.mean(0)
    return float(np.einsum("ij,ij->i", a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() / 6000)


def area(V, F):
    a = V[F]
    return float(np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1).sum() / 200)


def fold(V, F):
    """(share of the area whose inward ray first meets a wall that faces the wrong way, median inward thickness in mm). Winding as stored; an outward source gives 0."""
    t = trimesh.Trimesh(V, F, process=False); n, a = t.face_normals, t.area_faces; ok = np.where(a > 1e-7)[0]
    if not len(ok):
        return 1.0, 0.0
    c = t.triangles_center[ok] - n[ok] * 1e-3
    loc, ri, ti = t.ray.intersects_location(c, -n[ok], multiple_hits=True); k = ti != ok[ri]; loc, ri, ti = loc[k], ri[k], ti[k]
    d = np.linalg.norm(loc - c[ri], axis=1); o = np.lexsort((d, ri)); first = o[np.unique(ri[o], return_index=True)[1]]
    hit = np.full(len(ok), -1); th = np.zeros(len(ok)); hit[ri[first]] = ti[first]; th[ri[first]] = d[first]
    good = (hit >= 0) & (np.einsum("ij,ij->i", -n[ok], n[hit]) > 0); w = a[ok]; g = np.where(hit >= 0)[0]
    if not len(g):
        return 1.0, 0.0
    s = g[np.argsort(th[g])]; cw = np.cumsum(w[s])
    return float(w[~good].sum() / w.sum()), float(th[s][np.searchsorted(cw, cw[-1] / 2)])


def similarity(A, B):
    a, b = A.mean(0), B.mean(0)
    U, s, Vt = np.linalg.svd((A - a).T @ (B - b)); D = np.array([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    Q = Vt.T @ np.diag(D) @ U.T; k = (s * D).sum() / ((A - a) ** 2).sum()
    return k, Q, b - k * Q @ a


def pieces(V, F):
    """connected pieces (vertices at one place are one vertex)"""
    u, inv = np.unique(V.round(3), axis=0, return_inverse=True); G = inv.reshape(-1)[F]
    A = sp.coo_matrix((np.ones(2 * len(G)), (np.r_[G[:, 0], G[:, 1]], np.r_[G[:, 1], G[:, 2]])), (len(u), len(u)))
    return sp.csgraph.connected_components(A, directed=False)[1][inv.reshape(-1)]


class Body:
    """the bones of one page: inside depth of points (+ inside)"""

    def __init__(self, E, blob, ids):
        self.V = {i: dec(E[i], blob) for i in ids}; self.t = {}

    def mesh(self, b):
        if b not in self.t:
            self.t[b] = trimesh.Trimesh(*self.V[b], process=False)
        return self.t[b]

    def depth(self, P, bones=None):
        out = np.full(len(P), -9.0)
        for b, (W, _) in self.V.items():
            if (bones is not None and b not in bones) or b.startswith(TINY):
                continue
            k = np.where(((P >= W.min(0)) & (P <= W.max(0))).all(1))[0]
            if len(k):
                t = self.mesh(b); ins = t.contains(P[k]); j = k[ins]
                if len(j):
                    out[j] = np.maximum(out[j], trimesh.proximity.closest_point(t, P[j])[1])
        return out

    def outside(self, b, P):
        """distance to bone b, 0 inside it"""
        t = self.mesh(b); return trimesh.proximity.closest_point(t, P)[1] * ~t.contains(P)


class Registration:
    """S_b of every bone, read back from the page"""

    def __init__(self, src: Body, page: Body):
        self.s, self.p, self.c, self.worst = src, page, {}, 0.0

    def sim(self, b):
        if b not in self.c:
            A, B = self.s.V[b][0], self.p.V[b][0]; k, Q, t = similarity(A, B); e = float(np.linalg.norm(k * A @ Q.T + t - B, axis=1).max())
            if b not in NON_RIGID:
                if e > 0.01:
                    raise SystemExit(f"Q560_REFUSED: {b} is not the similarity image of its source any more ({e:.3f} mm)")
                self.worst = max(self.worst, e)
            self.c[b] = (k, Q, t)
        return self.c[b]

    def apply(self, b, x):
        if b in NON_RIGID:
            A, B = self.s.V[b][0], self.p.V[b][0]; d = np.linalg.norm(x[:, None] - A[None], axis=2); d -= d.min(1, keepdims=True)
            w = np.exp(-(d / 4.0) ** 2); return x + (w / w.sum(1, keepdims=True)) @ (B - A)
        k, Q, t = self.sim(b); return k * x @ Q.T + t

    def nearest(self, c):
        best = (1e9, None)
        for b, (W, _) in self.s.V.items():
            if not b.startswith(TINY) and ((c > W.min(0) - 60) & (c < W.max(0) + 60)).all():
                best = min(best, (float(np.linalg.norm(W - c, axis=1).min()), b))
        return best[1]


def between(reg, V, a, b, how):
    da, db = reg.s.outside(a, V), reg.s.outside(b, V); h = da / np.maximum(da + db, 1e-9)
    if how == "blend":
        X = np.c_[V - V.mean(0), np.ones(len(V))]; h = np.clip(X @ np.linalg.lstsq(X, h, rcond=1e-3)[0], 0, 1)
    elif how == "place3":
        d, j = cKDTree(V).query(V, k=min(24, len(V))); w = np.exp(-(d / 3.0) ** 2); h = (w * h[j]).sum(1) / w.sum(1)
    return (1 - h)[:, None] * reg.apply(a, V) + h[:, None] * reg.apply(b, V)


def tube(reg, V, W, lab, sig, it=6):
    U = W.copy()
    for c in np.unique(lab):
        J = np.where(lab == c)[0]
        if len(J) < 12:
            continue
        A, B = V[J], W[J]; k = reg.sim(reg.nearest(A.mean(0)))[0]; d, j = cKDTree(A).query(A, k=min(90, len(J))); w0 = np.exp(-(d / sig) ** 2) + 1e-6; r = np.ones(len(J))
        for _ in range(it):
            w = w0 * r[j]; w /= w.sum(1, keepdims=True); a, b = (w[..., None] * A[j]).sum(1), (w[..., None] * B[j]).sum(1); X, Y = A[j] - a[:, None], B[j] - b[:, None]
            u, _, vt = np.linalg.svd(np.einsum("nk,nki,nkj->nij", w, X, Y)); u[:, :, 2] *= np.sign(np.linalg.det(u @ vt))[:, None]
            R = np.einsum("nji,nkj->nik", vt, u)
            P = k * np.einsum("nij,nj->ni", R, A - a) + b; e = np.linalg.norm(P - B, axis=1); r = 1 / (1 + (e / max(0.15, np.median(e))) ** 2) ** 2
        U[J] = P
    return U


def nodes(reg, V, W, F, lab):
    U, done = W.copy(), 0
    for c in np.unique(lab):
        j = lab == c; G = (np.cumsum(j) - 1)[F[j[F[:, 0]]]]; v0 = volume(V[j], G)
        k, Q, _ = reg.sim(reg.nearest(V[j].mean(0))); X = k * (V[j] - V[j].mean(0)) @ Q.T
        vr = volume(W[j], G) / v0 / k ** 3; rad = np.linalg.norm(W[j] - W[j].mean(0), axis=1).max() / np.linalg.norm(X, axis=1).max()
        if fold(W[j], G)[0] <= 0.05 and 0.35 <= vr and rad <= 2.5:
            continue
        P = X + np.median(W[j] - X, axis=0)
        for _ in range(20):                                       # a node that ends in a bone leaves it as a whole, along one direction
            d = reg.p.depth(P); i = int(d.argmax())
            if d[i] <= 0:
                break
            b = max(reg.p.V, key=lambda q: reg.p.depth(P[i:i + 1], [q])[0]); q = trimesh.proximity.closest_point(reg.p.mesh(b), P[i:i + 1])[0][0]; n = q - P[i]
            P = P + n * (1 + 0.1 / max(np.linalg.norm(n), 1e-6))
        U[j] = P; done += 1
    return U, done


# ------------------------------------------------------------------ one structure
def measure(body, V, F):
    f, th = fold(V, F); d = body.depth(np.vstack([V, V[F].mean(1)]))
    return dict(volume_cm3=round(volume(V, F), 4), area_cm2=round(area(V, F), 3), fold=round(f, 3), thickness_mm=round(th, 2), in_bone_share=round(float((d > 0.3).mean()), 3),
                in_bone_max_mm=round(max(0.0, float(d.max())), 2), in_bone_mean_mm=round(float(np.maximum(d, 0).mean()), 3))


def judge(src, now, new, broken_nodes=None):
    """reasons NOT to write"""
    r = []
    if src["fold"] > 0.05:
        r.append("the source mesh itself is folded")
    if not broken_nodes and now["fold"] < 0.05 and now["volume_cm3"] / now["area_cm2"] > 0.7 * src["volume_cm3"] / src["area_cm2"]:
        r.append("not broken on this page")
    if broken_nodes == 0:
        r.append("not broken on this page")
    if new["fold"] > 0.05 + 2 * src["fold"]:
        r.append(f"still folded ({new['fold']})")
    if broken_nodes is None and new["volume_cm3"] <= 0.95 * now["volume_cm3"] and new["volume_cm3"] < 0.7 * src["volume_cm3"]:
        r.append("not fuller than now")
    if new["in_bone_mean_mm"] > now["in_bone_mean_mm"] + 0.07 or new["in_bone_max_mm"] > max(now["in_bone_max_mm"], src["in_bone_max_mm"]) + 0.5:
        r.append("deeper in the bones")
    return r


def note(plan, src, now, new, name):
    k, v0 = plan[0], f"{now['volume_cm3']:.3f}"
    head = (f"Q560: an earlier step of this project (Q250, the change to the female skeleton) had pushed the walls of this mesh onto or through each other "
            f"({v0} cm3{', inside out' if now['volume_cm3'] < 0 else ''}; {round(100 * now['fold'])} % of its surface folded). ")
    if k == "one":
        body = (f"It is the source shape again: every vertex of the source mesh through ONE transform, the registration of the {name(plan[1])} on this page (rotation, one scale, shift); "
                "no vertex was moved on its own. ")
    elif k == "nodes":
        body = (f"RULE-BASED / our convention: {plan[1]} of its nodes that were folded, flat or torn out are the source nodes again (size and rotation of the nearest bone's registration), each at the "
                "middle (median) of where its vertices lay; the position of such a node is uncertain by about its own size (2 - 5 mm). The other nodes are unchanged. ")
    elif k == "tube":
        body = ("RULE-BASED / our convention: the source mesh on the course this structure has on this page, through a smooth field of rotations and shifts fitted to the mesh itself, at the "
                "one scale of the nearest bone; the course is not new information, the cross-section is the source's. ")
    else:
        body = (f"RULE-BASED / our convention: the source mesh, each part carried by the registrations of the {name(plan[1])} and the {name(plan[2])} on this page and blended between them"
                f"{' in a straight line' if k == 'blend' else ' by its relative place between the two bones'}; the space between the two bones is narrower or wider here than in the source, so the "
                "thickness follows that space and is not a measured one. ")
    return head + body + (f"Volume now {new['volume_cm3']:.3f} cm3 (source mesh, a male body: {src['volume_cm3']:.3f}); deepest point in a bone {new['in_bone_max_mm']} mm "
                          f"(source {src['in_bone_max_mm']}, before {now['in_bone_max_mm']}).")


def refresh_ratios(txt, src, new):
    """the Q250 sentence on the card gives the surface / volume ratio to the source: keep it true"""
    txt = re.sub(r"surface area x[\d.]*\d", f"surface area x{new['area_cm2'] / src['area_cm2']:.3f}", txt, count=1)
    return re.sub(r"enclosed volume x-?[\d.]*\d", f"enclosed volume x{new['volume_cm3'] / src['volume_cm3']:.3f}", txt, count=1)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--male", help="viewer_zan_atlas dir with the source meshes (default: beside --src, else build/q309)")
    ap.add_argument("--only"); ap.add_argument("--check", action="store_true"); ap.add_argument("--report")
    a = ap.parse_args(argv)
    d = Path(a.src).resolve() / "viewer_base_female"
    male = next(p for p in ([Path(a.male)] if a.male else [d.parent / "viewer_zan_atlas", REPO / "build/q309/viewer_zan_atlas"]) if p.is_dir())
    if "/build/" in str(d) + "/" and not a.check:
        raise SystemExit("Q560: refusing to write into build/")
    stem = stem_of(d); man, blob, files = read_page(d, stem); E = {m["id"]: m for m in man["meshes"]}
    sman, sblob, _ = read_page(male, stem_of(male)); S = {m["id"]: m for m in sman["meshes"]}
    ids = [i for i, m in E.items() if m["sys"] == "bone" and i in S and S[i]["vc"] == m["vc"]]
    src, page = Body(S, sblob, ids), Body(E, blob, ids); reg = Registration(src, page)
    nice = lambda i: re.sub(r" \((left|right)\)$", "", E[i]["name"]).lower()  # noqa: E731
    rep, new_v, broken = {}, {}, 0
    for i, plan in PLAN.items():
        if (a.only and i not in a.only.split(",")) or i not in E:
            continue
        V, F = dec(S[i], sblob); W, F1 = dec(E[i], blob)
        if len(V) != len(W) or not (F == F1).all():
            rep[i] = dict(rule=plan[0], left=["the source mesh has other vertices or triangles"]); continue
        if "Q560:" in ((E[i].get("rec") or {}).get("procedural_badge") or ""):
            rep[i] = dict(rule=plan[0], left=["already repaired"]); continue
        if volume(V, F) < 0:                                      # some mirrored source meshes are stored with the winding inward; measured the right way round, stored as they are
            F = F[:, ::-1]
        ms, mw = measure(src, V, F), measure(page, W, F); lab = pieces(V, F); k = plan[0]; cands = []
        if k == "one":
            cands = [(plan, reg.apply(plan[1], V))]
        elif k == "nodes":
            U, n = nodes(reg, V, W, F, lab); cands = [(("nodes", n), U)]
        elif k == "tube":
            cands = [(plan + (s,), tube(reg, V, W, lab, s)) for s in (2.0, 3.0, 4.0, 6.0)]
        else:
            cands = [(plan, between(reg, V, *plan[1:], k))]
        best = None
        for p, U in cands:
            mu = measure(page, U, F); why = judge(ms, mw, mu, p[1] if k == "nodes" else None)
            if best is None or (bool(why), -mu["volume_cm3"]) < (bool(best[3]), -best[2]["volume_cm3"]):
                best = (p, U, mu, why)
        p, U, mu, why = best; mv = np.linalg.norm(U - W, axis=1)
        rep[i] = dict(rule=k, bones=[x for x in p[1:] if isinstance(x, str)], source=ms, before=mw, after=mu, moved_mm=dict(mean=round(float(mv.mean()), 2), max=round(float(mv.max()), 2)))
        if k == "nodes":
            rep[i]["nodes_replaced"] = p[1]
        if why:
            rep[i]["left"] = why
        else:
            new_v[i] = (U, p, ms, mw, mu)
        broken += "not broken on this page" not in why
        print(f"{'LEAVE ' if why else 'REPAIR'} {i[:60]:60s} {k:6s} M {ms['volume_cm3']:.3f} | {mw['volume_cm3']:.3f} fold {mw['fold']:.2f} bone {mw['in_bone_max_mm']}/{mw['in_bone_mean_mm']} -> "
              f"{mu['volume_cm3']:.3f} fold {mu['fold']:.2f} bone {mu['in_bone_max_mm']}/{mu['in_bone_mean_mm']} {'; '.join(why)}", flush=True)
    out = dict(round="Q560", page="viewer_base_female", source=str(male.name), worst_bone_registration_mm=round(reg.worst, 4), structures=rep)
    if a.report:
        Path(a.report).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    if a.check:
        print(f"Q560_{'BROKEN ' + str(len(new_v)) if new_v else 'OK'}"); return 1 if new_v else 0
    if not new_v:
        print("Q560_NOTHING_TO_DO"); return 0
    blob2 = bytearray(blob); man2 = dict(man, meshes=[dict(x) for x in man["meshes"]])
    for m in man2["meshes"]:
        if m["id"] not in new_v:
            continue
        U, p, ms, mw, mu = new_v[m["id"]]; lo = np.round(U.min(0), 3) - 0.001; span = np.round(U.max(0) + 0.001 - lo, 3)
        q = np.clip(np.round((U - lo) / span * 65535), 0, 65535).astype("<u2").tobytes(); assert len(q) == m["vc"] * 6
        blob2[m["vo"]:m["vo"] + len(q)] = q; m["min"], m["span"] = [round(float(x), 3) for x in lo], [round(float(x), 3) for x in span]
        r = m["rec"] = dict(m.get("rec") or {"name": m["name"]}); t = note(p, ms, mw, mu, nice)
        for f in ("build_note", "procedural_badge"):
            if r.get(f) and "Q250 female skeleton" in r[f]:
                r[f] = refresh_ratios(r[f], ms, mu)
        r["procedural_badge"] = (r["procedural_badge"].rstrip() + " || " if r.get("procedural_badge") else "") + t
        assert np.abs(dec(m, blob2)[0] - U).max() < 0.005
    blob2 = bytes(blob2); off, changed = 0, []
    for f in files:
        raw = base64.b64decode((d / f["path"]).read_bytes()); new = blob2[off:off + len(raw)]; off += len(raw)
        if new != raw:
            (d / f["path"]).write_bytes(base64.b64encode(new)); changed.append(f["path"])
    for p in pages_of(d, stem):
        s = p.read_text(encoding="utf-8"); old = LIT["manifest"].search(s).group(1); assert old == ser_manifest(man), f"{p.name}: another manifest"
        p.write_text(s.replace(old, ser_manifest(man2), 1), encoding="utf-8"); changed.append(p.name)
    print(f"Q560_REPAIRED {len(new_v)} meshes: " + " ".join(changed)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
