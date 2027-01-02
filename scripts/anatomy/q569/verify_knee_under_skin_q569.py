#!/usr/bin/env python3
"""Q569 verifier: every soft structure that reaches within 200 mm of a knee against the posed skin, and the skin itself (Base · Male /
Base · Female; offline replica of the page's own pose rig).

    python3 scripts/anatomy/q569/verify_knee_under_skin_q569.py <built page dir> [<another>] --ref REFROOT [--json OUT] [--cache DIR] [--rig RIG.json]

Cells, both sides, against the reference build:
  skin   per structure: vertices outside the posed skin (q394 test) that were not at rest, as the rig poses them and as the page shows them
         (q505 thickening): 0 at a solved pose (knee 90..140, hip 0 / 90), elsewhere not more than the reference;
         points on faces (centroid, edge midpoints) outside: not more than the reference, the sum left is printed;
  sheet  skin: seams between pieces closed (<= 0.05 mm wider than the reference), no new face turned over against its neighbours' reference
         direction (> 90 deg), edges not stretched / squeezed more (1st / 99th percentile within 0.1), sheet thickness within 0.5 mm,
         the overlap of the calf and thigh walls not larger than the reference's (faces, + 2);
  shape  enclosed volume of each muscle within 2 % of the reference;  step: largest vertex step per 2.5 deg <= reference + 1 mm;
  bone   vertices > 1 mm inside a knee bone <= max(reference, rest) + 10 % + 2;
  held   vertices of a Q503 footprint (s > 0.99) do not move;  kept: weights and all earlier correctives identical, rest identical.
Prints Q569_VERIFY_OK / Q569_VERIFY_FAIL n."""
from __future__ import annotations

import base64
import gc
import hashlib
import json
import pickle
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q502"))
import knee_under_skin_q569 as Q  # noqa: E402
import verify_popliteus_q502 as VP  # noqa: E402

L, U = Q.L, Q.U
KN = [90.0, 97.5, 100.0, 107.5, 110.0, 113.75, 120.0, 123.75, 125.0, 130.0, 133.75, 135.0, 138.75, 140.0]
POSES = [(0, k) for k in KN] + [(90, k) for k in (90.0, 110.0, 120.0, 130.0, 140.0)] + [(h, k) for h in (30, 60) for k in (90.0, 120.0, 140.0)]
STEPS = [float(a) for a in np.arange(70, 140.1, 2.5)]
BATCH = 4
BAD: list[str] = []


def solved(h, k):
    return h in Q.HIPS_A and k in Q.NODES and k in Q.NODES_B


