#!/usr/bin/env python3
"""Q543 verifier: semimembranosus, sartorius and popliteus under the posed skin, the popliteus fold and vastus lateralis against the
bones, over the WHOLE knee range (between the solved nodes too) and with the hip flexed (Base · Male / Base · Female; offline replica
of the page's own pose rig).

    python3 scripts/anatomy/q543/verify_knee_late_q543.py <built page dir> [<another>] --ref REFROOT [--json OUT] [--cache DIR]

Cells, both sides:
  skin   vertices outside the posed skin (q394 test, eval_q399) that were not at rest: 0 (or not more than in the reference build where the
         pose is not a solved one: marked "between") - knee 90..140 in 2.5-deg steps, 1.25 from 110 (hip 0), hip 30 / 60 / 90 x knee 90 / 120 / 140
         (solved) and hip 15 / 45 / 75 x knee 120 / 130 / 140 (between);
         faces that cut through the skin between corners under it (centroid or an edge midpoint outside): not more than the reference,
         and the sum that is left is printed (NOT zero: the popliteal fold of the skin is closed there);
  fold   popliteus: added bend away from the femoral footprint <= 40 deg (the q502 limit) at knee 45..140 in 2.5-deg steps;
  bone   vastus lateralis: vertices > 1 mm inside a knee bone (exact mesh distance) <= rest + 10 % + 2 (the q509 limit), knee 0..140 in
         5-deg steps + the points between; semimembranosus / sartorius / popliteus: not more than the reference build + 10 % + 2;
  shape  enclosed volume within 2 % of the reference build, centre-line length within 1 % (+ 0.5 mm), at every 15 deg;
  step   no twitch: the largest step of a vertex over 2.5 deg of knee flexion (5..140) at most 1 mm above the reference build's;
  kept   weights and every earlier corrective identical to the reference build's, rest pose identical.
Prints Q543_LATE_VERIFY_OK / Q543_LATE_VERIFY_FAIL n."""
from __future__ import annotations

import base64
import gc
import json
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q502"))
import knee_late_q543 as L  # noqa: E402
import verify_popliteus_q502 as VP  # noqa: E402

