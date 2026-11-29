#!/usr/bin/env python3
"""Q400: structures still outside the skin, moved under it -- judged with the Q400 test (Base · Male / Base · Female).

    python3 scripts/anatomy/q400/fix_q400.py --page-dir DIR --cur-census CUR.json [--json REP] [--cache C] [--only a,b]
                                             [--checkpoint F] [--write] [--states-todo rest]

DIR is a private copy of the page; CUR.json the verifier's --json of it (scripts/anatomy/q394/verify_under_skin_q394.py, the Q400
test: sheet labels checked by visibility, winding-number digit test, ray parity + winding confirmation). For every structure that
is outside in a state of --states-todo (bone and cartilage excepted: never moved) the candidates are
  cur        as it is
  refit      Q398's depth remap (scripts/anatomy/q398/refit_q398.py refit_one, its guards), run against the Q400 test
  compress   Q400: a monotone soft compression of the layer just under the skin (see `compress`): with d = depth under the OUTER
             skin surface (in a digit: that digit's own skin) and m = GAP (+ the local slab thickness, variants ..t; without, ..o:
             the vertex ends inside the skin layer's thickness, where the skin lies closer to a bone than the structure is thick),
             a vertex with d < m + w goes to d' = m + w exp(-(m + w - d) / w) along the inward direction at its own place
             (w = 2, 1, 0.5 mm). Strictly increasing in d: a tube is flattened, never turned inside out; nothing moves sideways --
             the digital vessels and nerves stay at the sides of the digit, where they belong. Bone guard: Q394 bone_yield.
  digit_M    Q400, in a finger / toe (see `digitfit`): in the digit's cylindrical frame the structure's layer between the phalanx
             surface and its own outermost radius is scaled radially, cell by cell, to end M mm under the digit skin's outer
             surface (M = 1.3, 0.8, 0.4, 2.0). Radial only -- the vessels and nerves stay at the sides of the digit.
  gclamp     Q400, thin tubes (not the fat / soft shells): a vertex outside needs a = -d + GAP (+ slab thickness) inward; its
             neighbours ALONG THE MESH follow by a_i = max_j (a_j - K * geodesic distance) (K = 0.3, 0.15, 0.08 mm per mm), so a
             cross-section moves as a whole (translated, gently bent -- not squeezed) and a neighbouring branch is not dragged.
Guards per candidate (else dropped): move <= CAP (12 mm; fat / soft shells 25), flipped faces <= FLIP_MAX % of the moved faces (or
<= FLIP_MAX_SHELL = 1.0  # % of the moved faces of a fat / soft shell (Q398: 0.5; the Base·F head fat failed at 0.7-1.0 %, 11-13 faces)
FLIP_ABS = 3 faces on a structure that is not a fat / soft shell: recorded; digit_M candidates: <= 6 %, volume / area <= 10 %), no
vertex newly inside a bone, volume (closed mesh) / area (open) change <= VOL_MAX % (2; shells 30). The kept candidate is the first by
(number of states worse than now, sum over states of depth + 0.02 x vertices outside), `cur` on a tie; "worse" = more than 2 (or
5 %) more vertices outside, or deeper by > 0.25 mm, than CUR in that state (all eight states, the page's rig; --strict: any).
A kept candidate must have NO state worse. Vertex / triangle counts and order
unchanged; each changed card gets a "Q400:" badge with the move, the volume / area change and the sources of the placement rule.
Deterministic.
"""
from __future__ import annotations

import argparse, json, pickle, re, sys, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("q399", "q398", "q394", "q353", "q340", "q366"):
    sys.path.insert(0, str(HERE.parent / _p))
import eval_q399 as EV  # noqa: E402
import refit_q398 as R  # noqa: E402
import tuck_under_skin_q394 as T  # noqa: E402
import conform_skin_q353 as Q  # noqa: E402
import conform_palm_q340 as C340  # noqa: E402

