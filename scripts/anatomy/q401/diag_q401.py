#!/usr/bin/env python3
"""Q401 diagnosis: in the arm / trunk states, which skin pieces lie over the structures that are outside, how far the skin point
over each outside vertex travelled vs the vertex, and which bones the skin vs the structure follow (weights summed per bone group:
trunk = thoracic / lumbar vertebrae + pelvis, clav, scap, hum, forearm, neck).

    python3 scripts/anatomy/q401/diag_q401.py PAGE_DIR CENSUS.json OUT.json [states] [--cache DIR]

CENSUS.json: the verifier's --json (scripts/anatomy/q394/verify_under_skin_q394.py) of the page. Per state and outside structure:
the skin piece owning the closest POSED outer triangle, the skin piece over the vertex at REST (closest inner-sheet point), the
mean travel of that skin point and of the vertex (mm), their mean relative travel, and the bone-group weights of each. Reads only."""
import sys, json, pickle, time
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
for p in ("q399", "q398", "q394", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / p))
import eval_q399 as EV
import rig_q398 as RQ

args = [x for x in sys.argv[1:] if not x.startswith("--")]
cache = sys.argv[sys.argv.index("--cache") + 1] if "--cache" in sys.argv else None
if cache in args:
    args.remove(cache)
page, cen, outp = args[:3]
states = (args[3] if len(args) > 3 else "sh_abd,sh_flex,arm_elbow,trunk").split(",")
t0 = time.time()
E = EV.Eval(Path(page), None, states=["rest"] + states, cache=cache)
pg = E.pg
rig, Wd, _ = pg.rig()
segs = [s[0] for s in rig["segs"]]; nseg = len(segs)


def grp(n):
    if n.startswith(("vT", "vL")) or n == "pelvis": return "trunk"
    for g in ("clav", "scap", "hum"):
        if n.startswith(g): return g + n[-2:]
    if n.startswith(("uln", "rad", "hand")): return "forearm" + n[-2:]
    if n.startswith(("vC", "head")): return "neck"
    return "other"


G = sorted({grp(n) for n in segs}); gi = np.array([G.index(grp(n)) for n in segs])


def grpw(W):
    out = np.zeros((len(W), len(G)))
    for j in range(len(G)):
        out[:, j] = W[:, gi == j].sum(1)
    return out


offs = np.r_[0, np.cumsum([len(pg.V[k]) for k in pg.skin_ids])]
skinW = np.vstack([RQ.dense_of(Wd[pg.idx[k]], len(pg.V[k]), nseg) for k in pg.skin_ids])
piece_of = np.repeat(np.arange(len(pg.skin_ids)), np.diff(offs))
skr = E.sk["rest"]
C = json.load(open(cen))["states"]
rep = {"groups": G, "states": {}}
for s in states:
    sk = E.sk[s]
    per_piece = {}; per_struct = {}
    for k in C.get(s, {}):
        v = pg.V[k]; o = E.W[pg.idx[k]]
        P = E.pose(s, v, o)
        out, so, si, hid, sown = E.test(s, P)
        idx = np.where(out)[0]
        if not len(idx):
            continue
        # skin over the vertex at rest: closest inner-sheet point (barycentric), posed with the same skin vertices
        _, q, ti, _ = skr.inner.query(v[idx])
        F = skr.inner.F[ti]
        b = RQ.bary(q, skr.inner.V[F[:, 0]], skr.inner.V[F[:, 1]], skr.inner.V[F[:, 2]])
        qp = sum(b[:, j:j + 1] * sk.inner.V[F[:, j]] for j in range(3))
        dsk = qp - q; dst = P[idx] - v[idx]
        Ws = sum(b[:, j:j + 1] * skinW[F[:, j]] for j in range(3))
        Wst = RQ.dense_of(o, len(v), nseg)[idx] if o[0] == "skin" else np.eye(nseg)[np.full(len(idx), o[1])]
        gs, gt = grpw(Ws), grpw(Wst)
        # owner of the closest posed outer triangle
        _, _, tpo, _ = sk.outer.query(P[idx])
        own = sk.outer.own[tpo]
        rest_piece = piece_of[F[:, 0]]
        for p in np.unique(own):
            m = own == p; nm = pg.skin_ids[p]
            e = per_piece.setdefault(nm, dict(n=0, structs={}, max_mm=0.0))
            e["n"] += int(m.sum()); e["structs"][k] = int(m.sum()); e["max_mm"] = max(e["max_mm"], float(so[idx][m].max()))
        rp = {}
        for p in np.unique(rest_piece):
            rp[pg.skin_ids[p]] = int((rest_piece == p).sum())
        per_struct[k] = dict(sys=pg.sys[k], n=len(idx), max_mm=round(float(so[idx].max()), 2),
                             outer_piece_posed=sorted(((pg.skin_ids[p], int((own == p).sum())) for p in np.unique(own)), key=lambda x: -x[1])[:4],
                             skin_piece_rest=sorted(rp.items(), key=lambda x: -x[1])[:4],
                             disp_skin_mm=round(float(np.linalg.norm(dsk, axis=1).mean()), 1),
                             disp_struct_mm=round(float(np.linalg.norm(dst, axis=1).mean()), 1),
                             rel_mm=round(float(np.linalg.norm(dst - dsk, axis=1).mean()), 1),
                             skin_w={G[j]: round(float(gs[:, j].mean()), 2) for j in range(len(G)) if gs[:, j].mean() > 0.02},
                             struct_w={G[j]: round(float(gt[:, j].mean()), 2) for j in range(len(G)) if gt[:, j].mean() > 0.02})
    rep["states"][s] = dict(pieces={k: dict(v, structs=dict(sorted(v["structs"].items(), key=lambda x: -x[1])[:8]), max_mm=round(v["max_mm"], 2))
                                    for k, v in sorted(per_piece.items(), key=lambda kv: -kv[1]["n"])},
                            structs=dict(sorted(per_struct.items(), key=lambda kv: -kv[1]["max_mm"])))
    print(s, "pieces", [(k, v["n"], round(v["max_mm"], 1)) for k, v in sorted(per_piece.items(), key=lambda kv: -kv[1]["n"])[:12]], f"[{time.time()-t0:.0f}s]", flush=True)
json.dump(rep, open(outp, "w"), indent=1)