K = L.KQ; G = L.G
BATCH = 8
SKIN_IDS = ("semimembranosus", "sartorius", "popliteus")
KN = [float(a) for a in np.arange(90, 110, 2.5)] + [float(a) for a in np.arange(110, 140.1, 1.25)]
SOLVED = [(h, k) for h in (30, 60, 90) for k in (90, 120, 140)]
BETWEEN = [(h, k) for h in (15, 45, 75) for k in (120, 130, 140)]
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def volume(P, f):
    a, b, c = P[f[:, 0]], P[f[:, 1]], P[f[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def measure(key, d, rigp, cache):
    rg = K.Knee(key, str(d), str(rigp)).rg; r = {}
    poses = [(0, k) for k in KN] + SOLVED + BETWEEN
    ids = ["%s_%s" % (b, sd) for b in SKIN_IDS + ("vastus_lateralis",) for sd in "rl"]
    skin = {i: {} for i in ids}
    for n in range(0, len(poses), BATCH):                          # in batches: one posed skin per pose is ~100 MB
        E = L.skin_eval(d, rigp, poses[n:n + BATCH], cache)
        for sid in ids:
            o0 = E.test("rest", rg.posed(sid, rg.M({})))[0]
            for h, k in poses[n:n + BATCH]:
                o = E.test(L.state(h, k), rg.posed(sid, rg.M(L.pose_of(sid[-1], h, k)))); m = o[0] & ~o0
                P = rg.posed(sid, rg.M(L.pose_of(sid[-1], h, k))); nf = 0
                if sid[:-2] in SKIN_IDS:
                    f = np.asarray(rg.by[sid]["f"], int); q = L.faces_out(E, L.state(h, k), P, f, o[1])[2]; nf = int((~o0[f[q]].any(1)).sum())
                skin[sid][h, k] = (int(m.sum()), round(float(o[1][m].max()), 1) if m.any() else 0.0, nf)
        del E; gc.collect()
    for b in SKIN_IDS + ("vastus_lateralis",):
        for sd in "rl":
            sid = "%s_%s" % (b, sd); x = r[sid] = dict(skin={}, bone={}, fold={}, shape={})
            bones = L.Bones(rg, sd); f = np.asarray(rg.by[sid]["f"], int)
            sl, _, _ = G.PM.slabs(rg.V[sid], f, cluster=False)
            M0 = rg.M({}); P0 = rg.posed(sid, M0); x["rest"] = P0
            x["skin"] = skin[sid]; x["bone_rest"] = int((bones(P0, M0)[0] < -1).sum())
            ang = sorted(set(np.arange(5, 140.1, 5)) | ({float(a) for a in L.BONE_NODES} if b == "vastus_lateralis" else set()))
            for a in ang if b == "vastus_lateralis" else [90, 120, 130, 140]:
                M = rg.M(L.pose_of(sd, 0, a)); x["bone"][float(a)] = int((bones(rg.posed(sid, M), M)[0] < -1).sum())
            for a in range(15, 141, 15):
                P = rg.posed(sid, rg.M(L.pose_of(sd, 0, a))); c = G.PM._centres(P, sl)
                x["shape"][a] = (volume(P, f), float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum()))
            PP = [rg.posed(sid, rg.M(L.pose_of(sd, 0, float(a)))) for a in np.arange(5, 140.1, 2.5)]
            x["step"] = [float(np.linalg.norm(q - p, axis=1).max()) for p, q in zip(PP, PP[1:])]
            if b == "popliteus":
                kn = type("Kn", (), dict(rg=rg))
                for a in np.arange(45, 140.1, 2.5):
                    x["fold"][float(a)] = round(VP.bends(kn, sid, sd, float(a))[0], 1)
    return r


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv); opt = {}
    for o in ("--json", "--ref", "--cache"):
        if o in args:
            k = args.index(o); opt[o] = args[k + 1]; del args[k:k + 2]
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = "F" if key == "base_f" else "M"
            rd = Path(opt["--ref"]).resolve() / d.name
            (Path(t) / (key + "n")).mkdir(); (Path(t) / (key + "o")).mkdir()
            rn, ro = VP.V.rig_of(d, Path(t) / (key + "n")), VP.V.rig_of(rd, Path(t) / (key + "o"))
            c = (opt["--cache"] + "_" + key) if "--cache" in opt else None
            N, R = measure(key, d, rn, c), measure(key, rd, ro, c)
            for sid in N:
                n, q = N[sid], R[sid]; b = sid[:-2]
                if b in SKIN_IDS:
                    nfs = [0, 0]
                    for (h, k), (cnt, mm, nf) in n["skin"].items():
                        node = (h in L.HIPS and k in L.SKIN_NODES); lim = 0 if node else q["skin"][h, k][0]
                        limf = q["skin"][h, k][2]; nfs[0] += nf; nfs[1] += limf
                        say(nf <= limf, "[%s] %s hip %g knee %g%s: faces with a point outside the skin %d (ref %d)" % (tag, sid, h, k, "" if node else " (between)", nf, q["skin"][h, k][2]))
                        say(cnt <= lim, "[%s] %s hip %g knee %g%s: outside the skin %d (ref %d), deepest %.1f mm (ref %.1f)" % (
                            tag, sid, h, k, "" if node else " (between)", cnt, q["skin"][h, k][0], mm, q["skin"][h, k][1]))
                    print("NOTE [%s] %s: faces cutting the skin, summed over the poses: %d -> %d" % (tag, sid, nfs[1], nfs[0]))
                else:
                    say(max(v[0] for v in n["skin"].values()) == 0, "[%s] %s: never outside the skin" % (tag, sid))
                for k, cnt in n["bone"].items():
                    lim = 1.1 * (n["bone_rest"] if b == "vastus_lateralis" else max(q["bone"][k], n["bone_rest"])) + 2
                    say(cnt <= lim, "[%s] %s knee %g: > 1 mm inside bone %d (ref %d, rest %d)" % (tag, sid, k, cnt, q["bone"][k], n["bone_rest"]))
                for k, v in n["fold"].items():
                    say(v <= 40.0, "[%s] %s knee %g: added bend %.1f deg <= 40 (ref %.1f)" % (tag, sid, k, v, q["fold"][k]))
                for k, (v, l_) in n["shape"].items():
                    v0, l0 = q["shape"][k]
                    say(abs(v / v0 - 1) <= 0.02 and abs(l_ - l0) <= 0.01 * l0 + 0.5, "[%s] %s knee %d: volume %+.2f %%, length %+.1f mm against the reference" % (tag, sid, k, 100 * (v / v0 - 1), l_ - l0))
                say(max(n["step"]) <= max(q["step"]) + 1.0, "[%s] %s: largest vertex step per 2.5 deg %.1f mm (ref %.1f)" % (tag, sid, max(n["step"]), max(q["step"])))
                say(np.abs(n.pop("rest") - q.pop("rest")).max() < 1e-9, "[%s] %s: rest pose identical" % (tag, sid))
            jn, jo = json.loads(rn.read_text()), json.loads(ro.read_text())
            cn, co = (zlib.decompress(base64.b64decode(j["corrective_zlib_b64"])) for j in (jn, jo))
            ln, lo = jn["rig"]["correctives_1d"], jo["rig"]["correctives_1d"]
            say(jn["weights_zlib_b64"] == jo["weights_zlib_b64"] and jn["rig"]["skin"] == jo["rig"]["skin"] and cn[:len(co)] == co and ln[:len(lo)] == lo,
                "[%s] weights and all earlier correctives identical to the reference (%d -> %d one-dof entries)" % (tag, len(lo), len(ln)))
            out[tag] = {w: {s: {m: {str(k): v for k, v in x[m].items()} for m in ("skin", "bone", "fold")} for s, x in r.items()} for w, r in (("new", N), ("ref", R))}
    if "--json" in opt:
        Path(opt["--json"]).write_text(json.dumps(out, indent=1))
    print("Q543_LATE_VERIFY_OK" if not BAD else "Q543_LATE_VERIFY_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
