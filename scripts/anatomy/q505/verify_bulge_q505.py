#!/usr/bin/env python3
"""Q505: muscle bellies thicken when the pose shortens them and thin when it lengthens them (POSE, Base pages).

    python3 scripts/anatomy/q505/verify_bulge_q505.py <built page dir> [<another>] [--json OUT] [--sizes 390x844,1400x800] [--no-page | --page-only]

The display rule (viewer/pose/pose.js C.bulgePrep / C.bulge, rule-based / our convention): cross-section scale S about the muscle's own
slab centre line, full in the middle 40 % of the rest axis, half-cosine taper to 1 at both ends; S solved so the tube volume is the rest
volume (= sqrt(L0 / L) for an even stretch without the taper), clamped to [lo, hi]; outward moves at most half the way to the skin less 3 mm. replica() below is the
same maths in numpy (float32 axial positions, as the page keeps them).

Cells, per page (offline replica of the page's own rig, right side):
  girth    biceps brachii + brachialis thicker at elbow 140 with the rule than without (belly girth ratio within 10 % of the rule's S),
           triceps heads thinner; rectus femoris thinner and the hamstrings thicker at knee 120 (same 10 %). Girth vs rest is printed.
  volume   muscle tube volume (sum of slab centre-line length x mean radius^2) within 5 % of rest (the middle 40 % alone is printed).
  skin     no vertex of a ruled muscle outside the posed skin that was not already outside without the rule (q394 test, eval_q399),
           elbow 140, knee 120 and hip + knee 90 -- every muscle the rule changes, both sides.
  bone     named muscles: vertices inside a bone (parity test against the posed nearby bone pieces) no more than without the rule
           + 1 % of the vertices.
Page cells (browser, unless --no-page):
  page     live vertices of the named muscles = replica with the rule (fed the page's own posed skin) within 0.5 mm; with
           __poseApi.bulge(false) = the replica without it.
  off      after reset (POSE at the model pose) every touched structure's live vertices equal its rest vertices exactly.
  timing   median update time (ms) with / without the rule at each --sizes (reported; cell: with <= without + 8 ms).
Prints Q505_BULGE_OK / Q505_BULGE_FAIL n."""
from __future__ import annotations

import base64
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for p in ("q478", "q497", "q399", "q394", "q338", "q384"):
    sys.path.insert(0, str(HERE.parent / p))
import glide_q478 as G  # noqa: E402

BULGE = dict(lo=0.85, hi=1.18, elong=2.0, mid=0.4, eps=0.002, gap=3.0)
BAD: list[str] = []
ARM = ["biceps_brachii_r", "brachialis_r", "zan_long_head_of_triceps_brachii_r", "zan_lateral_head_of_triceps_brachii_r", "zan_medial_head_of_triceps_brachii_r"]
THIGH = ["rectus_femoris_r", "biceps_femoris_r", "semitendinosus_r", "semimembranosus_r"]
SIGN = {"biceps_brachii_r": 1, "brachialis_r": 1, "rectus_femoris_r": -1, "biceps_femoris_r": 1, "semitendinosus_r": 1, "semimembranosus_r": 1}
POSES = {"elbow140": {"elbow_l": {"flex": 140}, "elbow_r": {"flex": 140}}, "knee120": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}},
         "hipknee": {"hip_l": {"flex": 90}, "knee_l": {"flex": 90}, "hip_r": {"flex": 90}, "knee_r": {"flex": 90}}}
NAMED = {"elbow140": ARM, "knee120": THIGH}


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


