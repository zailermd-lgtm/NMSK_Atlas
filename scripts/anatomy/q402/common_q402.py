"""Q401 shared: a regional evaluator for candidate SKIN weights (the skin is re-posed with the candidate, the Q400 test is run on
every tested structure near the shoulders), skin stretch / flip / seam measures."""
import sys, time, json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
WT = Path(__file__).resolve().parents[3]
for p in ("q399", "q398", "q394", "q392", "q384", "q241"):
    sys.path.insert(0, str(WT / "scripts/anatomy" / p))
import eval_q399 as EV  # noqa
import rig_q398 as RQ  # noqa
import rig_weights_q392 as R  # noqa
import under_skin_q394 as U  # noqa

_LEG = ["zan_great_saphenous_vein_%s", "zan_femoral_artery_%s", "zan_femoral_vein_%s", "sciatic_n_%s", "rectus_femoris_%s", "gastrocnemius_%s"]
_ARM = ["zan_cephalic_vein_%s", "zan_basilic_vein_%s", "zan_brachial_artery_%s", "ulnar_n_%s", "biceps_brachii_%s"]
MONITORED = {t % s for t in _LEG + _ARM for s in "lr"}
ARM_STATES = ["sh_abd", "sh_flex", "arm_elbow", "trunk", "neck_flex_rot", "neck_ext_lat"]


def entry_from_dense(W):
    top, qq = R.quant3(W)
    return ("skin", top.astype(np.int16), (qq / 255.0).astype(np.float32))


class Regional:
    def __init__(self, page, states=ARM_STATES, roi=320.0, cache=None, rig=None):
        t0 = time.time()
        self.E = E = EV.Eval(Path(page), rig, states=["rest"] + list(states), cache=cache)
        self.pg = pg = E.pg
        self.states = list(states)
        self.rig, self.Wd, self.blend = pg.rig()
        self.segs = [s[0] for s in self.rig["segs"]]; self.nseg = len(self.segs)
        J = {j["id"]: j for j in self.rig["joints"]}
        self.sh = {s: np.array(J["shoulder_" + s]["c"]) for s in "lr"}
        inc, _ = pg.tested()
        C = np.vstack(list(self.sh.values()))
        self.ids = [k for k in inc if np.min(np.linalg.norm(pg.V[k][:, None, :] - C[None], axis=2)) < roi]
        self.cls = pg.cls(); self.seen = pg.seen()
        extra = [k for k in pg.ids if U.PHAL_RE.match(k) or (U.SKIN_SKIP.search(k) and pg.sys.get(k) == "skin")]
        self.skin_all = pg.skin_ids + extra
        self.pos = {s: pg.posed(s, ids=self.skin_all) for s in self.states}
        self.W0 = {k: self.Wd[pg.idx[k]] for k in pg.skin_ids}
        print(f"Regional {pg.d.name}: {len(self.ids)} structures within {roi:g} mm of a shoulder; {time.time() - t0:.0f}s", flush=True)

    def dense_k(self, k):
        o = getattr(self, "Wx0", {}).get(k, self.Wd[self.pg.idx[k]])
        return RQ.dense_of(o, len(self.pg.V[k]), self.nseg)

    def dense(self, k):
        return RQ.dense_of(self.W0[k], len(self.pg.V[k]), self.nseg)

    def set_skin(self, newW):
        """newW {skin id: dense (nv, nseg)} (None = back to the stored weights) -> rebuild posed skin + test surfaces"""
        pg, E = self.pg, self.E
        if not hasattr(self, "Wx0"):
            self.Wx0 = {}
        for k in list(self.Wx0):
            self.Wd[pg.idx[k]] = self.Wx0.pop(k)
        for k in pg.skin_ids:
            o = entry_from_dense(newW[k]) if (newW and k in newW) else self.W0[k]
            self.Wd[pg.idx[k]] = o
        for k in (newW or {}):
            if k not in self.W0:
                self.Wx0[k] = self.Wd[pg.idx[k]]
                self.Wd[pg.idx[k]] = entry_from_dense(newW[k])
        for s in self.states:
            M = E.M[s]
            pos = dict(self.pos[s])
            for k in (newW or {}):
                if k not in self.W0:
                    continue
                o = self.Wd[pg.idx[k]]
                pos[k] = self.blend(pg.V[k], o[1], o[2], M)
            self.cur_pos = getattr(self, "cur_pos", {}); self.cur_pos[s] = pos
            E.sk[s] = U.Skin(pg.skin_ids, pos, pg.F, self.cls, seen=self.seen)

    def census(self, ids=None, states=None):
        out = {}
        for s in (states or self.states):
            r = {}
            for k in (ids or self.ids):
                v = self.pg.V[k]; o = self.E.W[self.pg.idx[k]]
                P = self.E.pose(s, v, o)
                o_, so, si, hid, sown = self.E.test(s, P)
                if o_.any():
                    r[k] = (int(o_.sum()), round(float(so[o_].max()), 3))
            out[s] = r
        return out


