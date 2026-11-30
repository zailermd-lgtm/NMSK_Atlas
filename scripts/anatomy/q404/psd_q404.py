#!/usr/bin/env python3
"""Q404: pose-space correctives ("keep the cover", Q403) for more joints: elbow and knee (one dof, flexion) and hip (flexion x
abduction), Base · Male / Base · Female.

    python3 scripts/anatomy/q404/psd_q404.py nodes --joint elbow|knee|hip --page-dir DIR --rig RIG.json --out NODES [--part i/n]
    python3 scripts/anatomy/q404/psd_q404.py build --joint J[,J2..] --page-dir DIR --rig RIG.json --nodes-dir NODES[,N2..] --out RIG1.json

The sample rule, the storage and the seam handling are Q403's (scripts/anatomy/q403/psd_q403.py: node / pack / seam_average);
only the pose space and the region change:
  elbow, knee  one coordinate (flexion), nodes at the joint's rest value, 45, 90, 120 and its upper limit; linear between nodes.
               Stored in rig["correctives_1d"] (gy = [0]): the format of rig["correctives"] with a single row; pose.js / fk.py
               read both lists (corWeights / cor_weights treat a one-value axis as constant).
  hip          flexion x abduction: flexion {rest, 45, 90, upper limit} x abduction {rest, upper limit} (adduction and extension
               clamp to the rest row / column: no offset), in rig["correctives"].
  region       vertices within ROI mm of the joint centre on that side (elbow 130, knee 170, hip 230 mm) -- so that the hip and
               knee regions meet in mid-thigh without overlapping much; where two correctives of one limb do overlap their offsets
               add (each is computed with the other joint at rest).
Each node poses BOTH sides at the node value, all other joints at rest. The rest node carries nothing: rest and every pose with
these joints at rest are exactly as before. Technique: pose-space deformation (Lewis, Cordner & Fong, SIGGRAPH 2000); the
keep-the-cover rule and the grids are this project's display convention (badged, docs/Q404_anatomy_final.md)."""
from __future__ import annotations

import argparse, base64, json, sys, time, zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q403"))
import psd_q403 as P3  # noqa: E402

U = P3.U
ROI = {"elbow": 130.0, "knee": 170.0, "hip": 230.0}
ONE_D = ("elbow", "knee")


def grid(rig, joint, side="l"):
    if joint == "shoulder":
        return P3.grid(rig, side)
    J = {j["id"]: j for j in rig["joints"]}[f"{joint}_{side}"]
    d = J["dof"]
    f0 = d[0]["q0"]
    if joint in ONE_D:
        gx = sorted(set([f0, 45.0, 90.0, 120.0, float(d[0]["hi"])]))
        return gx, [0.0], (f0, 0.0)
    a0 = d[1]["q0"]
    gx = sorted(set([f0, 45.0, 90.0, float(d[0]["hi"])]))
    gy = sorted(set([a0, float(d[1]["hi"])]))     # no adduction row: both legs adducted alike would cross each other (a sample artefact)
    return gx, gy, (f0, a0)