# ------------------------------------------------------------------ the rule, as the page does it
def prep(rp, skin=None):
    """skin = (cKDTree over every skin vertex at rest, [(structure id, vertex)] per tree point) -> nearest skin vertex within 30 mm"""
    rp = np.asarray(rp, np.float32).astype(float); nv = len(rp)
    c = rp.mean(0); X = rp - c; A = X.T @ X
    e = np.array([1, 0.7, 0.4]); l1 = 0.0
    for _ in range(60):
        f = A @ e; n = np.linalg.norm(f) or 1.0; e = f / n; l1 = n
    B = A - l1 * np.outer(e, e); g = np.array([e[1] - e[2], e[2] - e[0], e[0] - e[1]]); l2 = 0.0
    for _ in range(60):
        f = B @ g; n = np.linalg.norm(f) or 1.0; g = f / n; l2 = n
    if not l1 > 0 or math.sqrt(l1 / max(l2, 1e-9)) < BULGE["elong"]:
        return None
    t = (X @ e).astype(np.float32).astype(float); lo, hi = t.min(), t.max(); L = hi - lo
    if not L > 1:
        return None
    h = min(max(L / 40, 12), 25); nb = max(3, int(math.floor(L / h + 0.5)))
    b = np.minimum(np.floor((t - lo) / L * nb).astype(int), nb - 1); cnt = np.bincount(b, minlength=nb)
    V = [k for k in range(nb) if cnt[k] >= 3]
    if len(V) < 3:
        return None
    slot = -np.ones(nb, int); slot[V] = np.arange(len(V))
    cpos = (np.array(V) + 0.5) / nb; u = (t - lo) / L
    j0 = np.clip(np.searchsorted(cpos, u, side="left") - 1, 0, len(V) - 2)
    fr = np.clip((u - cpos[j0]) / (cpos[j0 + 1] - cpos[j0]), 0, 1)
    ed = (1 - BULGE["mid"]) / 2
    w = np.where(u <= ed, 0.5 - 0.5 * np.cos(np.pi * u / ed), np.where(u >= 1 - ed, 0.5 - 0.5 * np.cos(np.pi * (1 - u) / ed), 1.0))
    sb = slot[b]; m = sb >= 0
    o = dict(sb=sb, j0=j0, fr=fr, w=w, n=len(V), u=u, N=np.bincount(sb[m], minlength=len(V)))
    o["wb"] = np.bincount(sb[m], weights=w[m], minlength=len(V)) / o["N"]
    C, T, o["L0"] = centres(o, rp); o["V0"] = vol(o, rp, C, T)[0]
    if skin is not None:
        d, q = skin[0].query(rp, distance_upper_bound=30.0)
        o["sk"] = [skin[1][k] if np.isfinite(dd) else None for dd, k in zip(d, q)]
    return o


def centres(o, p):
    m = o["sb"] >= 0; C = np.zeros((o["n"], 3)); np.add.at(C, o["sb"][m], p[m]); C /= o["N"][:, None]
    a = np.maximum(np.arange(o["n"]) - 1, 0); b = np.minimum(np.arange(o["n"]) + 1, o["n"] - 1)
    T = C[b] - C[a]; T /= np.where(np.linalg.norm(T, axis=1) > 0, np.linalg.norm(T, axis=1), 1)[:, None]
    return C, T, float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum())


def vol(o, p, C, T):
    """(tube volume / pi, per-node length, per-slab mean radius) - as C.bulgeVol / bulgeSeg"""
    m = o["sb"] >= 0; k = o["sb"][m]; r = p[m] - C[k]; r -= (r * T[k]).sum(1)[:, None] * T[k]
    R = np.bincount(k, weights=np.linalg.norm(r, axis=1), minlength=o["n"]) / o["N"]
    sg = np.linalg.norm(np.diff(C, axis=0), axis=1); seg = np.zeros(o["n"]); seg[1:] += 0.5 * sg; seg[:-1] += 0.5 * sg
    return float((seg * R * R).sum()), seg, R


def replica(o, p, skinP=None):
    """-> (posed with the rule, S). skinP: {structure id: posed skin vertices} for the skin limit"""
    C, T, L = centres(o, p); _, seg, R = vol(o, p, C, T); q = seg * R * R; wb = o["wb"]
    a = float((q * wb * wb).sum()); b = float((2 * q * wb).sum()); c = float(q.sum()) - o["V0"]
    disc = b * b - 4 * a * c
    x = ((-b + math.sqrt(disc)) / (2 * a) if disc >= 0 else -b / (2 * a)) if a > 1e-12 else 0.0
    s = min(max(1 + x, BULGE["lo"]), BULGE["hi"])
    if abs(s - 1) < BULGE["eps"]:
        return p.copy(), s
    f = o["fr"][:, None]; cc = (1 - f) * C[o["j0"]] + f * C[o["j0"] + 1]; t = (1 - f) * T[o["j0"]] + f * T[o["j0"] + 1]
    t /= np.where(np.linalg.norm(t, axis=1) > 0, np.linalg.norm(t, axis=1), 1)[:, None]
    r = p - cc; r -= (r * t).sum(1)[:, None] * t
    kk = (s - 1) * o["w"]
    if skinP is not None and s > 1:
        rl = np.linalg.norm(r, axis=1)
        for i in np.where((kk > 0) & (rl > 1e-9))[0]:
            sk = o["sk"][i]
            if sk is None:
                continue
            Q = skinP[sk[0]][sk[1]]; hgt = float((Q - p[i]) @ r[i]) / rl[i]; dmax = max(0.0, 0.5 * hgt - BULGE["gap"])
            if kk[i] * rl[i] > dmax:
                kk[i] = dmax / rl[i]
    return p + kk[:, None] * r, s