def summary(c):
    return {s: (len(r), sum(v[0] for v in r.values()), max([v[1] for v in r.values()] or [0])) for s, r in c.items()}


def edges_of(F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e.sort(1)
    return np.unique(e, axis=0)


def stretch(V0, V1, F, E=None):
    """edge stretch ratios posed / rest and the faces whose normal turned > 90 deg relative to the face's best rigid motion
    (local frame of its 1-ring is too costly; here: relative to the normal of the same face posed RIGIDLY by the dominant motion
    is not known -- so a flip = the posed normal is opposite to the rest normal rotated by the mean rotation of its 3 vertices'
    neighbourhood, approximated by the rotation fitted to the face's own 1-ring)"""
    E = edges_of(F) if E is None else E
    l0 = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1); l1 = np.linalg.norm(V1[E[:, 0]] - V1[E[:, 1]], axis=1)
    r = l1 / np.maximum(l0, 1e-6)
    return r, E


def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a[:, None], 1e-12), a


def flips(V0, V1, F, ring=12.0):
    """faces whose posed normal is turned > 90 deg from the rest normal carried by the rigid motion fitted (Kabsch) to the rest ->
    posed positions of the vertices within `ring` mm of the face centroid (a fold / inversion of the sheet, not a rigid turn)"""
    n0, a0 = normals(V0, F); n1, a1 = normals(V1, F)
    c0 = V0[F].mean(1)
    tr = cKDTree(V0)
    bad = np.zeros(len(F), bool)
    for i in range(len(F)):
        if a0[i] < 1e-8:
            continue
        nb = tr.query_ball_point(c0[i], ring)
        if len(nb) < 4:
            nb = tr.query(c0[i], k=min(6, len(V0)))[1]
        A = V0[nb] - V0[nb].mean(0); B = V1[nb] - V1[nb].mean(0)
        u, _, vt = np.linalg.svd(A.T @ B)
        d = np.sign(np.linalg.det(u @ vt))
        Rm = (u @ np.diag([1, 1, d]) @ vt).T
        bad[i] = (Rm @ n0[i]) @ n1[i] < 0 or a1[i] < 1e-3 * a0[i]
    return bad


def rig0_path(key):
    """the rig WITHOUT helpers the Q402 weights are composed on (env Q402_RIG0; default the page's rig in data/anatomy -- once the
    Q402 rig is committed, point Q402_RIG0 at the Q400 rig: git show d7f9513:data/anatomy/pose_rig_<key>.json)"""
    import os
    return Path(os.environ.get("Q402_RIG0") or WT / f"data/anatomy/pose_rig_{key}.json")


def load_field(path, pg, rig0, Wd0):
    """an abduction field: a pickle {structure id: dense weights}, or a rig json (e.g. scripts/anatomy/q401/skin_rig_q401.py --out):
    then every skin / fat entry whose weights differ from rig0's, densely"""
    import pickle
    import pose_replica_q384 as PR
    path = Path(path)
    if path.suffix != ".json":
        d = pickle.load(open(path, "rb"))
        return dict(d.get("newW", d))
    r1, b1 = PR.load_rig(path)
    W1 = PR.decode_all(r1, b1, [dict(idx=i, id=k, v=pg.V[k]) for i, k in enumerate(pg.ids)])
    n0 = len(rig0["segs"]); out = {}
    for i, k in enumerate(pg.ids):
        if W1[i][0] != "skin":
            continue
        a = RQ.dense_of(W1[i], len(pg.V[k]), n0); b = RQ.dense_of(Wd0[i], len(pg.V[k]), n0)
        if np.abs(a - b).max() > 0.5 / 255:
            out[k] = a
    return out
