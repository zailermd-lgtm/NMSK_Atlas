#!/usr/bin/env python3
"""Q478: pose-space "glide" correctives for the long structures that fold, stretch or shorten too much at the elbow and the hip
(Base · Male / Base · Female): biceps brachii, cephalic vein, brachial artery (elbow); sciatic nerve, femoral artery and vein (hip).

    python3 scripts/anatomy/q478/glide_q478.py base_m --page-dir DIR --rig RIG0.json --out RIG1.json [--cache DIR] [--json REP]

Cause (measured): skinning turns every vertex about the joint centre by a share of the joint angle. A tube r mm in front of or
behind that centre is then compressed (elbow flexor side, groin) or stretched (sciatic nerve) by about r x angle, and the
compressed centreline folds: the biceps because its footprint on the radius is held whole with the radius (Q384 E3) and only
the ~70 mm above it are left to turn 105 degrees. Weights alone cannot mend that without sinking the tube into the humerus (measured:
5-7 mm deeper, 45-60 mm of displacement), so the rig's weights are left as they are and a rest-space offset per pose is added
(rig["correctives_1d"], the format of Q403 / Q404).

THIS IS A DISPLAY RULE, NOT ANATOMY: no source says where these structures lie in a flexed limb. The rule: per joint angle
(NODES) the centreline (the q384 slab centroids) moves as little as possible so that it
  * bends at a node by no more than its rest bend + B1 rad, soft (weight wb);
  * keeps its total length within LMAX of the rest length (wl), and shares the change out (wc, wt);
  * stays clear of the posed bones by its own rest clearance, at most CLR mm (wo; bones as 3 mm distance grids);
  * moves in the plane of the joint's flexion rather than sideways (lat: how much dearer the sideways part is; med: more still towards the midline);
  * comes out of the posed skin as little as the limits above allow (elbow; held back slab by slab, up to SKIN_IT rounds);
  * is held where the structure is attached or leaves the joint region (roi: full effect / none, mm from the joint centre; pin).
The displacement of the centreline is carried by the whole cross-section. Vessels, nerves and lymph structures lying against a solved
tube go with it: all of it within COMP[0] mm of its surface, none beyond COMP[1] mm, scaled back (LAMBDA) where that would harm the companion; a junction can still open by some mm in deep elbow flexion (--json lists it). The rest pose
carries no offset; rest geometry, weights and all other correctives are byte for byte the same."""
from __future__ import annotations

import argparse
import base64
import json
import os
import pickle
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import map_coordinates
from scipy.optimize import minimize
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in ("q241", "q384", "q394", "q403"):
    sys.path.insert(0, str(HERE.parent / _p))
import attach_q384 as AT  # noqa: E402
import pose_metrics_q384 as PM  # noqa: E402
import pose_replica_q384 as R  # noqa: E402