def belly(o, p):
    """(belly centre-line length, mean belly radius): the slabs whose centre lies in the middle 40 % of the rest axis"""
    C, T, _ = centres(o, p); n = o["n"]; ed = (1 - BULGE["mid"]) / 2
    mid = np.array([np.median(o["u"][o["sb"] == k]) for k in range(n)]); B = np.where((mid >= ed) & (mid <= 1 - ed))[0]
    rr = []
    for k in B:
        m = o["sb"] == k; r = p[m] - C[k]; r -= (r @ T[k])[:, None] * T[k]; rr.append(np.linalg.norm(r, axis=1).mean())
    Lb = float(np.linalg.norm(np.diff(C[B], axis=0), axis=1).sum()) if len(B) > 1 else 0.0
    return Lb, float(np.mean(rr))


# ------------------------------------------------------------------ cells
def offline(key, d, rig, res, tag, cells=True):
    import eval_q399 as EV
    import under_skin_q394 as U
    G.SEGS = {}
    rg = G.Rig(key, str(d), str(rig), None)
    for s, j in POSES.items():
        EV.U.STATES[s] = {"j": j}
    from scipy.spatial import cKDTree
    skins = [x["id"] for x in rg.S if x["sys"] == "skin"]
    pts = np.vstack([np.asarray(rg.V[i], np.float32).astype(float) for i in skins])
    lab = [(i, v) for i in skins for v in range(len(rg.V[i]))]
    skin = (cKDTree(pts), lab)
    skinned = {x["id"] for x in rg.S if x["sys"] == "muscle" and rg.W[x["idx"]][0] != "rigid"}
    P = {sid: prep(rg.V[sid], skin) for sid in sorted(skinned)}
    P = {k: v for k, v in P.items() if v is not None}
    res["ruled"] = len(P); res["skinned_muscles"] = len(skinned)
    if not cells:
        return rg, P
    E = EV.Eval(Path(d).resolve(), str(rig), states=list(POSES))
    bones = [x for x in rg.S if x["sys"] == "bone"]
    for st, pose in POSES.items():
        M = rg.M(pose); ns = 0; added = 0; worst = []
        SK = {i: rg.posed(i, M) for i in skins}; rg._sk = SK
        for sid, o in P.items():
            p0 = rg.posed(sid, M); p1, s = replica(o, p0, SK)
            if abs(s - 1) < BULGE["eps"]:
                continue
            ns += 1
            n0 = int(E.test(st, p0)[0].sum()); n1 = int(E.test(st, p1)[0].sum())
            if n1 > n0:
                added += n1 - n0; worst.append((n1 - n0, sid, round(s, 3)))
        worst.sort(reverse=True)
        res.setdefault(st, {})["skin"] = dict(changed=ns, added=added, worst=worst[:8])
        say(added == 0, "[%s] %s: %d ruled muscles changed; vertices pushed outside the skin by the rule: %d %s" % (tag, st, ns, added, worst[:4]))
        for sid in NAMED.get(st, []):
            o = P.get(sid)
            if o is None:
                say(False, "[%s] %s: not ruled (not elongated or rigid)" % (tag, sid)); continue
            r0 = np.asarray(rg.V[sid], np.float32).astype(float); p0 = rg.posed(sid, M); p1, s = replica(o, p0, SK)
            Lb0, R0 = belly(o, r0); Lb, Rn = belly(o, p0); Lb1, R1 = belly(o, p1)
            g = R1 / R0; vb = (Lb1 * R1 ** 2) / (Lb0 * R0 ** 2)
            v = vol(o, p1, *centres(o, p1)[:2])[0] / o["V0"]; vn = vol(o, p0, *centres(o, p0)[:2])[0] / o["V0"]
            sq = math.sqrt(o["L0"] / centres(o, p0)[2])
            exp_dir = SIGN.get(sid, -1)     # triceps heads: extensors, lengthen in elbow flexion
            ok_dir = (g - Rn / R0) * exp_dir > 0; eff = g / (Rn / R0)
            # Q505 bone cell: nearby posed bones, parity test
            lo_, hi_ = r0.min(0) - 40, r0.max(0) + 40
            near = [x for x in bones if (np.asarray(x["v"]) > lo_).all(1).any() and ((np.asarray(x["v"]) > lo_) & (np.asarray(x["v"]) < hi_)).all(1).any()]
            ib0 = np.zeros(len(p0), bool); ib1 = np.zeros(len(p0), bool)
            for x in near:
                bv = rg.posed(x["id"], M); bf = np.asarray(x["f"], int)
                ib0 |= ~U.parity_outside(bv, bf, p0); ib1 |= ~U.parity_outside(bv, bf, p1)
            row = dict(s=round(s, 4), L0=round(o["L0"], 1), L=round(centres(o, p0)[2], 1), girth=round(g, 4), girth_norule=round(Rn / R0, 4),
                       vol=round(v, 4), vol_norule=round(vn, 4), belly_vol=round(vb, 4), sqrt_rule=round(sq, 4), bone=int(ib1.sum()), bone_norule=int(ib0.sum()), nv=len(p0))
            res[st][sid] = row
            say(ok_dir, "[%s] %s %s: belly %s with the rule than without (x%.3f; vs rest x%.3f, skinning alone x%.3f; length %+.1f %%)" % (tag, sid, st, "thicker" if eff > 1 else "thinner", eff, g, Rn / R0, 100 * (row["L"] / row["L0"] - 1)))
            say(abs(eff / s - 1) <= 0.10, "[%s] %s %s: belly girth ratio within 10 %% of the rule's S (%.3f vs S %.3f; sqrt(L0/L) %.3f)" % (tag, sid, st, eff, s, sq))
            say(abs(v - 1) <= 0.05, "[%s] %s %s: muscle volume within 5 %% of rest (%.3f; without the rule %.3f; middle 40 %% alone %.3f)" % (tag, sid, st, v, vn, vb))
            say(ib1.sum() <= ib0.sum() + max(2, 0.01 * len(p0)), "[%s] %s %s: vertices inside bone %d (without the rule %d)" % (tag, sid, st, ib1.sum(), ib0.sum()))
    return rg, P