class Ctx(P3.Ctx):
    """psd_q403.Ctx for another joint (its region selection uses self.sides = the joint's centres)"""
    def __init__(self, page, rig_path, joint, cache=None):
        self.joint = joint
        roi = ROI[joint]
        # psd_q403.Ctx loads page / rig / sheet classes (its shoulder region is left empty: roi ~ 0); the region is made here
        P3.Ctx.__init__(self, page, rig_path, cache, roi=1e-9)
        J = self.J
        self.sides = {s: np.array(J[f"{joint}_{s}"]["c"]) for s in "lr"}
        pg = self.pg
        inc, _ = pg.tested()
        C = np.vstack(list(self.sides.values()))
        near = lambda v: np.min(np.linalg.norm(v[:, None, :] - C[None], axis=2), 1) < roi  # noqa: E731
        self.sids = [k for k in inc if self.W[pg.idx[k]][0] != "rigid" and pg.sys[k] not in P3.NO_MOVE and near(pg.V[k]).any()]
        self.reg = {}
        for k in self.skin + self.sids:
            if self.W[pg.idx[k]][0] == "rigid":
                continue
            v = pg.V[k]; m = np.zeros(len(v), bool)
            for s, c in self.sides.items():
                m |= (np.linalg.norm(v - c, axis=1) < roi) & (np.sign(v[:, 0]) == np.sign(c[0]))
            if m.any():
                self.reg[k] = m
        self.sids = [k for k in self.sids if k in self.reg]
        self.ridx = {k: np.where(self.reg[k])[0] for k in self.reg}
        sk0 = U.Skin(self.skin, {k: pg.V[k] for k in self.skin}, pg.F, self.cls, seen=self.seen)
        for k in self.sids:
            so, _, _, _ = sk0.outer.query(pg.V[k][self.ridx[k]])
            self.ridx[k] = self.ridx[k][so > -P3.DEPTH]
        self.sids = [k for k in self.sids if len(self.ridx[k])]
        self._A = None
        print(f"Ctx {joint} {pg.d.name}: {len(self.sids)} structures, {sum(m.sum() for m in self.reg.values())} region vertices",
              flush=True)

    def state(self, fx, ab):
        j = self.joint
        if j in ONE_D:
            return {"j": {f"{j}_l": {"flex": fx}, f"{j}_r": {"flex": fx}}}
        return {"j": {f"{j}_l": {"flex": fx, "abd": ab}, f"{j}_r": {"flex": fx, "abd": ab}}}


FOLD_IT = 4
FOLD_ZERO = 8
FOLD_R = float(__import__("os").environ.get("Q404_FOLD_R", 30.0))   # mm
FOLD_MOVE = 0.05     # mm: a vertex with a smaller node offset does not count as moved


def chain_mask(pg, rig, W, joint, side):
    """{structure id: bool per vertex}: the vertex is bound (weight >= 0.5) to the joint's parent segment or to its child segment and
    the child's descendants -- the only tissue a corrective of that joint may move (Q404: the hand hangs beside the thigh at rest,
    within the hip's region, but it is not moved by the hip)"""
    J = {j["id"]: j for j in rig["joints"]}[f"{joint}_{side}"]
    par = [sg[1] for sg in rig["segs"]]
    keep = {J["par"], J["seg"]}
    changed = True
    while changed:
        changed = False
        for i, p_ in enumerate(par):
            if p_ in keep and i not in keep:
                keep.add(i); changed = True
    keep = np.array(sorted(keep))
    out = {}
    for k in pg.ids:
        o = W[pg.idx[k]]
        if o[0] == "rigid":
            out[k] = np.full(len(pg.V[k]), o[1] in set(keep.tolist()))
        else:
            out[k] = (np.isin(o[1], keep) * o[2]).sum(1) >= 0.5
    return out


def node_state(joint, fx, ab):
    if joint in ONE_D:
        return {"j": {f"{joint}_l": {"flex": fx}, f"{joint}_r": {"flex": fx}}}
    return {"j": {f"{joint}_l": {"flex": fx, "abd": ab}, f"{joint}_r": {"flex": fx, "abd": ab}}}