SEGS = {"elbow": ("hum_%s", "uln_%s", "rad_%s"), "hip": ("pelvis", "fem_%s")}
DISTAL = {"elbow": "wrist_%s", "hip": "knee_%s"}
GRID_R = {"elbow": 150.0, "hip": 170.0}
NODES = {"elbow": [30, 45, 60, 75, 90, 105, 120, 135, 150], "hip": [30, 60, 90, 110, 132]}
COMP = (3.0, 15.0)
UNIT = 0.1
W0 = dict(lat=15.0, med=0.0, wj=0.05, b1=0.2, wb=12.0, ws=0.02, wo=0.5)
RULE = {
    "biceps_brachii_%s": ("elbow", dict(W0, roi=(130, 230), pin=2, soft=(0.3, 0.6), b1=0.15, lat=4.0, wc=12.0, wt=10.0, wl=1.0, lmax=0.11, wd=5e-4, clr=7.0)),
    "zan_cephalic_vein_%s": ("elbow", dict(W0, roi=(90, 150), lat=2.0, wc=12.0, wb=30.0, wt=5.0, wl=1.0, lmax=0.10, wd=2e-3, clr=6.0)),
    "zan_brachial_artery_%s": ("elbow", dict(W0, roi=(90, 150), pin=1, wc=8.0, wt=5.0, wl=1.0, lmax=0.10, wd=2e-3, clr=6.0)),
    "sciatic_n_%s": ("hip", dict(W0, roi=(150, 220), wc=1.0, wt=2.0, wl=4.0, lmax=0.105, wd=4e-4, ws=0.01, clr=6.0, above=(-5, 40))),
    "zan_femoral_vein_%s": ("hip", dict(W0, roi=(110, 170), wc=2.0, wt=2.0, wl=3.0, lmax=0.10, wd=2e-3, clr=6.0, above=(-15, 15))),
    "zan_femoral_artery_%s": ("hip", dict(W0, roi=(110, 170), wc=2.0, wt=2.0, wl=3.0, lmax=0.10, wd=2e-3, clr=6.0, above=(-15, 15))),
}
# the long vessels and nerves that run WITH a solved tube through the crease: solved the same way (as mere companions they kinked)
for _t in ("zan_brachial_veins_%s", "musculocutaneous_n_%s", "median_n_lateral_root_%s", "zan_basilic_vein_%s", "zan_median_cubital_vein_%s"):
    RULE[_t] = ("elbow", dict(RULE["zan_brachial_artery_%s"][1], pin=0))
RULE["musculocutaneous_n_%s"] = ("elbow", dict(RULE["zan_cephalic_vein_%s"][1]))
RULE["zan_brachial_veins_%s"][1]["pin"] = 1         # its lower end is the start of the forearm veins, as the artery's is of the forearm arteries
RULE["femoral_n_%s"] = RULE["zan_femoral_artery_%s"]
ORDER = ["zan_brachial_artery_%s", "zan_cephalic_vein_%s", "zan_basilic_vein_%s", "zan_brachial_veins_%s", "zan_median_cubital_vein_%s", "median_n_lateral_root_%s",
         "musculocutaneous_n_%s", "biceps_brachii_%s", "sciatic_n_%s", "zan_femoral_artery_%s", "zan_femoral_vein_%s", "femoral_n_%s"]
LAMBDA = (1.0, 0.75, 0.5, 0.25, 0.0)      # a companion follows by the largest share that puts none of its own q384 measures (further) out of limits ...
JOIN_MM, GAP_MM = 0.5, 2.0                # ... unless that opens a junction with the tube (rest distance <= JOIN_MM) by more than GAP_MM
CONTACT_MM = 1.5                          # solved tubes lying this close at rest are drawn along with one another (weight wj)
SKIN_IT = 6                               # rounds of holding a tube back where it would come out of the posed skin (q394 test)
HOLD, MARGIN = 1.8, 0.02                  # each round holds the slabs this much harder; the round kept is the one within the limits with the fewest vertices outside
LIM = dict(bend_add=35.0, xsec=0.6, dlen=12.0)


def sstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def query(g, p):
    lo, h, D = g
    return map_coordinates(D, ((p - lo) / h).T, order=1, mode="constant", cval=12.0)


