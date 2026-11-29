"""Q400: the under-skin test made exact -- sheet labels checked by visibility from outside (a slab whose two labels are swapped is
put right; a hidden inner sheet is not promoted), the winding number (1 inside, 0 outside, smooth at a hole), the per-digit
winding test with the digit boundary at equal distance to the bone surfaces, and the monotone depth map of the placement rule;
and, when the round's derived files are present, that the open-defect list covers the census."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
for p in ("q394", "q400"):
    sys.path.insert(0, str(REPO / "scripts" / "anatomy" / p))
import under_skin_q394 as U  # noqa: E402


def sphere(r, sub=3, flip=False):
    import trimesh
    s = trimesh.creation.icosphere(subdivisions=sub, radius=r)
    F = s.faces[:, ::-1] if flip else s.faces
    return np.asarray(s.vertices, float), np.asarray(F)


def slab(r_out=50.0, r_in=48.0, sub=3):
    Vo, Fo = sphere(r_out, sub)
    Vi, Fi = sphere(r_in, sub, flip=True)          # the inner sheet of a closed slab faces the body's interior
    return np.vstack([Vo, Vi]), np.vstack([Fo, Fi + len(Vo)]), len(Fo)


def test_winding_number_inside_outside_and_at_a_hole():
    V, F = sphere(10.0)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    w = U.winding(np.array([[0, 0, 0.0], [0, 0, 9.0], [0, 0, 11.0], [30.0, 0, 0]]), A, B, C)
    assert np.allclose(w, [1, 1, 0, 0], atol=0.02)
    keep = ((V[F].mean(1)[:, 2]) < 9.0)             # a hole at the top
    w = U.winding(np.array([[0, 0, 0.0], [0, 0, -9.0], [0, 0, -11.0]]), A[keep], B[keep], C[keep])
    assert w[0] > 0.8 and w[1] > 0.9 and abs(w[2]) < 0.1     # a hole shifts the number a little; it does not flip the answer


def test_visibility_sees_the_outer_sheet_only():
    V, F, no = slab()
    C = V[F].mean(1); N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1, keepdims=True)
    vp = U.visibility(V, F, C, N); vm = U.visibility(V, F, C, -N)
    assert (vp[:no] >= U.VIS_MIN).all() and (vm[:no] == 0).all()        # outer sheet: seen on its normal side
    assert (vp[no:] == 0).all() and (vm[no:] == 0).all()                # inner sheet: seen from nowhere


def test_swapped_labels_are_put_right():
    V, F, no = slab()
    wrong = np.r_[np.full(no, -1), np.full(len(F) - no, 1)]             # outer labelled inner, inner labelled outer (Base·F philtrum)
    cls, rep = U.visible_labels(["s"], {"s": V}, {"s": F}, {"s": wrong}, V, F)
    assert (cls["s"][:no] == 1).all()
    assert (cls["s"][no:] == -1).mean() > 0.98
    sk = U.Skin(["s"], {"s": V}, {"s": F}, cls, seen=rep["_seen"])
    P = np.array([[0, 0, 51.0], [0, 0, 40.0], [0, 0, 49.0]])            # outside; under the skin (the "maxilla"); in the slab
    out = sk.test(P)[0]
    out &= sk.confirm(P)
    assert out.tolist() == [True, False, False]
    # with the wrong labels the point 8 mm under the skin lies on the "outer" side of the closest "outer" triangle
    bad = U.Skin(["s"], {"s": V}, {"s": F}, {"s": wrong})
    assert bad.test(P[1:2])[1][0] > 0


def test_single_sheet_wound_inward_is_plus_three():
    V, F = sphere(30.0, flip=True)
    cls, _ = U.visible_labels(["s"], {"s": V}, {"s": F}, {"s": np.zeros(len(F), int)}, V, F)
    assert (cls["s"] == 3).all()
    V, F = sphere(30.0)
    cls, _ = U.visible_labels(["s"], {"s": V}, {"s": F}, {"s": np.zeros(len(F), int)}, V, F)
    assert (cls["s"] == 2).all()


def cyl(x0, r, z0=0.0, z1=60.0, n=24, m=30):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); z = np.linspace(z0, z1, m)
    V = np.array([[x0 + r * np.cos(t), r * np.sin(t), zz] for zz in z for t in a])
    F = []
    for j in range(m - 1):
        for i in range(n):
            p, q = j * n + i, j * n + (i + 1) % n
            F += [[p, q, q + n], [p, q + n, p + n]]
    return V, np.array(F)


def bone_ring(x0, r, a, b, n=40):
    t = np.linspace(a, b, n); ang = np.linspace(0, 2 * np.pi, n)
    return np.stack([x0 + r * np.cos(ang), r * np.sin(ang), t], 1)


def two_digits(r1=11.0, r2=5.0, gap=0.5):
    """a thick digit (the hallux) beside a thin one, as on the page"""
    ids, pos, Fs, sys_, cls = [], {}, {}, {}, {}
    x2 = r1 + r2 + gap
    for x0, nm, r in ((0.0, "first", r1), (x2, "second", r2)):
        for part, (a, b) in (("proximal", (2, 25)), ("middle", (27, 40)), ("distal", (42, 55))):
            k = f"zan_{part}_phalanx_of_{nm}_finger_of_foot_l"
            pos[k] = bone_ring(x0, 0.55 * r, a, b); Fs[k] = np.zeros((0, 3), int); ids.append(k); sys_[k] = "bone"
        k = f"skin_{nm}"; V, F = cyl(x0, r); pos[k] = V; Fs[k] = F; ids.append(k); sys_[k] = "skin"; cls[k] = np.ones(len(F), int)
    page = SimpleNamespace(ids=ids, skin_ids=["skin_first", "skin_second"], F=Fs, sys=sys_)
    return page, pos, cls, x2


def test_digit_boundary_follows_the_bone_surfaces():
    page, pos, cls, x2 = two_digits()
    dg = U.DigitsW(page, pos, cls)
    assert dg.ok
    P = np.array([[10.0, 0, 40.0]])                 # 1 mm under the thick digit's side skin; 6.5 mm from the thin digit's axis
    assert dg.keys[int(dg.assign(P, U.DIG_R)[0])][2] == "first"
    assert np.argmin([np.linalg.norm(P[0, :2] - np.array([0.0, 0])), np.linalg.norm(P[0, :2] - np.array([x2, 0]))]) == 1   # axes: nearer the thin one


def test_digit_winding_test_reads_known_offsets():
    page, pos, cls, x2 = two_digits()
    dg = U.DigitsW(page, pos, cls)
    P = np.array([[0, 0, 40.0],                     # on the thick digit's axis
                  [0, 12.0, 40.0],                  # 1 mm outside its dorsal skin
                  [0, 10.5, 40.0],                  # 0.5 mm under it
                  [x2, 5.5, 40.0],                  # 0.5 mm outside the thin digit
                  [x2, 4.5, 40.0],                  # 0.5 mm under it
                  [11.2, 0, 40.0]])                 # in the 0.5 mm gap between the two: outside both
    ind, out, dep = dg.test(P)
    assert ind.all()
    assert out.tolist() == [False, True, False, True, False, True]
    assert abs(dep[1] - 1.0) < 0.3 and abs(dep[3] - 0.5) < 0.3


def test_depth_map_is_continuous_and_increasing():
    import fix_q400 as FX
    m, w = 0.3, 2.0
    d = np.linspace(-12, 6, 2000)
    y = FX.soft_map(d, m, w)
    assert (np.diff(y) > 0).all()                               # strictly increasing: the order in depth is kept (no fold)
    assert y.min() >= m - 1e-9                                  # nothing ends shallower than m under the surface
    assert np.allclose(y[d >= m + w], d[d >= m + w])            # deeper vertices do not move
    assert abs(float(FX.soft_map(m + w - 1e-6, m, w)) - (m + w)) < 1e-5


PAGES = ("viewer_zan_atlas", "viewer_base_female")


@pytest.mark.parametrize("page", PAGES)
def test_open_list_covers_the_census(page):
    cen = REPO / f"data/derived/Q400_census_{page}.json"
    op = REPO / f"data/derived/Q394_open_defects_{page}.json"
    if not cen.exists():
        pytest.skip("Q400 census not present")
    c = json.loads(cen.read_text()); o = json.loads(op.read_text())
    assert o["schema"] == "nmsk.q394.open_defects.v4"
    listed = {(e["state"], e["id"]) for e in o["open"]}
    for s, d in c["final"].items():
        for k in d:
            assert (s, k) in listed, (s, k)
    for e in o["open"]:
        assert e["reason"], e
    assert set(c["sanity"]) >= {"digits", "body"}