def fold_damp(pg, rig, W, blend, state, Dn, groups, log=print):
    """the corrective of one node must not fold the skin where the plain skinning does not: the skin is posed at the node without and
    with the offsets; around every face the offsets newly fold, the offsets are scaled down by a smooth ramp over FOLD_R mm (rest
    distance to the folded face's vertices: x 0.5 at the face in the first FOLD_IT rounds, x 0 after), until no face is newly folded
    or FOLD_IT + FOLD_ZERO rounds have run (a factor 0 is the plain skinning, which folds nothing new). Seam vertices of one group keep
    one factor (the smallest). Structures are not touched. -> newly folded faces per round"""
    from scipy.spatial import cKDTree
    M = U.fk(rig, state)
    keys = [k for k in Dn if k in set(pg.skin_ids) and W[pg.idx[k]][0] != "rigid"]
    fac, b0, fc, tr = {}, {}, {}, {}
    for k in keys:
        o = W[pg.idx[k]]; V = pg.V[k]; F = pg.F[k]
        mv = np.linalg.norm(Dn[k], axis=1) > FOLD_MOVE
        if not mv.any():
            continue
        fc[k] = np.where(mv[F].any(1))[0]
        b0[k] = P3.flipmask(V, blend(V, o[1], o[2], M), F, faces=fc[k])
        fac[k] = np.ones(len(V)); tr[k] = cKDTree(V)
    gmap = [(ks, vs) for ks, vs in groups if any(k in fac for k in ks)]
    hist = []
    for it in range(FOLD_IT + FOLD_ZERO):
        nnew = 0
        for k in list(fac):
            o = W[pg.idx[k]]; V = pg.V[k]; F = pg.F[k]
            b1 = P3.flipmask(V, blend(V + fac[k][:, None] * Dn[k], o[1], o[2], M), F, faces=fc[k])
            new = np.where(b1 & ~b0[k])[0]
            nnew += len(new)
            if not len(new):
                continue
            d = cKDTree(V[np.unique(F[new])]).query(V, distance_upper_bound=FOLD_R)[0]
            ramp = np.clip(np.nan_to_num(d, posinf=FOLD_R) / FOLD_R, 0, 1)
            lo = 0.5 if it < FOLD_IT else 0.0
            fac[k] = np.minimum(fac[k], fac[k] * (lo + (1 - lo) * ramp))
        hist.append(nnew)
        if not nnew:
            break
        for ks, vs in gmap:
            m = min(fac[k][v] if k in fac else 1.0 for k, v in zip(ks, vs))
            for k, v in zip(ks, vs):
                if k in fac:
                    fac[k][v] = m
    for k, f in fac.items():
        Dn[k] = Dn[k] * f[:, None]
    print(f"    fold damp {state}: newly folded faces per round {hist}", flush=True)
    return hist


def nodes(a):
    src = json.loads(Path(a.rig).read_text(encoding="utf-8"))["rig"]
    gx, gy, rest = grid(src, a.joint)
    L = [(fx, ab) for ab in gy for fx in gx if (fx, ab) != rest]
    i_, n_ = (int(x) for x in a.part.split("/"))
    L = L[i_::n_]
    ctx = Ctx(a.page_dir, a.rig, a.joint, a.cache)
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    for fx, ab in L:
        f = od / f"node_{fx:g}_{ab:g}.npz"
        if f.exists():
            continue
        t0 = time.time()
        off, rep = P3.node(ctx, fx, ab)
        rep["seconds"] = round(time.time() - t0, 1)
        np.savez_compressed(f, ids=np.array(list(off)), **{f"o{i}": v.astype(np.float32) for i, v in enumerate(off.values())},
                            rep=np.array(json.dumps(rep)))
        print(f"NODE {a.joint} {fx:g},{ab:g}: {len(off)} structures moved, {rep['seconds']}s; {rep['rounds'][0]} -> {rep['final']}", flush=True)