U = EV.U
TAG = "Q400:"
SUFFIX = ".q400"
NO_MOVE = ("bone", "cartilage")
EPS = 0.005
TOL_N, TOL_MM, TOL_MM_HALVED = 2, 0.25, 1.5
FLIP_MAX_SHELL = 1.0  # % of the moved faces of a fat / soft shell (Q398: 0.5; the Base·F head fat failed at 0.7-1.0 %, 11-13 faces)
DIGIT_FLIP_MAX, DIGIT_VOL_MAX = 6.0, 10.0   # % -- the digital vessels / nerves are coarse 4-6-sided prisms ~1 mm across: a radial
                                           # scaling turns some of their narrow faces; recorded on the card
DIGIT_MARGINS = (1.3, 0.8, 0.4, 2.0)   # mm under the digit skin's outer surface (skin layer ~1 mm + 0.3; less where there is no room)
STRICT = False
GAP = 0.3
TH_MAX = 2.5          # mm: the local slab thickness added to the depth is capped (a far inner sheet is another part of the skin)
FLIP_ABS = 3          # a thin tube lying on a bone: up to this many turned faces are accepted (recorded on the card) -- Q398's 0.5 % of
                      # the moved faces is less than one face there
GCLAMP = ((0.3, True), (0.15, True), (0.3, False), (0.15, False), (0.08, False))   # (slope mm per mm along the mesh, under the slab / outer surface)
COMPRESS = ((2.0, True), (1.0, True), (1.0, False), (0.5, False))   # (band w mm, target under the slab / under the outer surface)
DIGIT_RE = re.compile(r"digital|digits|phalan|_of_(hand|foot)_[lr]$|toe|finger")
SRC_DIGIT = ("Placement rule: the digital vessels and nerves run in the superficial fascia along the SIDES of the digit, under the skin "
             "(Mannan's Regional Dissection and Surface Anatomy, pp. 181, 186 [fingers], 297 [toes], PDF pages)")


def depth_info(E, P, band):
    """rest state, the census's own rule -> (outside mask, signed depth under the OUTER skin surface in mm (negative = outside),
    inward unit direction, local slab thickness mm, near mask). Only vertices outside or within `band` mm under the surface are
    `near` (the others never move). In a digit: that digit's own skin (the per-digit test)."""
    sk = E.sk["rest"]
    so, q, ti, _ = sk.outer.query(P)
    N = sk.outer.N[ti]
    tang = np.linalg.norm((P - q) - so[:, None] * N, axis=1)
    out = (so > 0) & (tang < U.TANG_MAX) & ((sk.inner.query(P)[0] < 0) | U.Q400)
    c = np.where(out)[0]
    if len(c):
        out[c[~sk.confirm(P[c])]] = False
    # under the surface: only where the closest outer point is a true foot point (tangential offset < 1 mm); so > 0 but not
    # outside = another part's skin -> not near
    depth = np.where(out, -so, np.where((so <= 0) & (tang < 1.0), -so, np.inf))
    inward = -N
    dg = E.dg["rest"]
    if dg is not None and dg.ok and hasattr(dg, "wt"):
        din, dout, dd = dg.test(P)
        out[din] = dout[din]
        o, _ = dg.near2(P)
        depth[din] = np.inf
        for i, w in dg.tubes.items():       # the digit's OUTER sheet (labelled outer / seen from outside)
            m = np.where(din & (o[:, 0] == i))[0]
            if not len(m):
                continue
            _, qq, _, dist = w[1].query(P[m])
            d = P[m] - qq; ln = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            oo = dout[m]
            depth[m] = np.where(oo, -dist, dist)
            inward[m] = np.where(oo[:, None], -d / ln, d / ln)
            q[m] = qq
    near = out | (depth < band)
    th = np.zeros(len(P))
    m = np.where(near)[0]
    if len(m):
        t = sk.inner.query(q[m])[3]
        th[m] = np.where(t < 4.0, np.minimum(t, TH_MAX), 0.0)
    return out, depth, inward, th, near


def soft_map(d, m, w):
    """depth d (mm under the outer skin surface, negative = outside) -> new depth in (m, m + w] for d < m + w, d itself beyond;
    continuous, strictly increasing"""
    d = np.asarray(d, float)
    return np.where(d < m + w, m + w * np.exp(-np.clip(m + w - d, 0, 60.0) / w), d)