class Rig:
    def __init__(self, key, page_dir, rig_path, cache=None):
        os.environ["Q241_SRC_" + key] = str(Path(page_dir).resolve())
        import model as MD
        self.key, self.path = key, Path(rig_path)
        self.S = MD.Model(key).S
        self.by = {x["id"]: x for x in self.S}
        self.V = {x["id"]: np.asarray(x["v"], float) for x in self.S}
        self.rig, blob = R.load_rig(rig_path)
        if self.rig["nv"] != [len(x["v"]) for x in self.S]:
            raise SystemExit("%s: the page geometry differs from the rig's" % key)
        self.names = [s[0] for s in self.rig["segs"]]
        self.W = R.decode_all(self.rig, blob, self.S)
        self.blend = R.blend_of(self.rig)
        self.J = {j["id"]: np.array(j["c"], float) for j in self.rig["joints"]}
        self.sites = AT.sites(key, self.S, self.rig)
        f = Path(cache) / ("bone_grids_%s.pkl" % key) if cache else None
        if f and f.exists():
            self.grids = pickle.load(open(f, "rb"))
        else:
            self.grids = self._grids()
            if f:
                f.parent.mkdir(parents=True, exist_ok=True); pickle.dump(self.grids, open(f, "wb"))

    def _grids(self):
        import under_skin_q394 as U
        seg_of = {i: g[0] for g in self.rig["rigid"] for i in g[1]}
        out = {}
        for jt in SEGS:
            for sd in "lr":
                J = self.J["%s_%s" % (jt, sd)]
                for sg in SEGS[jt]:
                    sg = sg % sd if "%" in sg else sg
                    use, lo, hi = [], np.full(3, np.inf), np.full(3, -np.inf)
                    for x in self.S:
                        if x["sys"] != "bone" or seg_of.get(x["idx"]) != self.names.index(sg):
                            continue
                        v = self.V[x["id"]]; m = np.linalg.norm(v - J, axis=1) < GRID_R[jt]
                        if m.sum() > 3:
                            use.append(x); lo = np.minimum(lo, v[m].min(0)); hi = np.maximum(hi, v[m].max(0))
                    lo, hi, h = lo - 12, hi + 12, 3.0
                    n = np.ceil((hi - lo) / h).astype(int) + 1
                    G = np.stack(np.meshgrid(*[lo[a] + h * np.arange(n[a]) for a in range(3)], indexing="ij"), -1).reshape(-1, 3)
                    D = np.full(len(G), np.inf)
                    for x in use:
                        v = self.V[x["id"]]; f = np.asarray(x["f"], int)
                        A, B, C = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
                        P = np.vstack([v] + [A + a * (B - A) + b * (C - A) for a, b in ((.33, .33), (.5, 0), (0, .5), (.5, .5), (.66, .17), (.17, .66), (.17, .17))])
                        d = cKDTree(P).query(G)[0]
                        with np.errstate(invalid="ignore", over="ignore"):
                            D = np.minimum(D, np.where(U.parity_outside(v, f, G), d, -d))
                    out["%s_%s" % (jt, sd), sg] = (lo, h, D.reshape(n))
        return out

    def skin(self, page_dir, cache):
        """the posed skin at every elbow node (both elbows alike), tested as Q394 / Q399 do"""
        sys.path.insert(0, str(HERE.parent / "q399"))
        import eval_q399 as EV
        st = {"elbow%d" % a: {"j": {"elbow_l": {"flex": a}, "elbow_r": {"flex": a}}} for a in NODES["elbow"]}
        EV.U.STATES.update(st)
        self.E = EV.Eval(Path(page_dir).resolve(), str(self.path), states=list(st), cache=cache)

    def outside(self, jt, a, sid, D=None):
        """vertices of a structure outside the posed skin at node a (D = its extra displacement in posed space)"""
        i = self.by[sid]["idx"]; M = self.E.M["elbow%d" % a] if jt == "elbow" else None
        if M is None:
            return np.zeros(len(self.V[sid]), bool)
        p = self.posed(sid, M)
        return self.E.test("elbow%d" % a, p if D is None else p + D)[0]

    def M(self, pose):
        return R.fk(self.rig, pose)

    def posed(self, sid, M, extra=None):
        """posed vertices; `extra` = rest-space offsets added to the rig's own correctives"""
        i = self.by[sid]["idx"]; o = self.W[i]; v = self.V[sid]
        if o[0] == "rigid":
            return v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3]
        v = R.cor_apply(M, i, v)
        return self.blend(v if extra is None else v + extra, o[1], o[2], M)

    def turn(self, sid, M):
        """each vertex's own rotation in the pose (the blend is rigid per vertex) -> (nv, 3, 3), columns = the images of x, y, z"""
        o = self.W[self.by[sid]["idx"]]; n = len(self.V[sid])
        if o[0] == "rigid":
            return np.repeat(M[o[1]][None, :3, :3], n, 0)
        z = self.blend(np.zeros((n, 3)), o[1], o[2], M)
        return np.stack([self.blend(np.tile(e, (n, 1)), o[1], o[2], M) - z for e in np.eye(3)], 2)