def damp(a):
    """fold-damp the node files of one joint (chain filter + seam average + fold_damp, as build --fold-damp does) -> OUT/node_*.npz
    (same format; rep gains 'fold_damp'). Lets the nodes be damped in parallel; build then reads the damped files."""
    pg = U.Page(a.page_dir, a.rig, a.cache)
    rig, W, _ = pg.rig()
    P3.PR._COR.pop(id(rig), None); rig = dict(rig); rig.pop("correctives", None); rig.pop("correctives_1d", None)
    blend = P3.PR.blend_of(rig)
    groups = P3.seam_groups(pg)
    joint = a.joint
    chain = None if joint == "shoulder" else {s: chain_mask(pg, rig, W, joint, s) for s in "lr"}
    gx, gy, rest = grid(rig, joint)
    L = [(fx, ab) for ab in gy for fx in gx if (fx, ab) != rest]
    i_, n_ = (int(x) for x in a.part.split("/"))
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    for fx, ab in L[i_::n_]:
        f = Path(a.nodes_dir) / f"node_{fx:g}_{ab:g}.npz"; g = od / f.name
        if g.exists():
            continue
        z = np.load(f)
        rep_ = json.loads(str(z["rep"]))
        Dn = {str(k): z[f"o{i}"].astype(np.float64) for i, k in enumerate(z["ids"])}
        if chain is not None:
            for k in Dn:
                Dn[k][~(chain["l"][k] | chain["r"][k])] = 0.0
        P3.seam_average(pg, Dn, groups)
        rep_["fold_damp"] = fold_damp(pg, rig, W, blend, node_state(joint, fx, ab), Dn, groups)
        Dn = {k: v for k, v in Dn.items() if np.abs(v).max() > P3.UNIT}
        np.savez_compressed(g, ids=np.array(list(Dn)), **{f"o{i}": v.astype(np.float32) for i, v in enumerate(Dn.values())},
                            rep=np.array(json.dumps(rep_)))
        print(f"DAMPED {joint} {fx:g},{ab:g}: {rep_['fold_damp']}", flush=True)