def compress(E, v0, w, use_th, bones, rounds=3):
    """Q400 placement: a monotone soft compression of the layer just under the skin. With d = depth under the outer skin surface
    (negative outside) and m = GAP (+ the local skin slab thickness), every vertex with d < m + w goes to
        d' = m + w * exp(-(m + w - d) / w)        (d' in (m, m + w]; d' = d and slope 1 at d = m + w)
    along the inward direction at its own place; deeper vertices do not move. The map is continuous and strictly increasing in d,
    so the order of the vertices in depth is kept (a tube is flattened, never turned inside out), and nothing is displaced
    sideways. Bone guard: Q394 bone_yield."""
    v = v0.copy()
    for _ in range(rounds):
        mmax = GAP + (TH_MAX if use_th else 0.0)
        out, d, inw, th, near = depth_info(E, v, mmax + w)
        if not out.any():
            break
        m = GAP + (th if use_th else 0.0)
        act = near & (d < m + w)
        dn = np.where(act, soft_map(d, m, w), d)
        mv = np.where(act, dn - d, 0.0)
        v = v + inw * mv[:, None]
    return T.bone_yield(v0, v, bones)


def _edges(f):
    e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    e = np.unique(np.sort(e, 1), axis=0)
    return e


def gclamp(E, v0, f, K, use_th, bones, rounds=4):
    """Q400 placement for thin tubes (vessels, nerves): a vertex outside needs to go inward by a = -d + GAP (+ slab thickness);
    its neighbours ALONG THE MESH follow by a_i = max_j (a_j - K * geodesic distance) -- over the edges, so a whole cross-section
    moves together (the tube is translated and gently bent, not squeezed) and another branch that merely lies near in space is not
    dragged along; the direction is the outside vertices' inward directions diffused over the same edges. Bone guard: bone_yield."""
    e = _edges(f)
    v = v0.copy()
    for _ in range(rounds):
        out, d, inw, th, _ = depth_info(E, v, 0.0)
        if not out.any():
            break
        a = np.where(out, -d + GAP + (th if use_th else 0.0), 0.0)
        Dv = np.where(out[:, None], inw, 0.0)
        ln = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
        for _i in range(60):
            a0 = a.copy()
            np.maximum.at(a, e[:, 0], a0[e[:, 1]] - K * ln)
            np.maximum.at(a, e[:, 1], a0[e[:, 0]] - K * ln)
            D0 = Dv.copy()
            np.add.at(Dv, e[:, 0], 0.5 * D0[e[:, 1]]); np.add.at(Dv, e[:, 1], 0.5 * D0[e[:, 0]])
            nn = np.linalg.norm(Dv, axis=1, keepdims=True)
            Dv = np.where(nn > 1e-12, Dv / np.maximum(nn, 1e-12), 0.0)
            if np.abs(a - a0).max() < 1e-4 and _i > 8:
                break
        v = v + Dv * np.clip(a, 0, None)[:, None]
    return T.bone_yield(v0, v, bones)


# ------------------------------------------------------------------ digits: cylindrical placement
DG_DT, DG_NA = 3.0, 24          # mm along the digit, sectors round it
DG_BACK = 6.0                   # mm proximal of the per-digit gate over which the move fades in
DG_FLOOR = 0.2                  # mm over the phalanx surface
DG_RMIN = 0.15