def say(ok, msg, quiet=False):
    if not ok or not quiet:
        print(("OK   " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)


def volume(P, f):
    a, b, c = P[f[:, 0]], P[f[:, 1]], P[f[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def measure(key, d, rigp, cache):
    rg = L.KQ.Knee(key, str(d), str(rigp)).rg; S = {sd: Q.Side(rg, sd) for sd in "lr"}; M0 = rg.M({}); r = dict(out={}, sheet={}, st={}, rest={}, pos={})
    bones = {sd: L.Bones(rg, sd) for sd in "lr"}
    import psd_q403 as P3
    for n in range(0, len(POSES), BATCH):
        E = L.skin_eval(d, rigp, POSES[n:n + BATCH], cache); pg = E.pg; V0 = E.sk["rest"].outer.V
        off = dict(zip(pg.skin_ids, np.cumsum([0] + [len(pg.V[k]) for k in pg.skin_ids])))
        if n == 0:
            grp = [np.array([off[k] + int(v) for k, v in zip(ks, vs)]) for ks, vs in P3.seam_groups(pg)]; r["V0"] = V0; r["F"] = E.sk["rest"].outer.F
        for h, k in POSES[n:n + BATCH]:
            sk = E.sk[L.state(h, k)]; V = sk.outer.V
            for sd in "lr":
                side = S[sd]; side.off = off; M = rg.M(L.pose_of(sd, h, k))
                for sid in side.ids:
                    c = Q.outside(side, E, k, sid, h, M)
                    mm = 0.0
                    if c[0]:
                        P = rg.posed(sid, M)[side.near[sid]]; o = E.test(L.state(h, k), P); mm = float(o[1][o[0]].max())
                    r["out"].setdefault(sid, {})[h, k] = c + (round(mm, 1),)
                near = np.linalg.norm(V0 - side.J, axis=1) < 220; F = sk.outer.F; f = F[near[F].all(1)]; C0 = V0[f].mean(1); C = V[f].mean(1)
                N = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]]); A = np.linalg.norm(N, axis=1); N /= np.maximum(A, 1e-12)[:, None]
                e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); e = np.unique(e, axis=0)
                le = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1) / np.maximum(np.linalg.norm(V0[e[:, 0]] - V0[e[:, 1]], axis=1), 1e-6)
                un = np.unique(f); inn = np.setdiff1d(np.unique(sk.inner.F), un); inn = inn[near[inn]]; d0, j = cKDTree(V0[un]).query(V0[inn])
                gap = max((float(np.linalg.norm(V[g] - V[g[0]], axis=1).max()) for g in grp if near[g].any()), default=0)
                cross = int((~U.parity_outside(V, sk.parity_F, C + .3 * N)).sum())
                r["sheet"][sd, h, k] = dict(seam=gap, N=N, e=np.percentile(le, [1, 99]), thick=float(np.median(np.abs(np.linalg.norm(V[inn] - V[un][j], axis=1) - d0))), cross=cross)
        del E; gc.collect()
    for sd in "lr":
        for sid in S[sd].ids + [i for i in S[sd].skins if np.linalg.norm(rg.V[i] - S[sd].J, axis=1).min() < 200]:
            f = np.asarray(rg.by[sid]["f"], int); PP = [rg.posed(sid, rg.M(L.pose_of(sd, 0, a))) for a in STEPS]; soft = sid in S[sd].near
            x = dict(step=max(float(np.linalg.norm(q - p, axis=1).max()) for p, q in zip(PP, PP[1:])), rest=rg.posed(sid, M0))
            if soft:
                x["vol"] = {a: volume(PP[STEPS.index(a)], f) for a in (90.0, 110.0, 120.0, 130.0, 140.0)} if rg.by[sid]["sys"] == "muscle" else {}
                x["bone"] = {a: int((bones[sd](PP[STEPS.index(a)], rg.M(L.pose_of(sd, 0, a)))[0] < -1).sum()) for a in (90.0, 110.0, 120.0, 140.0)}
                x["bone0"] = int((bones[sd](x["rest"], M0)[0] < -1).sum())
                x["P"] = {a: PP[STEPS.index(a)] for a in (110.0, 140.0)}
            r["st"][sid] = x
    return r


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv); opt = {}
    for o in ("--json", "--ref", "--cache", "--rig"):
        if o in args:
            k = args.index(o); opt[o] = args[k + 1]; del args[k:k + 2]
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; T = "F" if key == "base_f" else "M"; rd = Path(opt["--ref"]).resolve() / d.name
            for w in "no":
                (Path(t) / (key + w)).mkdir()
            rn, ro = VP.V.rig_of(d, Path(t) / (key + "n")), VP.V.rig_of(rd, Path(t) / (key + "o")); c = (opt["--cache"] + "_" + key) if "--cache" in opt else None
            if "--rig" in opt:                     # a rig that is not in a page yet
                rn = Path(opt["--rig"])
            f = Path(c or t) / ("q569_ref_%s.pkl" % hashlib.sha1(ro.read_bytes() + Path(Q.__file__).read_bytes() + Path(__file__).read_bytes()).hexdigest()[:16])
            R = pickle.loads(f.read_bytes()) if f.exists() else measure(key, rd, ro, c)      # the reference build's numbers are kept in the cache
            f.write_bytes(pickle.dumps(R)); N = measure(key, d, rn, c); tot = np.zeros(6, int)
            for sid in N["out"]:
                for p, v in N["out"][sid].items():
                    q = R["out"][sid][p]; z = solved(*p); tot += np.array(v[:3] + q[:3]); tag = "[%s] %s hip %g knee %g" % (T, sid, *p)
                    say(v[0] <= (0 if z else q[0]) and v[1] <= (0 if z else q[1]), "%s%s: outside the skin %d, as shown %d (ref %d, %d), deepest %.1f mm (ref %.1f)" % (tag, "" if z else " (between)", v[0], v[1], q[0], q[1], v[3], q[3]), True)
                    say(v[2] <= q[2], "%s: face points outside %d (ref %d)" % (tag, v[2], q[2]), True)
            print("NOTE [%s] all structures, all poses: vertices outside %d -> %d, as shown %d -> %d, face points %d -> %d" % (T, tot[3], tot[0], tot[4], tot[1], tot[5], tot[2]))
            for p, n in N["sheet"].items():
                q = R["sheet"][p]; tag = "[%s] skin, knee %s, hip %g knee %g" % (T, *p); fl = int(((n["N"] * q["N"]).sum(1) < 0).sum())
                say(n["seam"] <= q["seam"] + .05, "%s: widest seam %.2f mm (ref %.2f)" % (tag, n["seam"], q["seam"]), True)
                say(fl == 0, "%s: faces turned over %d" % (tag, fl), True)
                say(abs(n["e"] - q["e"]).max() <= 0.1, "%s: edge stretch p1 / p99 %.2f / %.2f (ref %.2f / %.2f)" % (tag, *n["e"], *q["e"]), True)
                say(n["thick"] <= q["thick"] + .5, "%s: sheet thickness change %.2f mm (ref %.2f)" % (tag, n["thick"], q["thick"]), True)
                say(n["cross"] <= q["cross"] + 2, "%s: wall faces inside the other segment %d (ref %d)" % (tag, n["cross"], q["cross"]), True)
            fs = L.LG.footprint_s(key, str(d), str(rn), [s for s in N["st"] if "P" in N["st"][s]])
            for sid, n in N["st"].items():
                q = R["st"][sid]; tag = "[%s] %s" % (T, sid)
                say(n["step"] <= q["step"] + 1, "%s: largest vertex step per 2.5 deg %.1f mm (ref %.1f)" % (tag, n["step"], q["step"]), True)
                say(np.abs(n["rest"] - q["rest"]).max() < 1e-9, "%s: rest identical" % tag, True)
                for a, v in n.get("vol", {}).items():
                    say(abs(v / q["vol"][a] - 1) <= .02, "%s knee %g: volume %+.2f %%" % (tag, a, 100 * (v / q["vol"][a] - 1)), True)
                for a, v in n.get("bone", {}).items():
                    say(v <= 1.1 * max(q["bone"][a], n["bone0"]) + 2, "%s knee %g: > 1 mm inside bone %d (ref %d, rest %d)" % (tag, a, v, q["bone"][a], n["bone0"]), True)
                if "P" in n:
                    h = fs[sid] > .99
                    for a, P in n["P"].items():
                        m = float(np.abs(P[h] - q["P"][a][h]).max()) if h.any() else 0.0; say(m < .06, "%s knee %g: footprint moved %.2f mm" % (tag, a, m), True)
            jn, jo = json.loads(rn.read_text()), json.loads(ro.read_text()); cn, co = (zlib.decompress(base64.b64decode(j["corrective_zlib_b64"])) for j in (jn, jo))
            ln, lo = jn["rig"]["correctives_1d"], jo["rig"]["correctives_1d"]
            say(jn["weights_zlib_b64"] == jo["weights_zlib_b64"] and jn["rig"]["skin"] == jo["rig"]["skin"] and cn[:len(co)] == co and ln[:len(lo)] == lo,
                "[%s] weights and all earlier correctives identical to the reference (%d -> %d one-dof entries)" % (T, len(lo), len(ln)))
            out[T] = {w: {s: {"%g_%g" % p: v for p, v in x.items()} for s, x in r["out"].items()} for w, r in (("new", N), ("ref", R))}
    if "--json" in opt:
        Path(opt["--json"]).write_text(json.dumps(out))
    print("Q569_VERIFY_OK" if not BAD else "Q569_VERIFY_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