def page(d, rg, P, res, tag, sizes):
    import pagehook_q338 as PH
    import verify_pose_q384 as VP
    from playwright.sync_api import sync_playwright
    tmp = Path(tempfile.mkdtemp(prefix="q505p_")); copy = PH.test_copy(d, tmp / d.name)
    with sync_playwright() as pl:
        for sz in sizes:
            w, h = (int(v) for v in sz.split("x"))
            srv, b, pg = PH.open_page(pl, copy, w=w, h=h, errs=[])
            try:
                pg.wait_for_function("window.__poseApi && __poseApi.ready()", timeout=240000)
                pg.evaluate(VP.JS_LIB)
                idx = pg.evaluate("() => { const o = window.__poseIndex(), r = {}; for (const k in o) r[k] = o[k].index; return r; }")
                pg.evaluate("() => { const P = window.__poseApi; P.open(false); P.rings(false); P.reset(); }")
                live = lambda sid: (lambda s: None if s is None else np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(float))(pg.evaluate("(i) => window.__q384.b64(i)", idx[sid]))  # noqa: E731
                if sz == sizes[0]:
                    for st, pose in (("elbow140", {"elbow_r": {"flex": 140}}), ("knee120", {"knee_r": {"flex": 120}})):
                        M = rg.M(pose); jid, ang = next(iter(pose.items()))
                        for on in (True, False):
                            pg.evaluate("(v) => window.__poseApi.bulge(v)", on)
                            pg.evaluate("([j, v]) => { window.__poseApi.reset(); window.__poseApi.set(j, 'flex', v); }", [jid, ang["flex"]])
                            for sid in NAMED[st]:
                                nr = pg.evaluate("(i) => window.__poseApi.bulgeNear(i)", idx[sid]); o = dict(P[sid])
                                if on and nr:      # the page's nearest skin vertices against the replica's (scipy), then the page's own used
                                    inv = {v: k for k, v in idx.items()}
                                    pk = [(inv[nr["sl"][a_]], v_) if a_ >= 0 else None for a_, v_ in zip(nr["ss"], nr["sv"])]
                                    r0 = np.asarray(rg.V[sid], np.float32).astype(float)
                                    dist = lambda k, i_: np.inf if k is None else float(np.linalg.norm(np.asarray(rg.V[k[0]][k[1]], np.float32).astype(float) - r0[i_]))  # noqa: E731
                                    agree = float(np.mean([abs(dist(x, i_) - dist(y, i_)) <= 0.01 or (x is None and y is None) for i_, (x, y) in enumerate(zip(pk, P[sid]["sk"]))]))
                                    same = float(np.mean([x == y for x, y in zip(pk, P[sid]["sk"])]))
                                    say(agree >= 0.999, "[%s] page %s: nearest skin vertex at the same rest distance as scipy's (0.01 mm) for %.2f %% of vertices (the same vertex for %.1f %%: the rest are coincident border vertices of two skin pieces)" % (tag, sid, 100 * agree, 100 * same))
                                    o["sk"] = pk
                                SK = {i: live(i) for i in {k[0] for k in o["sk"] if k}}      # the page's own posed skin (the offline skin replica is ~1 mm off)
                                SK = {i: (v if v is not None else np.asarray(rg.V[i], np.float32).astype(float)) for i, v in SK.items()}
                                p0 = rg.posed(sid, M); exp = replica(o, p0, SK)[0] if on else p0
                                a = live(sid); dd = np.linalg.norm(a - exp, axis=1) if a is not None else np.array([1e9])
                                say(dd.max() <= 0.5, "[%s] page %s %s rule %s = replica within 0.5 mm (max %.3f, %d vertices > 0.1 mm)" % (tag, sid, st, "on" if on else "off", dd.max(), int((dd > 0.1).sum())))
                        pg.evaluate("() => window.__poseApi.bulge(true)")
                    pg.evaluate("() => { window.__poseApi.set('elbow_r', 'flex', 140); window.__poseApi.set('knee_r', 'flex', 120); window.__poseApi.reset(); }")
                    off = pg.evaluate("""() => { let n = 0, bad = 0, mx = 0; const P = window.__poseApi; if (!P.isRest()) return {rest:false};
                        for (let i = 0; i < 100000; i++){ let L; try { L = window.__poseLive(i); } catch (e){ break; } if (L === undefined) break; if (!L) continue;
                          const R = window.__poseRestPos(i); n++; for (let k = 0; k < L.length; k++){ const e = Math.abs(L[k] - R[k]); if (e > mx) mx = e; if (e) bad++; } }
                        return {rest:true, n:n, bad:bad, max:mx}; }""")
                    res["off"] = off
                    say(off.get("rest") and off["bad"] == 0, "[%s] POSE back at the model pose: %s touched structures, %s values differ from rest (max %s)" % (tag, off.get("n"), off.get("bad"), off.get("max")))
                tm = pg.evaluate("""() => { const P = window.__poseApi, out = {};
                    for (const on of [true, false, true, false]){ P.bulge(on); const ms = [];
                      for (let k = 0; k < 16; k++){ P.set('elbow_r', 'flex', 100 + 3 * (k % 8)); P.set('knee_r', 'flex', 80 + 4 * (k % 8)); ms.push(P.stats().ms); }
                      ms.sort((a, b) => a - b); (out[on ? 'on' : 'off'] = out[on ? 'on' : 'off'] || []).push(ms[ms.length >> 1]); }
                    P.bulge(true); P.reset(); return out; }""")
                on_, off_ = min(tm["on"]), min(tm["off"])
                res.setdefault("timing", {})[sz] = dict(on=round(on_, 2), off=round(off_, 2))
                say(on_ <= off_ + 8, "[%s] %s: update time with the rule %.1f ms, without %.1f ms (median of 16, best of 2)" % (tag, sz, on_, off_))
            finally:
                b.close(); srv.terminate()


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    jf = None; sizes = ["390x844", "1400x800"]; do_page = "--no-page" not in args; cells = "--page-only" not in args
    args = [a for a in args if a not in ("--no-page", "--page-only")]
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    if "--sizes" in args:
        k = args.index("--sizes"); sizes = args[k + 1].split(","); del args[k:k + 2]
    import verify_knee_glide_q497 as VK
    out = {}
    for a in args:
        d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
        tmp = Path(tempfile.mkdtemp(prefix="q505_")); rig = VK.rig_of(d, tmp)
        res = out.setdefault(tag, {})
        rg, P = offline(key, d, rig, res, tag, cells)
        if do_page:
            page(d, rg, P, res, tag, sizes)
    if jf:
        Path(jf).write_text(json.dumps(out, indent=1, default=float))
    print("Q505_BULGE_OK" if not BAD else "Q505_BULGE_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