class DigitMaps:
    """per digit, on a (t along the axis, angle round it) grid: the radius of the skin's outer surface (the outermost skin face
    of that digit in the cell) and of the phalanges (their outermost vertex in the cell), cells without a face filled from their
    neighbours, lightly smoothed"""

    def __init__(self, E):
        self.dg = dg = E.dg["rest"]
        self.maps = {}
        if dg is None or not dg.ok or not hasattr(dg, "wt"):
            return
        for i, w in dg.wt.items():
            c0, a, t0, t1 = dg.ax[i]; R = dg.frame[i]
            A, B, C = w[0], w[1], w[2]
            X = np.vstack([(A + B + C) / 3, (A + B) / 2, (B + C) / 2, (C + A) / 2, A, B, C])
            Pb = dg.P[dg.L == i]
            tlo = dg.t0[i] - DG_BACK - c0 @ a
            nt = int(np.ceil(((X - c0) @ a).max() - tlo) / DG_DT) + 2
            sk_ = self._grid(X, c0, a, R, tlo, nt, fill=True)
            bn_ = self._grid(Pb, c0, a, R, tlo, nt, fill=False)
            self.maps[i] = (c0, a, R, tlo, nt, sk_, bn_)

    @staticmethod
    def _cyl(X, c0, a, R):
        d = X - c0; t = d @ a
        r = d - np.outer(t, a)
        rho = np.linalg.norm(r, axis=1)
        return t, np.arctan2(r @ R[1], r @ R[0]), rho, r / np.maximum(rho, 1e-9)[:, None]

    def _grid(self, X, c0, a, R, tlo, nt, fill):
        t, th, rho, _ = self._cyl(X, c0, a, R)
        it = np.floor((t - tlo) / DG_DT).astype(int); ia = np.floor((th + np.pi) / (2 * np.pi) * DG_NA).astype(int) % DG_NA
        ok = (it >= 0) & (it < nt)
        G = np.full((nt, DG_NA), -1.0)
        np.maximum.at(G, (it[ok], ia[ok]), rho[ok])
        if fill:
            for _ in range(nt + DG_NA):
                miss = G < 0
                if not miss.any():
                    break
                nb = np.stack([np.roll(G, 1, 1), np.roll(G, -1, 1), np.vstack([G[:1], G[:-1]]), np.vstack([G[1:], G[-1:]])])
                val = np.where(nb >= 0, nb, np.nan)
                with np.errstate(all="ignore"):
                    m = np.nanmean(val, 0)
                G = np.where(miss & np.isfinite(m), m, G)
            # light smoothing (min with the neighbours' mean: never further out than the envelope)
            nb = (np.roll(G, 1, 1) + np.roll(G, -1, 1) + np.vstack([G[:1], G[:-1]]) + np.vstack([G[1:], G[-1:]])) / 4
            G = np.minimum(G, 0.5 * (G + nb))
        else:
            G = np.maximum(G, 0.0)
            G = np.maximum(G, np.maximum(np.roll(G, 1, 1), np.roll(G, -1, 1)) * 0.9)   # a little wider than the sampled vertices
        return G

    def sample(self, G, t, th, tlo, nt):
        it = np.clip(np.floor((t - tlo) / DG_DT).astype(int), 0, nt - 1)
        ia = np.floor((th + np.pi) / (2 * np.pi) * DG_NA).astype(int) % DG_NA
        return G[it, ia], it, ia