class Tube:
    def __init__(self, rg, sid, sd, jt, par):
        self.rg, self.id, self.sd, self.jt, self.par = rg, sid, sd, jt, par
        x = rg.by[sid]; self.v = rg.V[sid]; self.f = x["f"]
        self.sl, self.h, _ = PM.slabs(self.v, self.f, cluster=x["sys"] != "muscle")
        self.n = len(self.sl); self.c0 = PM._centres(self.v, self.sl)
        self.l0 = np.linalg.norm(np.diff(self.c0, axis=0), axis=1)
        q = self.v - self.v.mean(0); t = q @ np.linalg.svd(q, full_matrices=False)[2][0]
        self.u = np.interp(t, [t[s].mean() for s in self.sl], np.arange(self.n))      # vertex -> slab coordinate
        self.g = []
        for s in SEGS[jt]:
            s = s % sd if "%" in s else s
            self.g.append((rg.names.index(s), rg.grids["%s_%s" % (jt, sd), s]))
        self.clr = np.minimum(np.min([query(g, self.c0) for _, g in self.g], 0), par["clr"])
        r0, r1 = par["roi"]
        self.free = 1.0 - sstep((np.linalg.norm(self.c0 - rg.J["%s_%s" % (jt, sd)], axis=1) - r0) / (r1 - r0))
        dn = rg.J[DISTAL[jt] % sd]
        o = list(range(self.n)) if np.linalg.norm(self.c0[0] - dn) < np.linalg.norm(self.c0[-1] - dn) else list(range(self.n - 1, -1, -1))
        pin = par.get("pin", 0)
        self.free[o[:pin]] = 0.0
        for k, w in enumerate(par.get("soft", ())):
            self.free[o[pin + k]] *= w
        if "above" in par:                         # what lies above the joint inside the pelvis stays there
            a0, a1 = par["above"]; J = rg.J["%s_%s" % (jt, sd)]; ax = J - dn; ax = ax / np.linalg.norm(ax)
            self.free *= 1.0 - sstep(((self.c0 - J) @ ax - a0) / (a1 - a0))
        self.b0 = np.linalg.norm(self._turns(self.c0), axis=1)
        self.st = [s for s in rg.sites if s["mid"] == sid]
        self.fa = np.array([d["a"] for d in {j["id"]: j for j in rg.rig["joints"]}["%s_%s" % (jt, sd)]["dof"] if d["k"] == "flex"][0], float)
        self.fa /= np.linalg.norm(self.fa)
        self.fa *= -np.sign(self.fa[0] * rg.J["%s_%s" % (jt, sd)][0])          # pointing to the midline
        self.d, self.links, self.hold = {}, [], {}

    def link(self, others):
        """slabs in contact at rest (<= CONTACT_MM) with a tube solved before this one: there the two move together"""
        for t in others:
            d, nn = cKDTree(t.v).query(self.v)
            for k, s in enumerate(self.sl):
                i = s[d[s] <= CONTACT_MM]
                if len(i) >= 2:
                    self.links.append((k, len(i) / len(s), t, nn[i]))

    def _turns(self, p):
        e = np.diff(p, axis=0)
        return np.diff(e / np.maximum(np.linalg.norm(e, axis=1), 0.35 * self.h)[:, None], axis=0)

    def solve(self, ang, d0):
        P = self.par; M = self.rg.M({"%s_%s" % (self.jt, self.sd): {"flex": ang}})
        c1 = PM._centres(self.rg.posed(self.id, M), self.sl)
        act = np.where(self.free > 0.02)[0]; wd = P["wd"] / self.free[act] ** 2; L0 = self.l0.sum()

        wd = wd * self.hold.setdefault(ang, np.ones(self.n))[act]
        tg = [(k, w, t.shift(ang, j).mean(0)) for k, w, t, j in self.links]

        def E(z):
            d = np.zeros((self.n, 3)); d[act] = z.reshape(-1, 3); p = c1 + d
            l = np.linalg.norm(np.diff(p, axis=0), axis=1); lr = l / self.l0 - 1.0
            J = P["wb"] * (np.maximum(np.linalg.norm(self._turns(p), axis=1) - self.b0 - P["b1"], 0) ** 2).sum()
            J += P["wc"] * (np.minimum(lr, 0) ** 2).sum() + P["wt"] * (np.maximum(lr, 0) ** 2).sum()
            J += P["wl"] * 1e4 * max(0.0, abs(l.sum() / L0 - 1.0) - P["lmax"]) ** 2
            J += (wd * ((d[act] ** 2).sum(1) + P["lat"] * (d[act] @ self.fa) ** 2 + P["med"] * np.maximum(d[act] @ self.fa, 0) ** 2)).sum() + P["ws"] * (np.diff(d, axis=0) ** 2).sum()
            for k, w, D in tg:
                J += P["wj"] * w * ((d[k] - D) ** 2).sum()
            sd = np.min([query(g, (p[act] - M[i][:3, 3]) @ M[i][:3, :3]) for i, g in self.g], 0)
            return J + P["wo"] * (np.maximum(self.clr[act] - sd, 0) ** 2).sum()
        r = minimize(E, d0[act].ravel(), method="L-BFGS-B", options=dict(maxiter=200, maxfun=80000))
        d = np.zeros((self.n, 3)); d[act] = r.x.reshape(-1, 3)
        self.d[ang] = d
        return d

    def shift(self, ang, vi=None):
        """the displacement (posed space, mm) of the tube's vertices"""
        return PchipInterpolator(np.arange(self.n), self.d[ang])(self.u if vi is None else self.u[vi])


