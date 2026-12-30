#!/usr/bin/env python3
"""Q497: knee-flexion "glide" correctives for the pes anserinus muscles (sartorius, gracilis) of Base · Male / Base · Female,
the Q478 approach (scripts/anatomy/q478/glide_q478.py) carried to the knee.

    python3 scripts/anatomy/q497/knee_glide_q497.py base_m --page-dir DIR --rig RIG0.json --out RIG1.json [--cache DIR] [--json REP]

Cause (measured, knee_q497.py): skinning turns every vertex about the knee centre by a share of the angle, so a tissue keeps its place
relative to the joint: on this body sartorius passes the knee ~9 mm IN FRONT of the flexion axis and gracilis ~2.5 mm behind it, at every
angle. They therefore lengthen with flexion (sartorius +4.9 % at 120 degrees) and act as knee EXTENSORS in the pose, while the cited
actions (data/anatomy/muscle_actions_q283.json; Mohamed, Perry & Hislop 2002, doi:10.1016/s0268-0033(02)00070-0 "six knee flexor
muscles ... gracilis and sartorious") make both knee flexors: a flexor's line of action passes behind the axis (r x F).

THIS IS A DISPLAY RULE, NOT ANATOMY (badged "rule-based / our convention" on the page): per knee angle (NODES) the centre line moves as
little as possible so that, where it passes the knee (centre-line slabs within BAND mm of the flexion axis), it lies behind the axis by
GOAL mm along the joint's posed anterior direction (bisector of femur and tibia), ramped in from the rest place over RAMP degrees;
with the Q478 limits otherwise (added bend <= rest + b1, length within LMAX, bone clearance, smooth, held at the attachments: roi).
Vessels and nerves lying against a solved tube follow it (Q478 companions). The rest pose carries no offset."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q478"))
import glide_q478 as G  # noqa: E402

KNEE_SEGS = ("fem_%s", "tib_%s", "pat_%s")
NODES = [30, 45, 60, 75, 90, 105, 120, 140]
GOAL, RAMP, BAND = -10.0, 45.0, 30.0
MA_MIN = 5.0          # mm: the centre line is kept no longer than rest length - MA_MIN x (flexion in rad), i.e. it shortens with flexion
W0 = dict(G.W0, lat=6.0, b1=0.25, wb=10.0, wo=0.5, wk=4.0, wm=0.05)
RULE = {
    "sartorius_%s": dict(W0, roi=(60, 150), wc=0.5, wt=2.0, wl=2.0, lmax=0.10, wd=6e-4, clr=4.0),
    "gracilis_%s": dict(W0, roi=(60, 150), wc=0.5, wt=2.0, wl=2.0, lmax=0.10, wd=6e-4, clr=4.0),
    # already well behind the axis and shortening (measured -30 mm, -10 % at 120 deg): only held out of the posed femur / tibia
    "semitendinosus_%s": dict(W0, roi=(50, 130), wk=0.0, wm=0.0, wo=4.0, wc=0.5, wt=2.0, wl=2.0, lmax=0.12, wd=6e-4, clr=3.0),
    # the nerve that runs with sartorius / gracilis at the medial knee (recalled / unverified): moved with them, not left in front of the axis
    "saphenous_n_%s": dict(W0, roi=(60, 150), wm=0.0, wc=2.0, wt=2.0, wl=2.0, lmax=0.10, wd=2e-3, clr=3.0),
}
# Q514: with the tibia turning inwards about a medial axis as the knee bends (scripts/anatomy/q514/knee_kin_q514.py; Iwaki 2000,
# Johal 2005) the fibular head and the lateral calf come forward: biceps femoris (fibular head), plantaris and semitendinosus (k120)
# lengthened in flexion and read as extensors (semimembranosus: into bone), against the same cited flexor action (Mohamed, Perry & Hislop 2002). Same rule as
# gracilis (behind the axis by GOAL, shorter by MA_MIN per radian); semitendinosus keeps no "behind" pull (already well behind).
Q514_RULE = {
    # ma 10: the later rules (Q503 anchors, Q509 tendon share) took ~3 mm/rad off biceps femoris at 90-120 on the first Q514 run
    "biceps_femoris_%s": dict(W0, roi=(60, 150), wc=0.5, wt=2.0, wl=2.0, lmax=0.10, wd=6e-4, clr=4.0, ma=10.0),
    "plantaris_%s": dict(W0, roi=(60, 150), wc=0.5, wt=2.0, wl=2.0, lmax=0.10, wd=6e-4, clr=4.0),
    # semimembranosus (posteromedial tibia): on the first Q514 run its centre line entered the posed tibia / femur (verify_tendons_q509
    # 'inside bone' 152-206 vertices vs 86-146 on r36) and its moment arm fell to +1.2 mm at 120: held out of the bones and shortening
    # like semitendinosus (no "behind" pull: already ~16 mm behind)
    "semimembranosus_%s": dict(W0, roi=(50, 130), wk=0.0, wo=4.0, wc=0.5, wt=2.0, wl=2.0, lmax=0.12, wd=6e-4, clr=3.0),
}
_RULE0 = RULE
# Q514 round 4: on the Q514 knee (with the thigh-twist rule) the gracilis / sartorius shift came out of the skin at knee 45 (M gracilis
# 13 / 15 vertices, q512c 3; F 6 / 10, q512c 0 - verify via the knee-only skin test): the skin ease also tests knee 45 on q514 rigs
Q514_DENT = [("q514k45", {"knee_%s": {"flex": 45}}, 45, 75)]       # (state, pose, node, last node eased)
Q514_ST = dict(W0, roi=(50, 130), wk=0.0, wo=4.0, wc=0.5, wt=2.0, wl=2.0, lmax=0.12, wd=6e-4, clr=3.0)
ORDER = ["gracilis_%s", "sartorius_%s", "semitendinosus_%s", "saphenous_n_%s", "biceps_femoris_%s", "plantaris_%s", "semimembranosus_%s"]


def q514_rule(rig):
    """the RULE for this rig: a rig with the Q514 knee (rig["q514"]) adds biceps femoris / plantaris and the semitendinosus length term"""
    if not rig.get("q514") or RULE is not _RULE0:      # Q504 runs this module with its own RULE subset: left as given
        return RULE
    r = dict(RULE, **Q514_RULE); r["semitendinosus_%s"] = Q514_ST
    return r


def setup():
    G.SEGS["knee"] = KNEE_SEGS; G.DISTAL["knee"] = "ankle_%s"; G.GRID_R["knee"] = 150.0; G.NODES["knee"] = NODES


class KTube(G.Tube):
    def __init__(self, rg, sid, sd, par, ant0):
        super().__init__(rg, sid, sd, "knee", par)
        self.ant0 = ant0
        self.fem, self.tib = rg.names.index("fem_%s" % sd), rg.names.index("tib_%s" % sd)
        jk = {j["id"]: j for j in rg.rig["joints"]}["knee_%s" % sd]
        self.ax0 = np.array(jk["dof"][0]["a"], float); self.q0 = jk["dof"][0]["q0"]
        M = rg.M({}); self.s_rest = self.frame(M)[3](self.c0)

    def frame(self, M):
        R = M[self.fem][:3, :3]; J = R @ self.rg.J["knee_%s" % self.sd] + M[self.fem][:3, 3]
        a = R @ self.ax0; a /= np.linalg.norm(a)
        an = R @ self.ant0 + M[self.tib][:3, :3] @ self.ant0; an -= (an @ a) * a; an /= np.linalg.norm(an)

        def side(p):
            r = p - J; rp = r - np.outer(r @ a, a); k = int(np.argmin(np.linalg.norm(rp, axis=1)))
            return float(rp[k] @ an)
        return J, a, an, side

    def goal(self, ang):
        s0 = self.s_rest
        return min(s0, s0 + (GOAL - s0) * min(1.0, (ang - self.q0) / RAMP))

    def solve(self, ang, d0):
        P = self.par; M = self.rg.M({"knee_%s" % self.sd: {"flex": ang}})
        c1 = G.PM._centres(self.rg.posed(self.id, M), self.sl)
        J, a, an, _ = self.frame(M)
        act = np.where(self.free > 0.02)[0]; wd = P["wd"] / self.free[act] ** 2; L0 = self.l0.sum()
        wd = wd * self.hold.setdefault(ang, np.ones(self.n))[act]
        r1 = c1 - J; dax = np.linalg.norm(r1 - np.outer(r1 @ a, a), axis=1)
        band = np.clip(1.0 - (dax - BAND) / 15.0, 0, 1)            # slabs passing the knee: full weight within BAND mm of the axis
        sg = self.goal(ang)
        Lt = L0 - P.get("ma", MA_MIN) * np.radians(ang - self.q0)
        # Q514: optional length FLOOR (P["lo"] = [[deg, % of rest], ...], weight P["wlo"]; one-sided: no shorter than it, never held to it)
        Llo = L0 * (1 + np.interp(ang, *zip(*P["lo"])) / 100) if P.get("wlo") else None
        tg = [(k, w, t.shift(ang, j).mean(0)) for k, w, t, j in self.links]      # slabs lying on a tube solved before: drawn along with it

        def E(z):
            d = np.zeros((self.n, 3)); d[act] = z.reshape(-1, 3); p = c1 + d
            l = np.linalg.norm(np.diff(p, axis=0), axis=1); lr = l / self.l0 - 1.0
            Jt = P["wb"] * (np.maximum(np.linalg.norm(self._turns(p), axis=1) - self.b0 - P["b1"], 0) ** 2).sum()
            Jt += P["wc"] * (np.minimum(lr, 0) ** 2).sum() + P["wt"] * (np.maximum(lr, 0) ** 2).sum()
            Jt += P["wl"] * 1e4 * max(0.0, abs(l.sum() / L0 - 1.0) - P["lmax"]) ** 2
            Jt += (wd * ((d[act] ** 2).sum(1) + P["lat"] * (d[act] @ a) ** 2)).sum() + P["ws"] * (np.diff(d, axis=0) ** 2).sum()
            for k, w, D in tg:
                Jt += P["wj"] * w * ((d[k] - D) ** 2).sum()
            Jt += P["wm"] * max(0.0, l.sum() - Lt) ** 2
            if Llo is not None:
                Jt += P["wlo"] * max(0.0, Llo - l.sum()) ** 2
            Jt += P["wk"] * (band * np.maximum((p - J) @ an - sg, 0) ** 2).sum()
            sd = np.min([G.query(g, (p[act] - M[i][:3, 3]) @ M[i][:3, :3]) for i, g in self.g], 0)
            return Jt + P["wo"] * (np.maximum(self.clr[act] - sd, 0) ** 2).sum()
        r = minimize(E, d0[act].ravel(), method="L-BFGS-B", options=dict(maxiter=300, maxfun=100000))
        d = np.zeros((self.n, 3)); d[act] = r.x.reshape(-1, 3)
        self.d[ang] = d
        return d


SKIN_SIGMA = (8.0, 12.0, 16.0)      # mm (rest space): where a shift brings a vertex out of the posed skin, the shift is eased off around it


def skin_eval(page_dir, rig_path, cache, late=None):
    """the posed skin in the state where the shift lies nearest to the skin (hip and knee at 90, the q394 'hipknee' state)"""
    sys.path.insert(0, str(HERE.parent / "q399"))
    import eval_q399 as EV
    EV.U.STATES["knee120"] = {"j": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}}}
    st = ["hipknee", "knee120"]
    for name, pz, _ in (late or {}).get("states", ()):      # Q514 late pass: its own knee-only states (e.g. knee 140)
        if name not in st:
            EV.U.STATES[name] = {"j": {k % sd: v for sd in "lr" for k, v in pz.items()}}
            st.append(name)
    return EV.Eval(Path(page_dir).resolve(), str(rig_path), states=st, cache=cache)


def dent(rg, E, sid, sd, off, states=None):
    """ease the offsets off (Gaussian, SKIN_SIGMA) round the vertices that they would put outside the posed skin at hip 90 + knee 90 -> (off, n left)
    (states: [(eval state, pose, node), ...] tested together instead; the Q514 late pass adds knee 140). Q514 knee-45 states (Q514_DENT,
    4th element: last node) ease only the offsets of the nodes up to that one, so the deep-flexion path keeps its moment arm"""
    if E is None:
        return off, 0
    loc = []
    if states is None:
        states = [("hipknee", {"hip_%s" % sd: {"flex": 90}, "knee_%s" % sd: {"flex": 90}}, 90)]
        if rg.rig.get("q514"):                 # Q514: also knee 45 (see Q514_DENT)
            loc = [(st, {k % sd: v for k, v in pz.items()}, a, upto) for st, pz, a, upto in Q514_DENT
                   if st in getattr(E, "sk", {}) and a in off]   # callers with their own skin set (Q500) keep theirs
    Ms = [(st, rg.M(pz), a) for st, pz, a in states]; Ml = [(st, rg.M(pz), a, upto) for st, pz, a, upto in loc]
    o0 = [E.test(st, rg.posed(sid, M))[0] for st, M, a in Ms]; ol = [E.test(st, rg.posed(sid, M))[0] for st, M, a, u in Ml]
    v = rg.V[sid]; held = np.zeros(len(v), bool); held_l = np.zeros(len(v), bool); upto = min([u for *_, u in loc], default=None)
    for sg in SKIN_SIGMA + (None,):
        bad = np.any([E.test(st, rg.posed(sid, M, off[a]))[0] & ~o for (st, M, a), o in zip(Ms, o0)], 0)
        bad_l = (np.any([E.test(st, rg.posed(sid, M, off[a]))[0] & ~o for (st, M, a, u), o in zip(Ml, ol)], 0) if Ml
                 else np.zeros(len(v), bool))
        if not (bad.any() or bad_l.any()) or sg is None:
            return off, int(bad.sum() + bad_l.sum())
        held |= bad; held_l |= bad_l

        def wt(h):
            if not h.any():
                return np.ones(len(v))
            return 1.0 - np.max(np.exp(-(np.linalg.norm(v[:, None, :] - v[None, h, :], axis=2) / sg) ** 2), axis=1)
        w = wt(held) if bad.any() else np.ones(len(v)); wl = wt(held_l) if bad_l.any() else np.ones(len(v))
        off = {a: o * (w * (wl if upto is not None and a <= upto else 1.0))[:, None] for a, o in off.items()}
    return off, int(bad.sum() + bad_l.sum())


def run(key, page_dir, rig_path, out=None, cache=None, rep=None, late=None):
    """late (Q514 late pass, scripts/anatomy/q514/late_glide_q514.py): dict(rule, tag, mask {sid: per-vertex s}, meta (key, dict), states)
    - solved again on a rig that already carries Q497 (after the Q503 anchors), offsets x (1 - s), no companions"""
    setup()
    segs, G.SEGS = G.SEGS, {"knee": KNEE_SEGS}
    try:
        rg = G.Rig(key, page_dir, rig_path, None if cache is None else str(Path(cache) / "knee"))
    finally:
        G.SEGS = segs
    if rg.rig.get("q497") and late is None:
        raise SystemExit("%s already carries the Q497 correctives" % rig_path)
    dstates = late if late else ({"states": [d[:3] for d in Q514_DENT]} if rg.rig.get("q514") else None)
    E = skin_eval(page_dir, rig_path, None if cache is None else str(Path(cache) / ("skin_%s" % key)), dstates) if cache is not None else None
    rule = late["rule"] if late else q514_rule(rg.rig); tag = late["tag"] if late else "q497"
    pat = rg.V["patella_r"].mean(0); ant0 = np.array([0.0, 0.0, np.sign(pat[2] - rg.J["knee_r"][2])])
    dof0 = {j["id"]: j["dof"][0] for j in rg.rig["joints"]}
    cors, report, gaps = [], {}, {}
    for sd in "lr":
        jid = "knee_%s" % sd
        assert NODES[-1] == round(dof0[jid]["hi"]), (jid, dof0[jid]["hi"])
        tubes = [KTube(rg, t % sd, sd, p, ant0) for t, p in rule.items() if t % sd in rg.by]
        if late:                               # slabs on an anchored footprint stay where Q503 put them
            for t in tubes:
                s_ = late["mask"].get(t.id)
                if s_ is not None:
                    t.free = t.free * (1.0 - np.array([s_[sl].max() for sl in t.sl]))
        if not late:                           # (late: the rule's own order)
            tubes.sort(key=lambda t: ORDER.index(t.id[:-2] + "_%s"))
        pose = {a: rg.M({jid: {"flex": a}}) for a in NODES}
        for n_, t in enumerate(tubes):
            if rg.by[t.id]["sys"] != "muscle":
                t.link([o for o in tubes[:n_]])
            d = np.zeros((t.n, 3))
            for a in NODES:
                d = t.solve(a, d)
        comp = {} if late else G.companions(rg, tubes, "knee", sd)
        ent = {}

        def put(sid, disp, lam=1.0):
            off = {a: np.einsum("nji,nj->ni", rg.turn(sid, pose[a]), lam * disp[a]) for a in NODES}
            return off, {a: G.tube_of(rg, sid, pose[a], off[a]) for a in NODES}

        skin_left = {}

        def note(sid, off, m1, disp, lam):
            ent[sid] = {i + 1: off[a] for i, a in enumerate(NODES)}
            for a in NODES:
                m0 = G.tube_of(rg, sid, pose[a])
                if m0:
                    report.setdefault(sid, {})["%s %d" % (jid, a)] = [[round(m[k], 2) for k in ("bend_add", "xsec", "dlen")] for m in (m0, m1[a])] + [round(float(lam * np.linalg.norm(disp[a], axis=1).max()), 1)]
        for t in tubes:
            disp = {a: t.shift(a) for a in NODES}
            off, m1 = put(t.id, disp)
            if late and t.id in late["mask"]:
                off = {a: o * (1.0 - late["mask"][t.id])[:, None] for a, o in off.items()}
            if late:                           # (Q502 / Q504 wrap dent with the 5-argument form)
                off, skin_left[t.id] = dent(rg, E, t.id, sd, off, [(st, {kk % sd: vv for kk, vv in pz.items()}, a) for st, pz, a in late["states"]])
            else:
                off, skin_left[t.id] = dent(rg, E, t.id, sd, off)
            m1 = {a: G.tube_of(rg, t.id, pose[a], off[a]) for a in NODES}
            for a in NODES:                    # a node whose shift kinks the tube past the limit, and more than skinning alone did: scaled back
                m0 = G.tube_of(rg, t.id, pose[a]); o = off[a]
                for lam in G.LAMBDA[1:]:
                    if not (m0 and m1[a] and m1[a]["bend_add"] > max(t.par.get("bend_lim", G.LIM["bend_add"]), m0["bend_add"] + 1.0)):
                        break
                    off[a] = lam * o; m1[a] = G.tube_of(rg, t.id, pose[a], off[a])
            note(t.id, off, m1, disp, 1.0)
            sides = {}
            for a in NODES:
                c = G.PM._centres(rg.posed(t.id, pose[a], ent[t.id][NODES.index(a) + 1]), t.sl)
                sides[a] = round(t.frame(pose[a])[3](c), 1)
            report.setdefault(t.id, {})["side"] = dict(rest=round(t.s_rest, 1), goal={a: round(t.goal(a), 1) for a in NODES}, got=sides, skin_new_hipknee=skin_left[t.id])
        for sid, L in comp.items():
            disp = {a: sum(w[:, None] * t.shift(a, nn) for t, w, nn in L) for a in NODES}
            m0 = {a: G.tube_of(rg, sid, pose[a]) for a in NODES}
            best = None
            for lam in G.LAMBDA:
                off, m1 = put(sid, disp, lam)
                n = sum(G.worse(m0[a], m1[a]) for a in NODES)
                if E is not None:                  # a companion may not come out of the posed skin (hip + knee 90, knee 120) where it did not
                    for st, pz, a in (("hipknee", {"hip_%s" % sd: {"flex": 90}, "knee_%s" % sd: {"flex": 90}}, 90), ("knee120", {"knee_%s" % sd: {"flex": 120}}, 120)):
                        Mz = rg.M(pz)
                        n += int(E.test(st, rg.posed(sid, Mz, off[a]))[0].sum() > E.test(st, rg.posed(sid, Mz))[0].sum())
                if best is None or (n, -lam) < best[0]:
                    best = ((n, -lam), lam, off, m1)
                if n == 0:
                    break
            _, lam, off, m1 = best
            gaps[sid] = [lam, int(best[0][0])]
            if lam > 0:
                note(sid, off, m1, disp, lam)
        e2 = {}
        for sid, nd in ent.items():
            m = np.max([np.abs(o).max(1) for o in nd.values()], 0) > G.UNIT / 2
            if m.any():
                e2[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nd.items()})
        cors.append(dict(id="%s_%s" % (jid, tag), src=jid, gx=[float(dof0[jid]["q0"])] + [float(a) for a in NODES], gy=[0.0], ent=e2))
        nm = {x["idx"]: x["id"] for x in rg.S}; own = [t.id for t in tubes]
        print("%s %s: tubes %d, companions %d (%s), vertices %d" % (key, jid, len(tubes), len(e2) - len(tubes), ",".join(nm[i] for i in e2 if nm[i] not in own),
                                                                  sum(len(v[0]) for v in e2.values())), flush=True)
    import psd_q403 as P3
    new, blob = P3.pack(cors, unit=G.UNIT)
    src = json.loads(Path(rig_path).read_text(encoding="utf-8"))
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    if late:
        src["rig"][late["meta"][0]] = late["meta"][1]
    else:
        src["rig"]["q497"] = dict(rule="knee glide correctives of the pes anserinus muscles (scripts/anatomy/q497/knee_glide_q497.py)",
                                  note="display rule, not anatomy: smallest shift that puts sartorius and gracilis behind the knee's flexion axis where they pass the knee; the numbers are this project's convention",
                                  structures=list(q514_rule(rg.rig)), nodes=NODES, goal_mm=GOAL, ramp_deg=RAMP, band_mm=BAND)
    if out:
        src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print("wrote %s (+%.0f KB raw)" % (out, len(blob) / 1024), flush=True)
    if rep:
        Path(rep).write_text(json.dumps(dict(tubes=report, companions=gaps), default=float, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig"):
        ap.add_argument(a, required=True)
    ap.add_argument("--out"); ap.add_argument("--cache"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