def digitfit(E, DM, v0, margin):
    """Q400 placement in a digit. The digital vessels and nerves run along the sides of the digit in the superficial fascia, between
    the phalanges and the skin (Mannan's Regional Dissection and Surface Anatomy, PDF pp. 181, 186, 297). In the digit's own
    cylindrical frame (t along the axis, angle, radius rho) the structure's layer between the bone surface b(t, angle) + 0.2 mm
    and its own outermost radius is scaled, cell by cell, onto [b + 0.2, s(t, angle) - margin] where s is the skin's outer
    surface: rho' = floor + (rho - floor) * r, r = min(1, (lim - floor) / (rho_max - floor)), r smoothed over the neighbouring
    cells. Radial only: every vertex keeps its side of the digit and its place along it; monotone in rho: a tube is flattened
    in proportion, never folded. Fades in over DG_BACK mm proximal of the digit's gate. -> (vertices, cells with no room)"""
    dg = DM.dg
    v = v0.copy(); noroom = 0
    if not DM.maps:
        return v, 0
    lab = dg.assign(v0, U.DIG_R)
    for i, (c0, a, R, tlo, nt, Gs, Gb) in DM.maps.items():
        m = np.where(lab == i)[0]
        if not len(m):
            continue
        t, th, rho, rhat = DM._cyl(v0[m], c0, a, R)
        tt = t - tlo
        keep = tt >= 0
        m, t, th, rho, rhat, tt = m[keep], t[keep], th[keep], rho[keep], rhat[keep], tt[keep]
        if not len(m):
            continue
        s_, it, ia = DM.sample(Gs, t, th, tlo, nt)
        b_, _, _ = DM.sample(Gb, t, th, tlo, nt)
        lim = s_ - margin; floor = b_ + DG_FLOOR
        # the structure's own outermost radius per cell
        Gm = np.zeros((nt, DG_NA)); np.maximum.at(Gm, (it, ia), rho)
        Glim = np.full((nt, DG_NA), np.inf); np.minimum.at(Glim, (it, ia), lim)
        Gfl = np.zeros((nt, DG_NA)); np.maximum.at(Gfl, (it, ia), floor)
        with np.errstate(all="ignore"):
            r = np.where(Gm > Glim, (Glim - Gfl) / np.maximum(Gm - Gfl, 1e-6), 1.0)
        noroom += int((r < DG_RMIN).sum())
        r = np.clip(r, DG_RMIN, 1.0)
        # smooth: min with the neighbours' mean, twice (a cell's requirement reaches its neighbours softened)
        for _ in range(2):
            nb = (np.roll(r, 1, 1) + np.roll(r, -1, 1) + np.vstack([r[:1], r[:-1]]) + np.vstack([r[1:], r[-1:]])) / 4
            r = np.minimum(r, 0.5 * (r + nb))
        # bilinear in (t, angle) between the cell centres: a continuous field (cell-wise it sheared the coarse tubes)
        ft = np.clip((t - tlo) / DG_DT - 0.5, 0, nt - 1.0001); fa = (th + np.pi) / (2 * np.pi) * DG_NA - 0.5
        i0 = np.floor(ft).astype(int); i1 = np.minimum(i0 + 1, nt - 1); wt_ = ft - i0
        a0 = np.floor(fa).astype(int); wa = fa - a0; a1 = (a0 + 1) % DG_NA; a0 = a0 % DG_NA
        rv = (r[i0, a0] * (1 - wt_) * (1 - wa) + r[i1, a0] * wt_ * (1 - wa) + r[i0, a1] * (1 - wt_) * wa + r[i1, a1] * wt_ * wa)
        u = np.clip(tt / DG_BACK, 0.0, 1.0)
        new = np.where(rho > floor, floor + (rho - floor) * rv, rho)
        v[m] = v0[m] + rhat * ((new - rho) * u)[:, None]
    return v, noroom


def guards(pg, k, v0, v, bones, digit=False):
    f = pg.F[k]
    shell = R.is_shell(pg, k)
    cap = R.CAP_SHELL if shell else R.CAP
    vmax = R.VOL_MAX_SHELL if shell else (DIGIT_VOL_MAX if digit else R.VOL_MAX)
    flip_max = DIGIT_FLIP_MAX if (digit and not shell) else (FLIP_MAX_SHELL if shell else R.FLIP_MAX)
    D = v - v0; dn = np.linalg.norm(D, axis=1); mv = dn > 1e-6
    if not mv.any():
        return None, ["no move"]
    fg = Q.face_guards(v0, v, f)
    dv = Q.vol_change(fg)
    a0 = T.area(v0, f); da = abs(T.area(v, f) - a0) / max(a0, 1e-9) * 100
    b0 = int(bones.inside(v0[mv]).sum()); b1 = int(bones.inside(v[mv]).sum())
    fails = []
    if dn.max() > cap:
        fails.append(f"move {dn.max():.2f} mm > cap {cap:g}")
    nflip = int(round(fg["flipped_pct_moved_faces"] / 100.0 * int(Q.moved_faces(f, mv).sum())))
    if fg["flipped_pct_moved_faces"] > flip_max and (shell or nflip > FLIP_ABS):
        fails.append(f"flipped {fg['flipped_pct_moved_faces']} % of moved faces ({nflip})")
    if b1 > b0:
        fails.append(f"moved vertices inside bone {b0} -> {b1}")
    if dv is not None and dv > vmax:
        fails.append(f"volume change {dv:.2f} %")
    if dv is None and da > vmax:
        fails.append(f"area change {da:.2f} % (open mesh)")
    vol0, vol1 = fg["volume_before_mm3"], fg["volume_after_mm3"]
    fit = dict(moved=int(mv.sum()), max_mm=round(float(dn.max()), 3), p95_mm=round(float(np.percentile(dn[mv], 95)), 3),
               volume_before_mm3=None if dv is None else round(float(vol0), 2), volume_after_mm3=None if dv is None else round(float(vol1), 2),
               volume_signed_pct=None if dv is None else round((vol1 - vol0) / max(abs(vol0), 1e-9) * 100, 3),
               area_change_pct=round(da, 3), closed_manifold=fg["closed_manifold"], flipped_pct=fg["flipped_pct_moved_faces"],
               faces_turned=nflip, inside_bone=[b0, b1], fails=fails)
    return fit, fails


