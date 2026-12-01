#!/usr/bin/env python3
"""Q408 rest-pose leftovers (Q404 open item 7): the Q400 rules (scripts/anatomy/q400/fix_q400.py, its guards and eight-state
acceptance, unchanged) with one new candidate, `hpush`, for the thin tubes / soft tissue that Q404's `push` turned faces on (M
testicular veins 11-14 %, M dorsal digital veins of foot L, F soft_unlabelled_thigh_l):

  hpush  as Q403 / Q404 `push` -- ONLY the vertices the test calls outside move, inward along the outer-skin normal to 0.2 / 0.4 /
         0.8 mm under it -- but the neighbours follow by a HARMONIC field over the structure's own mesh (edge weight 1 / rest
         length; the pushed vertices fixed at their move, every vertex farther than REACH mm from them fixed at 0) instead of the
         cone a_j - 0.3 x distance. The cone gives a kink at its rim and at its tip, which is where Q404's push turned faces; the
         harmonic field has none inside the reach (the same smoothness rule as the Q404 seam binding, Baran & Popovic 2007).
Guards (faces turned, area / volume, bone, eight states) are fix_q400's. Badges "Q408:" on each changed card; originals *.q408.

    python3 scripts/anatomy/q408/fix_q408.py --page-dir DIR --cur-census CUR.json --only a,b [--rig RIG] [--write]
"""
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q400"))
sys.path.insert(0, str(HERE.parent / "q403"))
import fix_q400 as F4  # noqa: E402

REACH = 6.0   # mm: beyond this distance from a pushed vertex nothing moves


def hpush(E, v0, gap, use_th, bones, F=None):
    s, q, t, _ = E.sk["rest"].outer.query(v0)
    n = E.sk["rest"].outer.N[t]
    out = E.test("rest", v0)[0]
    a = np.where(out, s + gap, 0.0)
    src = np.where(a > 0)[0]
    if not len(src):
        return v0.copy()
    d = np.min(np.linalg.norm(v0[:, None, :] - v0[src][None], axis=2), 1)
    if F is None:
        # no faces: the Q403 cone (fallback)
        dd = np.linalg.norm(v0[:, None, :] - v0[src][None], axis=2)
        am = a[src][None] - 0.3 * dd
        j = np.argmax(am, 1); aa = np.clip(am[np.arange(len(v0)), j], 0, None)
        return v0 - n[src][j] * aa[:, None]
    D = np.zeros_like(v0)
    D[src] = -n[src] * a[src][:, None]
    free = np.where((d > 0) & (d < REACH))[0]
    if not len(free):
        return v0 + D
    E_ = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    w = 1.0 / np.maximum(np.linalg.norm(v0[E_[:, 0]] - v0[E_[:, 1]], axis=1), 0.05)
    nv = len(v0)
    A = coo_matrix((np.r_[w, w], (np.r_[E_[:, 0], E_[:, 1]], np.r_[E_[:, 1], E_[:, 0]])), shape=(nv, nv)).tocsr()
    L = diags(np.asarray(A.sum(1)).ravel()) - A
    fixed = np.setdiff1d(np.arange(nv), free)
    Lff = L[free][:, free].tocsc(); Lfb = L[free][:, fixed]
    deg = np.asarray(A[free].sum(1)).ravel()
    ok = deg > 0
    X = np.zeros((len(free), 3))
    if ok.any():
        sol = spsolve(Lff, -(Lfb @ D[fixed]))
        X = np.asarray(sol).reshape(len(free), 3)
    D[free] = X
    return v0 + D


if __name__ == "__main__":
    argv = sys.argv[1:]
    F4.TAG = "Q408:"
    F4.SUFFIX = ".q408"
    _note = F4.note
    F4.note = lambda kind, *a: _note(kind, *a).replace(_note(kind, *a).split(" (")[0], (
        "Q408: the vertices lying outside the skin's outer surface were moved inward along that surface's normal to %s mm under it, "
        "their neighbours following by a smooth (harmonic) field over the structure's mesh within %g mm; the skin is unchanged"
        % (kind.split("_")[1][:-1], REACH)), 1)
    # tubes take the gclamp slot (fix_q400 passes the faces there); shells the compress slot (faces looked up from the page)
    F4.gclamp = lambda E, v0, f, K, th, bones: hpush(E, v0, K, th, bones, F=f)
    F4.GCLAMP = ((0.2, True), (0.4, True), (0.8, True))
    _is_shell = F4.R.is_shell

    def _shell(pg, k):           # called per structure just before its candidates are made: keep its faces for hpush
        F4._CUR_F = pg.F[k]
        return _is_shell(pg, k)
    F4.R.is_shell = _shell
    F4.compress = lambda E, v0, K, th, bones: hpush(E, v0, K, th, bones, F=getattr(F4, "_CUR_F", None))
    F4.COMPRESS = ((0.2, True), (0.4, True), (0.8, True))
    F4.DIGIT_MARGINS = ()
    sys.exit(F4.main(argv))