def companions(rg, tubes, joint, side):
    """{structure id: [(tube, share per vertex, nearest tube vertex)]} for vessels, nerves and lymph structures beside the solved tubes"""
    own = {t.id for t in tubes}; out = {}
    trees = [(t, cKDTree(t.v)) for t in tubes]
    for x in rg.S:
        if x["sys"] not in ("vessel", "nerve", "lymph") or x["id"] in own or rg.W[x["idx"]][0] == "rigid":
            continue
        L = []; root = rg.names.index(SEGS[joint][0] % side if "%" in SEGS[joint][0] else SEGS[joint][0])
        o = rg.W[x["idx"]]; mob = sstep((1.0 - np.where(o[1] == root, o[2], 0.0).sum(1)) / 0.1)      # what is whole on the proximal bone stays on it
        for t, tr in trees:
            if t.id.startswith("biceps"):          # a muscle glides under the vessels and nerves beside it
                continue
            d, nn = tr.query(rg.V[x["id"]], distance_upper_bound=COMP[1])
            s = np.where(np.isfinite(d), 1.0 - sstep((d - COMP[0]) / (COMP[1] - COMP[0])), 0.0) * mob
            if s.max() > 0.01:
                L.append([t, s, np.where(np.isfinite(d), nn, 0), np.where(np.isfinite(d), d, 1e3)])
        if L:                                       # between tubes the nearest rules: at a junction the branch goes with its own trunk
            q = np.stack([s / (d + 0.3) ** 4 for _, s, _, d in L]); q /= np.maximum(q.sum(0), 1e-12)
            top = np.max([s for _, s, _, _ in L], 0)
            out[x["id"]] = [(t, w * top, nn) for (t, _, nn, _), w in zip(L, q)]
    return out


def tube_of(rg, sid, M, extra=None):
    x = rg.by[sid]
    try:
        sl, h, _ = PM.slabs(rg.V[sid], x["f"], cluster=x["sys"] != "muscle")
        return PM.tube(rg.V[sid], rg.posed(sid, M, extra), sl, h, x["f"])
    except Exception:  # noqa: BLE001  (a structure too short or not elongated: no centreline)
        return None


def excess(m):
    """how far a tube is over the q384 limits (0 = within, with a margin of MARGIN of each)"""
    return sum(max(0.0, x - 1 + MARGIN) for x in (m["bend_add"] / LIM["bend_add"], LIM["xsec"] / max(m["xsec"], 1e-6), abs(m["dlen"]) / LIM["dlen"])) if m else 0.0