def build(a):
    """append the correctives of the joints to the rig (rig['correctives'] / rig['correctives_1d'] and the one blob)"""
    pg = U.Page(a.page_dir, a.rig, a.cache)
    rig, W, _ = pg.rig()
    srcj = json.loads(Path(a.rig).read_text(encoding="utf-8"))
    joints = a.joint.split(",")
    replace = "shoulder" in joints          # the whole corrective set is rebuilt (the Q403 shoulder nodes included)
    blob0 = b"" if replace else (zlib.decompress(base64.b64decode(srcj["corrective_zlib_b64"])) if srcj.get("corrective_zlib_b64") else b"")
    PR_ = P3.PR
    PR_._COR.pop(id(rig), None); rig = dict(rig); rig.pop("correctives", None); rig.pop("correctives_1d", None)   # pose without correctives
    blend = P3.PR.blend_of(rig)
    groups = P3.seam_groups(pg)
    side = {k: np.sign(pg.V[k][:, 0]) for k in pg.ids}
    for ks, vs in groups:
        sg_ = np.sign(np.mean([pg.V[k][v, 0] for k, v in zip(ks, vs)])) or 1.0
        for k, v in zip(ks, vs):
            side[k][v] = sg_
    force = {}
    for ks, vs in groups:
        for k, v in zip(ks, vs):
            force.setdefault(pg.idx[k], set()).add(int(v))
    add2, add1, info = [], [], {}
    buf = bytearray(blob0)
    damp = damp_ = {}
    for joint, nd_dir in zip(joints, a.nodes_dir.split(",")):
        J = {j["id"]: j for j in rig["joints"]}
        cors = {s: dict(id=("axilla_" + s) if joint == "shoulder" else f"{joint}_{s}_q404", src=f"{joint}_{s}", gx=grid(rig, joint, s)[0], gy=grid(rig, joint, s)[1], ent={}) for s in "lr"}
        gx, gy, rest = grid(rig, joint)
        sx = {s: np.sign(J[f"{joint}_{s}"]["c"][0]) for s in "lr"}
        used = []
        chain = None if joint == "shoulder" else {s: chain_mask(pg, rig, W, joint, s) for s in "lr"}
        for iy, ab in enumerate(gy):
            for ix, fx in enumerate(gx):
                if (fx, ab) == rest:
                    continue
                f = Path(nd_dir) / f"node_{fx:g}_{ab:g}.npz"
                if not f.exists():
                    raise SystemExit(f"missing node {f}")
                z = np.load(f)
                used.append(json.loads(str(z["rep"])))
                if "fold_damp" in used[-1]:
                    damp_[f"{joint} {fx:g},{ab:g}"] = used[-1]["fold_damp"]
                Dn = {str(k): z[f"o{i}"].astype(np.float64) for i, k in enumerate(z["ids"])}
                if chain is not None:      # only tissue bound to the joint's own chain (the side is decided per vertex below)
                    for k in Dn:
                        Dn[k][~(chain["l"][k] | chain["r"][k])] = 0.0
                P3.seam_average(pg, Dn, groups)
                if a.fold_damp:
                    damp[f"{joint} {fx:g},{ab:g}"] = fold_damp(pg, rig, W, blend, node_state(joint, fx, ab), Dn, groups)
                for k, D in Dn.items():
                    si = pg.idx[k]
                    for s in "lr":
                        m = (side[k] == sx[s]) & (np.linalg.norm(D, axis=1) >= P3.MIN_OFF)
                        if m.any():
                            cors[s]["ent"].setdefault(si, {})[iy * len(gx) + ix] = (np.where(m)[0], D[m])
        packed = []
        for s in "lr":
            ent = {}
            for si, nds in cors[s]["ent"].items():
                vi = np.unique(np.concatenate([v for v, _ in nds.values()]))
                pos = {v: i for i, v in enumerate(vi)}
                full = {}
                for n, (v, D) in nds.items():
                    A_ = np.zeros((len(vi), 3)); A_[[pos[x] for x in v]] = D; full[n] = A_
                ent[si] = (vi, full)
            cors[s]["ent"] = ent
            packed.append(cors[s])
        meta, blob = P3.pack(packed, P3.STORE_UNIT, {pg.idx[k]: pg.V[k] for k in pg.ids}, P3.CTRL_H, force)
        while len(buf) % 4:
            buf.append(0)
        base = len(buf)
        for c in meta:
            for e in c["ent"]:
                e[2] += base
        buf += blob
        (add1 if joint in ONE_D else add2).extend(meta)
        info[joint] = dict(grid=dict(flexion=gx, abduction=gy), roi_mm=ROI.get(joint, P3.ROI), structures=len({e[0] for c in meta for e in c["ent"]}),
                           vertices=int(sum(e[1] for c in meta for e in c["ent"])), blob_kb=round(len(blob) / 1024, 1),
                           nodes=[dict(node=r["node"], before=r["rounds"][0], after=r["final"]) for r in used])
        print(f"Q404_BUILD {joint}: {info[joint]['structures']} structures, {info[joint]['vertices']} vertex entries, {len(blob)/1024:.0f} KB raw", flush=True)
    r = srcj["rig"]
    if replace:
        r.pop("correctives", None); r.pop("correctives_1d", None)
    r["correctives"] = (r.get("correctives") or []) + add2
    if add1:
        r["correctives_1d"] = (r.get("correctives_1d") or []) + add1
    if a.fold_damp or damp_:
        info["fold_damp"] = dict(rule="per node: offsets halved on newly folded faces and their one-ring, %d rounds, then 0" % FOLD_IT,
                                 newly_folded_per_round=damp)
    r["q404_correctives"] = dict(rule="pose-space correctives for elbow / knee / hip (scripts/anatomy/q404/psd_q404.py; docs/Q404_anatomy_final.md)",
                                 source="pose-space deformation: Lewis, Cordner & Fong, SIGGRAPH 2000 (technique); grids and the keep-the-cover "
                                        "rule are this project's display convention", joints=info)
    srcj["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(buf), 9)).decode("ascii")
    Path(a.out).write_text(json.dumps(srcj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"Q404_BUILD_OK {pg.d.name}: correctives {len(r['correctives'])} + 1-D {len(r.get('correctives_1d') or [])}, blob "
          f"{len(buf)/1024:.0f} KB raw / {len(srcj['corrective_zlib_b64'])/1024:.0f} KB b64 -> {a.out}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["nodes", "build", "damp"])
    ap.add_argument("--joint", required=True)
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True)
    ap.add_argument("--cache")
    ap.add_argument("--out", required=True)
    ap.add_argument("--nodes-dir")
    ap.add_argument("--fold-damp", action="store_true", help="damp each node's skin offsets where they newly fold the skin")
    a = ap.parse_args(argv)
    {"nodes": nodes, "build": build, "damp": damp}[a.cmd](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
