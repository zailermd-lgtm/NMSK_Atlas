#!/usr/bin/env python3
"""Q516 verifier (data level): the per-vertex skin labels of both Base pages against this body's geometry.

Checks, per page:
  1. every skin mesh of the page has labels, vc matches the page, no vertex unlabelled (255) in either layer;
  2. every ISNCSCI key sensory point (28) carries its own dermatome, right side and the mirrored left side;
  3. continuity: no island (connected same-label patch, mesh edges + seam links) smaller than MIN_AREA mm2 in either layer;
  4. left / right symmetry: >= 97 % of right-side vertices carry the label of their mirrored left twin (both layers);
  5. hand and foot cutaneous rules at points located on the bones (median 3 1/2 palmar, ulnar 1 1/2, dorsum split on the middle-finger axis (Sulaiman 2015),
     median dorsal finger tips, sole: medial calcaneal / medial plantar / lateral plantar, dorsum: superficial / deep fibular, sural, saphenous).

  6. Q541: S2 and S3 both on the genital skin, the genital branch there on both sides, dorsal rami >= 25 % of the scapular region, curved trunk borders.
  7. Q552: popliteal fossa = posterior femoral cutaneous n. / S2; the subcostal strip in front is one unbroken patch per side.

    python3 scripts/anatomy/q516/verify_skin_q516.py [--src /abs/build/q309]   -> Q516_SKIN_OK / Q516_SKIN_FAIL n
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_q516 as Q  # noqa: E402

MIN_AREA = 150.0
PLANTAR_SURF = ("sole", "medial_part_of_longitudinal_arch_of_foot", "lateral_part_of_longitudinal_arch_of_foot", "proximal_transverse_arch_of_foot",
                "distal_transverse_arch_of_foot", "plantar_surfaces_of_digits_of_foot")
bad = 0


def ok(cond, msg):
    global bad
    print(("  OK   " if cond else "  FAIL ") + msg, flush=True)
    if not cond:
        bad += 1


def dec(b):
    return np.frombuffer(base64.b64decode(b), np.uint8)


def main():
    a = sys.argv[1:]
    src = Path(a[a.index("--src") + 1]) if "--src" in a else Q.REPO / "build/q309"
    for key in Q.PAGES:
        print(key, flush=True)
        d = json.loads(Path(str(Q.OUT).format(page=key)).read_text(encoding="utf-8"))
        P = Q.load_page(src, key)
        B = Q.Body(key, P)
        skin_ids = sorted(k for k, v in P.items() if v["sys"] == "skin")
        ok(sorted(k for k in d["meshes"] if not d["meshes"][k].get("ill")) == skin_ids, f"labels for every skin mesh ({len(skin_ids)})")
        # Q520: the Female page's illustrative nipples carry T4 and an intercostal (T3-T6) cutaneous branch; the areola tint is on the breast skin
        ill = {k: v for k, v in d["meshes"].items() if v.get("ill")}
        if key == "base_f":
            nl = {k: (d["derm_levels"][dec(v["d"])[0]], d["cut_nerves"][dec(v["c"])[0]], v["vc"] == len(P[k]["V"])) for k, v in ill.items()}
            ok(sorted(ill) == ["nipple_l", "nipple_r"] and all(x[0] == "T4" and x[1] in ("intercostal_cut", "intercostal_lat_cut") and x[2] for x in nl.values()),
               f"Female nipples drawn in the skin layers: T4 + an intercostal cutaneous branch, vc matches ({nl})")
            ta = {k: int((dec(v["t"]) >= 128).sum()) for k, v in d["meshes"].items() if "t" in v and not v.get("ill")}
            ok(all(any(n > 40 for k, n in ta.items() if k.endswith(sd)) for sd in "lr"), f"areola tint on the breast skin, both sides ({ta})")
        else:
            ok(not ill and not any("t" in v for v in d["meshes"].values()), "Male page: no illustrative meshes, no tint")
        derm = np.concatenate([dec(d["meshes"][k]["d"]) for k in B.ids])
        cut = np.concatenate([dec(d["meshes"][k]["c"]) for k in B.ids])
        vcok = all(d["meshes"][k]["vc"] == len(P[k]["V"]) == len(dec(d["meshes"][k]["d"])) for k in B.ids)
        ok(vcok, "vertex counts match the page")
        ok(int((derm == 255).sum()) == 0 and int((cut == 255).sum()) == 0, f"every one of {B.n} vertices has a dermatome and a nerve")
        names_d, names_c = d["derm_levels"], d["cut_nerves"]
        # 2. key points (located again here, independently of the stored indices)
        B.axial(); B.upper(); B.lower()
        kp = B.key_points()
        wrong = {lv: names_d[derm[i]] for lv, i in kp.items() if names_d[derm[i]] != lv}
        wl = {}
        for lv, i in kp.items():
            j = Q.mirror_v(B, i)
            if names_d[derm[j]] != lv:
                wl[lv] = names_d[derm[j]]
        ok(len(kp) == 28 and not wrong, f"28 key points carry their own level, right side ({len(kp)} located; wrong {wrong})")
        ok(not wl, f"key points, left side (mirrored twin) ({'wrong ' + str(wl) if wl else 'all 28'})")
        # 3. islands
        A, areas, tree = Q.graph(B)
        import scipy.sparse as sp
        import scipy.sparse.csgraph as cg
        r, c = A.nonzero()
        for nm, lab in (("dermatome", derm), ("cutaneous", cut)):
            same = lab[r] == lab[c]
            S = sp.coo_matrix((np.ones(same.sum()), (r[same], c[same])), shape=A.shape).tocsr()
            n, comp = cg.connected_components(S, directed=False)
            ca = np.bincount(comp, weights=areas, minlength=n)
            # an island = a small patch that touches another label (a small skin piece that is a whole mesh of its own, joined to nothing, is not)
            touch = np.zeros(n, bool); touch[comp[r[~same]]] = True
            isl = np.where((ca < MIN_AREA) & touch)[0]
            names = d["derm_levels"] if nm == "dermatome" else d["cut_nerves"]
            det = [f"{names[lab[comp == k][0]]}@{B.reg[comp == k][0]} {ca[k]:.0f}mm2" for k in isl[:6]]
            ok(len(isl) == 0, f"{nm}: {n} connected patches, {len(isl)} islands below {MIN_AREA:.0f} mm2 {det if det else ''}")
        # 4. symmetry
        R = np.where(B.V[:, 0] > 2)[0]; Lf = np.where(B.V[:, 0] < -2)[0]
        tl = cKDTree(B.V[Lf] * np.array([-1, 1, 1.0]))
        dd, jj = tl.query(B.V[R])
        m = dd < 3.0
        for nm, lab in (("dermatome", derm), ("cutaneous", cut)):
            agree = float((lab[R][m] == lab[Lf][jj[m]]).mean())
            ok(agree >= 0.97, f"{nm}: left / right agreement {agree * 100:.1f} % of {int(m.sum())} twin vertices")
        # 5. hand and foot rules
        up, ui = B.up, B.up_idx
        def hand(ray, ph, dorsal, across=None):
            msk = (up["ray"] == ray) & (up["ph"] == ph) & up["hand"] & ((up["side"] <= 0) if dorsal else (up["side"] > 0))
            if across is not None:
                msk &= (np.sign(up["r"] - ray) == across) & (np.abs(up["r"] - ray) > 0.1)
            return ui[msk]
        def share(ii, k):
            return float((cut[ii] == names_c.index(k)).mean()) if len(ii) else 0.0
        rules = [("palmar thumb", hand(1, 1, False), "median_digital"), ("palmar index", hand(2, 2, False), "median_digital"),
                 ("palmar middle", hand(3, 2, False), "median_digital"), ("palmar ring, radial half", np.concatenate([hand(4, 1, False, -1), hand(4, 2, False, -1)]), "median_digital"),
                 ("palmar ring, ulnar half", hand(4, 2, False, 1), "ulnar_superficial"), ("palmar little", hand(5, 2, False), "ulnar_superficial"),
                 ("dorsal thumb proximal phalanx", hand(1, 1, True), "superficial_radial"), ("dorsal index proximal phalanx", hand(2, 1, True), "superficial_radial"),
                 ("dorsal middle proximal, radial half", hand(3, 1, True, -1), "superficial_radial"),
                 ("dorsal middle proximal, ulnar half", hand(3, 1, True, 1), "dorsal_ulnar"),
                 ("dorsal ring proximal phalanx", hand(4, 1, True), "dorsal_ulnar"), ("dorsal little proximal phalanx", hand(5, 1, True), "dorsal_ulnar"),
                 ("dorsal index distal phalanx (median tip)", hand(2, 3, True), "median_digital"),
                 ("dorsal middle distal phalanx (median tip)", hand(3, 3, True), "median_digital"),
                 ("dorsal thumb distal phalanx (median nail bed)", hand(1, 3, True), "median_digital")]
        lo, li = B.lo, B.lo_idx
        def foot(cond):
            return li[cond & lo["foot"]]
        down = np.isin(B.reg[li], ["heel_region", "sole", "proximal_transverse_arch_of_foot"]) & (lo["side"] < 0)   # Q533: not the normal (double-sided foot skin)
        rules += [("heel, plantar", foot((lo["side"] < 0) & (lo["f"] < 0.18) & down), "medial_calcaneal"),
                  ("sole under the 1st-2nd metatarsal heads", foot((lo["side"] < 0) & (lo["f"] > 0.7) & (lo["f"] < 1.0) & (lo["r"] > 1.2) & (lo["r"] < 2.5)), "medial_plantar"),
                  ("sole under the 5th metatarsal head", foot((lo["side"] < 0) & (lo["f"] > 0.7) & (lo["f"] < 1.0) & (lo["r"] > 4.7) & (lo["r"] < 5.3)), "lateral_plantar"),
                  ("plantar hallux", foot((lo["side"] < 0) & (lo["ray"] == 1) & (lo["ph"] >= 1)), "medial_plantar"),
                  ("plantar 5th toe", foot((lo["side"] < 0) & (lo["ray"] == 5) & (lo["ph"] >= 1)), "lateral_plantar"),
                  ("dorsum, first web", foot((lo["side"] > 0) & (lo["r"] > 1.45) & (lo["r"] < 1.75) & (lo["f"] > 0.9) & (lo["f"] < 1.05)), "deep_fibular"),
                  ("dorsum over the 3rd metatarsal", foot((lo["side"] > 0) & (lo["r"] > 2.8) & (lo["r"] < 3.2) & (lo["f"] > 0.55) & (lo["f"] < 0.85)), "superficial_fibular"),
                  ("dorsal 5th toe, lateral side", foot((lo["side"] > 0) & (lo["ray"] == 5) & (lo["ph"] < 3) & (lo["r"] > 5.1)), "sural"),
                  ("lateral border, mid-foot", foot((lo["side"] == 0) & (lo["r"] > 4) & (lo["f"] > 0.4) & (lo["f"] < 0.7)), "sural"),
                  ("medial border, mid-foot", foot((lo["side"] == 0) & (lo["r"] < 2) & (lo["f"] > 0.35) & (lo["f"] < 0.6)), "saphenous")]
        for nm, ii, k in rules:
            s = share(ii, k)
            ok(len(ii) >= 3 and s >= 0.8, f"cut rule: {nm} -> {k} ({s * 100:.0f} % of {len(ii)} vertices)")
        # Q533: independent of the builder's own side test -- the atlas's named skin surfaces never carry these nerves (<= 1 % of vertices)
        never = [(PLANTAR_SURF, ("superficial_fibular", "deep_fibular", "saphenous")),
                 (("dorsum_of_foot", "metatarsal_region", "anterior_region_of_ankle"), ("medial_plantar", "lateral_plantar", "medial_calcaneal")),
                 (("popliteal_fossa",), ("lfcn", "infrapatellar")),
                 (("lateral_malleolus", "lateral_retromalleolar_region", "lateral_border_of_foot"), ("saphenous", "medial_calcaneal", "medial_plantar")),
                 (("medial_malleolus", "medial_retromalleolar_region", "medial_border_of_foot"), ("sural", "lateral_plantar")),
                 (("deltopectoral_triangle", "presternal_region", "infraclavicular_fossa"), ("intercostobrachial",)),
                 (("palm", "palmar_surfaces_of_digits_of_hand"), ("superficial_radial", "dorsal_ulnar")),
                 (("nail_plate", "perionyx", "dorsum_of_hand"), ("palmar_median", "palmar_ulnar"))]
        for regs, ks in never:
            for rg in regs:
                ii = np.where(B.reg == rg)[0]
                if not len(ii):
                    continue
                w = float(np.isin(np.array(names_c)[cut[ii]], ks).mean())
                ok(w <= 0.01, f"never: {rg} carries none of {', '.join(ks)} ({w * 100:.1f} % of {len(ii)} vertices)")
        # Q541: genital, scapular and trunk fields
        nd, nc = np.array(names_d)[derm], np.array(names_c)[cut]
        # Q552: the back of the knee (popliteal fossa = posterior femoral cutaneous n. / S2; what the lateral femoral cutaneous n. keeps of the
        # knee's posterior half lies in front of the limb's lateral line) and the unbroken subcostal strip in front
        ii = np.where(B.reg == "popliteal_fossa")[0]
        ok(float((nc[ii] == "pfcn").mean()) >= 0.98 and float((nd[ii] == "S2").mean()) >= 0.98, f"popliteal fossa: pfcn {(nc[ii] == 'pfcn').mean() * 100:.0f} %, S2 {(nd[ii] == 'S2').mean() * 100:.0f} % of {len(ii)} vertices")
        ii = np.where(B.reg == "posterior_region_of_knee")[0]; tk, th = B.leg_coords(ii); q = np.isin(nc[ii], ["lfcn", "infrapatellar"])
        ok(q.mean() <= 0.06 and (not q.any() or (np.abs(th[q]) <= 92).all()), f"posterior region of the knee: lateral femoral cutaneous / infrapatellar {q.mean() * 100:.1f} % of {len(ii)} vertices, none behind the lateral line (farthest back {np.abs(th[q]).max() if q.any() else 0:.0f} deg)")
        front = np.where((nc == "subcostal_cut") & (B.Vm[:, 2] > B.trunk_angle(np.arange(B.n))[1]))[0]
        for sd, q in (("right", B.V[front, 0] >= -1), ("left", B.V[front, 0] <= 1)):
            i = front[q]; nS, cS = cg.connected_components(A[i][:, i], directed=False); X = B.X[i]
            span = max((float(np.ptp(X[cS == k])) for k in range(nS)), default=0.0); want = B.L.asis[0] - 25
            ok(span >= want, f"subcostal (T12) strip in front, {sd}: unbroken over {span:.0f} mm from the mid-line (ASIS at {B.L.asis[0]:.0f} mm; Q541: 49 mm on the Male, 73 mm on the Female page)")
        gen = np.isin(B.reg, Q.GENITAL); ar = areas
        def sh(m, q):
            return float(ar[m & q].sum() / max(ar[m].sum(), 1e-9))
        ok(sh(gen, nd == "S2") >= 0.2 and sh(gen, nd == "S3") >= 0.05, f"genital / perineal skin: S2 {sh(gen, nd == 'S2') * 100:.0f} % and S3 {sh(gen, nd == 'S3') * 100:.0f} % both drawn")
        for sd, q in (("right", B.V[:, 0] > 0), ("left", B.V[:, 0] < 0)):
            for k in ("genitofemoral_genital", "ilioinguinal", "pudendal"):
                ok(sh(gen & q, nc == k) >= 0.02, f"genital skin, {sd}: {k} ({sh(gen & q, nc == k) * 100:.0f} % of its area)")
            s_ = sh((B.reg == "scapular_region") & q, nc == "dorsal_rami")
            ok(s_ >= 0.25, f"scapular region, {sd}: dorsal rami {s_ * 100:.0f} % of its area (Q533: 5 %)")
        cv = B.cut_curves(); ys = np.linspace(B.L.sp["L3"], B.L.sp["T2"], 12)
        wd = np.ptp(cv["dors"](ys)); wa = np.ptp(cv["ant"](np.linspace(B.L.ptub[1], B.L.rib[2], 12)))
        ok(wd > 20 and wa > 30, f"trunk borders are curves, not vertical lines (X range: dorsal rami {wd:.0f} mm, anterior | lateral branches {wa:.0f} mm)")
        ok(float(cv["dors"](ys).max()) < B.axilla[0], f"dorsal rami stay medial to the posterior axillary line ({float(cv['dors'](ys).max()):.0f} < {B.axilla[0]:.0f} mm)")
    print("Q516_SKIN_OK" if not bad else f"Q516_SKIN_FAIL {bad}", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