def worse(m0, m1):
    """does the pose put the structure (further) out of the q384 limits than it was?"""
    if m0 is None or m1 is None:
        return False
    return (m1["bend_add"] > LIM["bend_add"] and m1["bend_add"] > m0["bend_add"] + 1.0) or (m1["xsec"] < LIM["xsec"] and m1["xsec"] < m0["xsec"] - 0.02) \
        or (abs(m1["dlen"]) > LIM["dlen"] and abs(m1["dlen"]) > abs(m0["dlen"]) + 0.3)


def run(key, page_dir, rig_path, out=None, cache=None, rep=None, skin=True):
    rg = Rig(key, page_dir, rig_path, cache)
    if skin:
        rg.skin(page_dir, cache)
    if rg.rig.get("q478"):
        raise SystemExit("%s already carries the Q478 correctives: start from the rig before this round" % rig_path)
    dof0 = {j["id"]: j["dof"][0] for j in rg.rig["joints"]}
    cors, report, gaps = [], {}, {}
    for jt in ("elbow", "hip"):
        for sd in "lr":
            jid = "%s_%s" % (jt, sd)
            nodes = NODES[jt]; assert nodes[-1] == round(dof0[jid]["hi"]), (jid, dof0[jid]["hi"])
            tubes = [Tube(rg, t % sd, sd, j, p) for t, (j, p) in RULE.items() if j == jt]
            tubes.sort(key=lambda t: ORDER.index(t.id[:-2] + "_%s"))
            for n_, t in enumerate(tubes):
                if t.rg.by[t.id]["sys"] != "muscle":
                    t.link([o for o in tubes[:n_] if o.rg.by[o.id]["sys"] != "muscle"])
                d = np.zeros((t.n, 3))
                for a in nodes:
                    M = rg.M({jid: {"flex": a}}); best = None
                    for it in range(SKIN_IT + 1):
                        q = t.solve(a, d)
                        if not skin or jt != "elbow":
                            best = (None, q); break
                        o = rg.outside(jt, a, t.id, t.shift(a)) & ~rg.outside(jt, a, t.id)
                        m = tube_of(rg, t.id, M, np.einsum("nji,nj->ni", rg.turn(t.id, M), t.shift(a)))
                        c = (round(excess(m), 3), int(o.sum()))       # the q384 limits first, then the skin
                        if best is None or c < best[0]:
                            best = (c, q)
                        w = np.unique(np.round(t.u[o]).astype(int))      # slabs that would come out of the posed skin where they did not before: held harder
                        if not len(w):
                            break
                        for k in w:
                            t.hold[a][max(0, k - 2):k + 3] *= HOLD
                    d = t.d[a] = best[1]
                    if best[0] and max(best[0]) > 0:
                        print("   %s %d: over the limits by %.3f, %d vertices newly outside the skin" % (t.id, a, *best[0]), flush=True)
            comp = companions(rg, tubes, jt, sd)
            gx = [float(dof0[jid]["q0"])] + [float(a) for a in nodes]
            ent = {}
            pose = {a: rg.M({jid: {"flex": a}}) for a in nodes}

            def put(sid, disp, lam=1.0):
                """disp {angle: posed displacement} -> (rest-space offsets per node, metrics per angle)"""
                off = {a: np.einsum("nji,nj->ni", rg.turn(sid, pose[a]), lam * disp[a]) for a in nodes}
                return off, {a: tube_of(rg, sid, pose[a], off[a]) for a in nodes}

            def note(sid, off, m1, disp, lam):
                ent[sid] = {i + 1: off[a] for i, a in enumerate(nodes)}
                for a in nodes:
                    m0 = tube_of(rg, sid, pose[a])
                    if m0:
                        report.setdefault(sid, {})["%s %d" % (jid, a)] = [[round(m[k], 2) for k in ("bend_add", "xsec", "dlen")] for m in (m0, m1[a])] + [round(float(lam * np.linalg.norm(disp[a], axis=1).max()), 1)]
            for t in tubes:
                disp = {a: t.shift(a) for a in nodes}
                note(t.id, *put(t.id, disp), disp, 1.0)
            for n_, t in enumerate(tubes):                  # contacts between the solved tubes themselves
                for o in tubes[:n_]:
                    d, nn = cKDTree(o.v).query(t.v); i = np.where(d <= JOIN_MM)[0]
                    if len(i):
                        g0 = {a: (rg.posed(t.id, pose[a])[i], rg.posed(o.id, pose[a])[nn[i]]) for a in nodes}
                        if "biceps" in t.id:
                            continue
                        gv = {a: round(float((np.linalg.norm(p + t.shift(a, i) - q - o.shift(a, nn[i]), axis=1) - np.maximum(np.linalg.norm(p - q, axis=1), JOIN_MM)).max()), 1) for a, (p, q) in g0.items()}
                        gaps["%s|%s" % (t.id, o.id)] = [1.0, max(gv.values()), 0, gv]
            for sid, L in comp.items():
                disp = {a: sum(w[:, None] * t.shift(a, nn) for t, w, nn in L) for a in nodes}
                m0 = {a: tube_of(rg, sid, pose[a]) for a in nodes}
                con = []                                   # contacts at rest: (tube, own vertices, tube vertices)
                for t, _, _ in L:
                    d, nn = cKDTree(t.v).query(rg.V[sid]); i = np.where(d <= JOIN_MM)[0]
                    if len(i):
                        con.append((t, i, nn[i]))
                out0 = {a: rg.outside(jt, a, sid).sum() for a in nodes} if skin else {}
                best = None
                for lam in LAMBDA:
                    off, m1 = put(sid, disp, lam)
                    n = sum(worse(m0[a], m1[a]) + (skin and (rg.outside(jt, a, sid, lam * disp[a]).sum() > out0[a] + 2)) for a in nodes); gv = {a: 0.0 for a in nodes}
                    for t, i, j in con:
                        for a in nodes:
                            p, q = rg.posed(sid, pose[a])[i], rg.posed(t.id, pose[a])[j]
                            gv[a] = max(gv[a], float((np.linalg.norm(p + lam * disp[a][i] - q - t.shift(a, j), axis=1) - np.maximum(np.linalg.norm(p - q, axis=1), JOIN_MM)).max()))
                    g = max(gv.values()); c = (g > GAP_MM, n, -lam)
                    if best is None or c < best[0]:
                        best = (c, lam, off, m1, g, gv)
                    if n == 0 and g <= GAP_MM:
                        break
                c, lam, off, m1, g, gv = best
                gaps[sid] = [lam, round(g, 2), int(c[1]), {a: round(x, 1) for a, x in gv.items()}]
                if lam > 0:
                    note(sid, off, m1, disp, lam)
            e2 = {}
            for sid, nd in ent.items():
                m = np.max([np.abs(o).max(1) for o in nd.values()], 0) > UNIT / 2
                if m.any():
                    e2[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nd.items()})
            cors.append(dict(id="%s_q478" % jid, src=jid, gx=gx, gy=[0.0], ent=e2))
            print("%s %s: tubes %d, companions %d, vertices %d" % (key, jid, len(tubes), len(e2) - len(tubes), sum(len(v[0]) for v in e2.values())), flush=True)
    import psd_q403 as P3
    new, blob = P3.pack(cors, unit=UNIT)
    src = json.loads(Path(rig_path).read_text(encoding="utf-8"))
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["rig"]["q478"] = dict(rule="glide correctives of long structures at the elbow and the hip (scripts/anatomy/q478/glide_q478.py)",
                              note="display rule, not anatomy: smallest shift of the centreline that keeps bend, length and bone clearance; the numbers are this project's convention",
                              structures=[t for t in RULE], nodes=NODES, companions_mm=COMP)
    if out:
        src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print("wrote %s (+%.0f KB raw)" % (out, len(blob) / 1024), flush=True)
    rg.cors = cors
    if rep:
        Path(rep).write_text(json.dumps(dict(tubes=report, companions=gaps), default=float), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--cache"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