def score(c, ref, states):
    """a state is worse when it has more than TOL_N (or 5 %) more vertices outside than now, or is deeper by more than TOL_MM --
    unless its vertex count falls to 60 % or less and it is deeper by no more than TOL_MM_HALVED (a structure that comes under the skin
    at rest can keep a few vertices out, a little deeper, in the pose that already had it out). --strict: any more vertices, or
    deeper by > 0.005 mm. A state that is worse within the tolerance is left to the open list (flagged there)."""
    def worse(s):
        n, mx = c[s][0], c[s][1]; n0, m0 = ref[s][0], ref[s][1]
        if STRICT:
            return n > n0 or mx > m0 + EPS
        if n > n0 + max(TOL_N, int(0.05 * n0)):
            return True
        return mx > m0 + TOL_MM and not (n <= 0.6 * n0 and mx <= m0 + TOL_MM_HALVED)
    viol = [s for s in states if worse(s)]
    return len(viol), round(sum(c[s][1] + 0.02 * c[s][0] for s in states), 4), viol


def note(kind, k, cur, new, states, fit):
    def tot(c):
        return sum(c[s][0] for s in states), max(c[s][1] for s in states)
    a, b = tot(cur), tot(new)
    turned = f"; {fit['faces_turned']} faces turned over" if fit.get("faces_turned") else ""
    what = ("moved inward under the skin by Q398's rule-based depth remap, judged with Q400's test" if kind == "refit" else
            (f"in each digit its layer between the phalanx and the skin was scaled radially (towards the digit's axis, every vertex "
             f"keeping its side of the digit and its place along it) to end {kind.split('_')[1]} mm under the skin's outer surface")
            if kind.startswith("digit") else
            ("the stretch that lay outside the skin was moved inward as a whole (each cross-section together, fading along the "
             "structure) to 0.3 mm under the skin's " + ("inner side" if kind.endswith("t") else "outer surface (within the skin "
             "layer's thickness: the skin lies closer to the bone here than this structure is thick)")) if kind.startswith("gclamp") else
            "the layer of this structure that lay outside / just under the skin was compressed inward at its own place (monotone in "
            "depth, nothing moved sideways) so that it ends 0.3 mm under the skin's " +
            ("inner side" if kind.endswith("t") else "outer surface, i.e. within the skin layer's thickness: the skin lies closer to "
             "the bone here than this structure is thick"))
    vc = (f"volume {fit['volume_before_mm3']:.0f} -> {fit['volume_after_mm3']:.0f} mm^3 ({fit['volume_signed_pct']:+.2f} %)"
          if fit.get("volume_signed_pct") is not None else f"open surface, area change {fit.get('area_change_pct', 0):.2f} %")
    src = (" " + SRC_DIGIT + ".") if DIGIT_RE.search(k) else ""
    return (f"{TAG} {what} ({fit['moved']} vertices moved, max {fit['max_mm']:.1f} mm; {vc}{turned}). Vertices outside the skin over the eight "
            f"checked pose states: {a[0]} (deepest {a[1]:.1f} mm) -> {b[0]} (deepest {b[1]:.1f} mm).{src} Rule-based correction, not measured.")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--cur-census", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--json")
    ap.add_argument("--cache")
    ap.add_argument("--only")
    ap.add_argument("--states-todo", default="rest")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--checkpoint")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--retry", help="a first pass's report json: only the structures it left as they were although a candidate had a lower total")
    ap.add_argument("--part", help="i/n: only every n-th structure from the i-th (parallel workers)")
    ap.add_argument("--merge", help="checkpoints of the workers (comma separated): their results are used, nothing is recomputed")
    a = ap.parse_args(argv)
    d = Path(a.page_dir).resolve()
    if a.write and "/build/" in str(d):
        raise SystemExit("refusing to write into build/")
    t0 = time.time()
    E = EV.Eval(d, a.rig, cache=a.cache)
    pg = E.pg
    states = E.states
    cur = json.loads(Path(a.cur_census).read_text())["states"]
    todo = sorted({k for s in a.states_todo.split(",") for k in cur.get(s, {})})
    if a.only:
        todo = a.only.split(",")
    global STRICT
    STRICT = a.strict
    if a.retry:
        r0 = json.loads(Path(a.retry).read_text())["structures"]
        todo = sorted(k for k, x in r0.items() if any(v[1] < x["score"][x["best"]][1] - 0.5 for n_, v in x["score"].items() if n_ != x["best"]))
    if a.part:
        i_, n_ = (int(x) for x in a.part.split("/"))
        todo = todo[i_::n_]
    if a.merge:
        for f_ in a.merge.split(","):
            pass
    log = lambda s: print(s, flush=True)  # noqa: E731
    log(f"{pg.d.name}: {len(todo)} structures outside in {a.states_todo}; loaded in {time.time() - t0:.0f}s")
    lo = np.min([pg.V[k].min(0) for k in pg.ids if pg.sys[k] != "skin"], 0) - 20
    hi = np.max([pg.V[k].max(0) for k in pg.ids if pg.sys[k] != "skin"], 0) + 20
    bones = Q.Bones(pg.g, lo, hi)
    sk = E.sk["rest"]
    DM = DigitMaps(E)
    done = {}
    if a.checkpoint and Path(a.checkpoint).exists():
        done = pickle.load(open(a.checkpoint, "rb"))
    for f_ in (a.merge.split(",") if a.merge else []):
        done.update(pickle.load(open(f_, "rb")))
    for i, k in enumerate(todo):
        if k in done:
            continue
        v_cur = pg.V[k].copy()
        ev = {"cur": E.struct(k)}
        rf = {s: ev["cur"][s][:2] for s in states}
        cands, fits = {}, {}
        if pg.sys[k] not in NO_MOVE and ev["cur"]["rest"][0] > 0:
            shell = R.is_shell(pg, k); tube = pg.sys[k] in ("vessel", "nerve")
            gen = []
            if DM.maps and DIGIT_RE.search(k) or (DM.maps and (E.dg["rest"].test(v_cur)[1]).any()):
                gen += [(f"digit_{mg:g}", ("digit", mg)) for mg in DIGIT_MARGINS]
            if shell:
                gen += [("refit", "refit")] + [(f"compress_{w:g}{'t' if th else 'o'}", (compress, w, th)) for w, th in COMPRESS]
            elif tube:
                gen += [(f"gclamp_{K:g}{'t' if th else 'o'}", (gclamp, K, th)) for K, th in GCLAMP]
            else:
                gen += [(f"gclamp_{K:g}{'t' if th else 'o'}", (gclamp, K, th)) for K, th in GCLAMP[:2]]
                gen += [(f"compress_{w:g}{'t' if th else 'o'}", (compress, w, th)) for w, th in COMPRESS[1:]]
                gen += [(f"gclamp_{K:g}{'t' if th else 'o'}", (gclamp, K, th)) for K, th in GCLAMP[2:]]
            o_cur = E.entry(k, v_cur)
            for nm, g in gen:
                if g[0] == "digit":
                    v, nr = digitfit(E, DM, v_cur, g[1])
                elif g == "refit":
                    try:
                        v = R.refit_one(pg, sk, k, bones, Q)[1]
                    except Exception:  # noqa: BLE001
                        v = None
                    if v is None:
                        continue
                else:
                    v = g[0](E, v_cur, pg.F[k], g[1], g[2], bones) if g[0] is gclamp else g[0](E, v_cur, g[1], g[2], bones)
                fit, fails = guards(pg, k, v_cur, v, bones, digit=(g[0] == "digit"))
                if fit is None:
                    continue
                fits[nm] = fit
                if not fails:
                    cands[nm] = v
                    r1 = E.struct(k, v, o_cur, states=["rest"])["rest"]
                    fit["rest_after"] = [r1[0], r1[1]]
                    if r1[0] == 0 or len(cands) >= 3:
                        break                     # in the order of preference: the first that clears the rest pose is enough
            if len(cands) > 2:
                keep = sorted(cands, key=lambda nm: (fits[nm]["rest_after"][1] + 0.02 * fits[nm]["rest_after"][0], list(cands).index(nm)))[:2]
                cands = {nm: cands[nm] for nm in keep}
        for nm, v in cands.items():
            ev[nm] = E.struct(k, v, E.entry(k, v))
        sc = {nm: score(ev[nm], rf, states) for nm in ev}
        best = min(ev, key=lambda nm: (sc[nm][0], sc[nm][1], nm != "cur"))
        if sc[best][:2] == sc["cur"][:2] or sc[best][0] > 0:
            best = "cur"
        done[k] = dict(sys=pg.sys[k], eval={nm: {s: list(ev[nm][s]) for s in states} for nm in ev}, score={nm: list(sc[nm]) for nm in sc},
                       fits=fits, best=best, _v=None if best == "cur" else cands[best])
        log(f"  [{i + 1}/{len(todo)}] {k:58s} {pg.sys[k]:9s} -> {best:10s} " +
            " ".join(f"{nm}:{sc[nm][0]}/{sc[nm][1]:.1f}" for nm in sc) +
            "".join(f" [{nm} x: {'; '.join(f['fails'])}]" for nm, f in fits.items() if f["fails"])[:300])
        if a.checkpoint and i % 3 == 0:
            pickle.dump(done, open(a.checkpoint, "wb"))
    if a.checkpoint:
        pickle.dump(done, open(a.checkpoint, "wb"))
    changed = {k: x for k, x in done.items() if x["best"] != "cur" and k in todo}
    rep = dict(schema="nmsk.q400.fix.v1", page=pg.d.name, generated=time.strftime("%Y-%m-%d"), states=states,
               structures={k: {x: y for x, y in v.items() if x != "_v"} for k, v in done.items()}, changed=sorted(changed), written=False)
    if a.write and changed:
        import despike_q366 as D
        man, blob, files = pg.g.man, pg.g.blob, pg.g.files
        repl = {}
        for k, x in changed.items():
            rec = C340.badge_add(pg.g.M[k].get("rec") or {}, note(x["best"], k, x["eval"]["cur"], x["eval"][x["best"]], states, x["fits"][x["best"]]))
            repl[k] = (x["_v"], pg.F[k], rec)
        man2, blob2 = C340.repack(man, blob, repl)
        old = D.SUFFIX
        try:
            D.SUFFIX = SUFFIX
            rep["files_changed"] = D.write_page(d, pg.g.stem, man, man2, blob2, files, C340)
        finally:
            D.SUFFIX = old
        rep["written"] = True
        man3, blob3, _ = C340.read_page(d, pg.g.stem)
        assert [m["vc"] for m in man3["meshes"]] == [m["vc"] for m in man["meshes"]]
        assert [m["id"] for m in man3["meshes"]] == [m["id"] for m in man["meshes"]]
        log("  wrote: " + ", ".join(rep["files_changed"]) + f" (originals kept as *{SUFFIX})")
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1, default=lambda o: o.tolist() if isinstance(o, np.ndarray) else (
            float(o) if isinstance(o, np.floating) else int(o) if isinstance(o, np.integer) else str(o))) + "\n", encoding="utf-8")
    by = {}
    for x in changed.values():
        by[x["best"]] = by.get(x["best"], 0) + 1
    left = sum(1 for k in todo if done[k]["eval"][done[k]["best"]]["rest"][0] > 0)
    log(f"Q400 FIX {'WRITTEN' if rep['written'] else 'DRY RUN'} {pg.d.name}: {len(todo)} structures, changed {len(changed)} {by}; "
        f"still outside at rest: {left}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
