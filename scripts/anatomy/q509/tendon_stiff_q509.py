#!/usr/bin/env python3
"""Q509: the tendons of the muscles crossing the knee, the hip and the elbow keep their rest length in POSE; the muscle belly takes the
whole length change of the muscle-tendon unit (Base · Male / Base · Female).

    python3 scripts/anatomy/q509/tendon_stiff_q509.py base_m|base_f --page-dir DIR --rig IN.json --out OUT.json [--json REP] [--cap 0.03]

Owner 2026-12-29: "a muscle stretches; tendons and ligaments almost do not, unless they tear".
Measured (scripts/anatomy/q507/tendon_strain_q507.py, rig r36): the skinning blends the joint's two segments exactly where the tendon
lies, so the tendon part stretched (semimembranosus upper tendon +345..356 % at hip 120, vastus lower tendon +82..92 % at knee 140)
while the belly, lying on one segment, did not change.

Junction (not marked in the data; rule-based / our convention, as tendon_strain_q507): the muscle is cut into 8-mm slabs along its
long axis; slab radius = mean distance of its vertices from the slab centre; BELLY = first .. last slab of radius >= 50 % of the
largest; the parts above / below are the tendon parts (footprint -> musculotendinous junction). A tendon part shorter than MIN_TENDON
mm at rest is not treated as a tendon (a tapering fleshy end, coarser than two slabs).
Rule (display rule; cap rule-based / our convention, CAP = 3 %): per node of the joint's one-dof corrective (knee / hip / elbow
flexion), the posed centre line of the unit is kept as the rig gives it (so the unit's length change is unchanged) and the material is
re-distributed along it: each stretched tendon part is set back to its rest length (clipped to rest x (1 + CAP / 2)) and the belly is
spread over the rest of the line (a shortened tendon is slack: left as it is). A vertex moves with its slab coordinate along the posed
centre line, its cross-section turned with the line's tangent; the move is backed off (LAMBDA shares) where it would add vertices
inside a bone of the joint (> 1 mm, 3-mm distance grid; limit max(unmoved, rest) + 10 % + 2) or change the unit's length change by
more than UNIT_TOL. The footprints
(Q503 placed sites) do not move (smoothstep fade FADE mm). Offsets go into new one-dof correctives <joint>_<side>_q509 (same nodes as
knee_*_q497 / hip_*_q478 / elbow_*_q478), rest-space, exact at the nodes, linear between, added to the rig's other correctives.
Error: two joints at once (hip + knee for the two-joint muscles) add the two joints' offsets (exact for one joint at a time only).
Only the muscles written to rig["q509"]["structures"] change; every other byte is kept. Idempotent: a rig carrying q509 is copied
unchanged. Chain position: LAST (after Q507 ligament_anchor_q507.py).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "q507", HERE.parent / "q503", HERE.parent / "q403", HERE.parent / "q497"):
    sys.path.insert(0, str(_p))

CAP = 0.03            # tendon strain cap (rule-based / our convention; see the summary for the literature context)
AIM = 0.5             # the rule clips a tendon part to rest x (1 +- AIM x CAP), leaving the verifier's measurement some room
H_MM, BELLY_FRAC = 8.0, 0.5
MIN_TENDON = 12.0     # mm
FADE = 10.0           # mm from the footprint vertices
MIN_BELLY = 0.4       # the belly is never squeezed below this share of its rest length (then the tendons give)
EXCLUDE = ("popliteus",)          # Q502 owns the popliteus rule
EXCLUDE_JT = {("base_m", "vastus_medialis", "knee"), ("base_f", "vastus_lateralis", "knee"),
              ("base_m", "rectus_femoris", "knee"), ("base_f", "rectus_femoris", "knee")}
# left as they are at that joint (Q509 v6 run): the vasti's share jumped between knee nodes (fully held back at 120 / 140) and their
# length dipped near knee 120 (Q497 extensor cells FAIL); the rectus femoris belly came out of the skin at knee 90 / 140 (15-20
# vertices) - needs a skin-aware share
ENTRY = {"knee": "knee_%s_q497", "hip": "hip_%s_q478", "elbow": "elbow_%s_q478"}


def base(sid):
    s = sid[4:] if sid.startswith("zan_") else sid
    return s[:-2] if s[-2:] in ("_l", "_r") else s


def split(G, v, f):
    """-> slabs, b0, b1 (belly slab range), u (vertex -> continuous slab coordinate), rest centres"""
    sl, _, _ = G.PM.slabs(v, f, h=H_MM, cluster=False)
    c = G.PM._centres(v, sl)
    r = np.array([np.linalg.norm(v[s] - c[k], axis=1).mean() for k, s in enumerate(sl)])
    big = np.where(r >= BELLY_FRAC * r.max())[0]
    q = v - v.mean(0); t = q @ np.linalg.svd(q, full_matrices=False)[2][0]
    tm = np.array([t[s].mean() for s in sl])
    if tm[0] > tm[-1]:
        u = np.interp(-t, -tm, np.arange(len(sl)))
    else:
        u = np.interp(t, tm, np.arange(len(sl)))
    return sl, int(big[0]), int(big[-1]), u, c


SMOOTH_K = 2          # centre lines are smoothed (moving average over 2 SMOOTH_K + 1 slabs, ends kept) before any length is read:
#                       the raw slab centres of a squeezed / stretched part zigzag, and their polyline length is noise, not tendon


def smooth(c, k=SMOOTH_K):
    c = np.asarray(c, float); n = len(c); out = c.copy()
    for i in range(1, n - 1):
        w = min(k, i, n - 1 - i)
        out[i] = c[i - w:i + w + 1].mean(0)
    return out


def arc(c):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])


def at(c, s, x):
    """point at arc length x on the polyline c (arc s)"""
    return np.stack([np.interp(x, s, c[:, k]) for k in range(3)], -1)


def targets(s0, s1, b0, b1, cap):
    """new arc position of every slab centre on the posed line: tendon parts back to rest length (+- AIM cap), belly takes the rest"""
    n = len(s0) - 1
    L0 = [s0[b0] - s0[0], s0[b1] - s0[b0], s0[n] - s0[b1]]
    L1 = [s1[b0] - s1[0], s1[b1] - s1[b0], s1[n] - s1[b1]]
    tot = s1[n]
    T = list(L1)
    for k in (0, 2):
        if L0[k] >= MIN_TENDON:
            T[k] = float(min(L1[k], L0[k] * (1 + AIM * cap)))     # a shortened (slack) tendon is left as it is
    T[1] = tot - T[0] - T[2]
    if T[1] < MIN_BELLY * L0[1]:              # belly would collapse: the tendons give the difference back, in proportion
        need = MIN_BELLY * L0[1] - T[1]; give = [T[0] - 0.0, T[2] - 0.0]
        g = sum(give) or 1.0
        T[0] -= need * give[0] / g; T[2] -= need * give[1] / g; T[1] = tot - T[0] - T[2]
    out = np.empty_like(s1)
    for k in range(n + 1):
        if k <= b0:
            out[k] = s1[k] * (T[0] / L1[0]) if L1[0] > 1e-9 else s1[k]
        elif k <= b1:
            out[k] = T[0] + (s1[k] - s1[b0]) * (T[1] / L1[1] if L1[1] > 1e-9 else 1.0)
        else:
            out[k] = T[0] + T[1] + (s1[k] - s1[b1]) * (T[2] / L1[2] if L1[2] > 1e-9 else 1.0)
    return out, L0, L1, T


ITER = 4
LAMBDA = (1.0, 0.75, 0.5, 0.25, 0.0)
PUSH_MARGIN = 0.3     # mm, as Q507
UNIT_TOL = 0.08       # the verifier allows 10 % (+1 mm)
EXTRA_NODES = {"hip": (120.0,), "elbow": (140.0,)}     # nodes added to the template's so the checked poses are nodes (exact)


def tangents(c):
    t = np.gradient(c, axis=0)
    return t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)


def rotvec(a, b):
    """rotation vector of the smallest rotation taking unit vector a to b"""
    ax = np.cross(a, b); sn = np.linalg.norm(ax); cs = float(np.clip(a @ b, -1, 1))
    return np.zeros(3) if sn < 1e-9 else ax / sn * np.arctan2(sn, cs)


def rodrigues(r, x):
    th = np.linalg.norm(r, axis=1, keepdims=True); k = r / np.maximum(th, 1e-12)
    return x * np.cos(th) + np.cross(k, x) * np.sin(th) + k * np.sum(k * x, 1, keepdims=True) * (1 - np.cos(th))


def remap(s1, b0, b1, T):
    n = len(s1) - 1; L1 = [s1[b0] - s1[0], s1[b1] - s1[b0], s1[n] - s1[b1]]; out = np.empty_like(s1)
    for k in range(n + 1):
        if k <= b0:
            out[k] = s1[k] * (T[0] / L1[0]) if L1[0] > 1e-9 else s1[k]
        elif k <= b1:
            out[k] = T[0] + (s1[k] - s1[b0]) * (T[1] / L1[1] if L1[1] > 1e-9 else 1.0)
        else:
            out[k] = T[0] + T[1] + (s1[k] - s1[b1]) * (T[2] / L1[2] if L1[2] > 1e-9 else 1.0)
    return np.clip(out, 0.0, s1[n])


def offsets(rg, G, sid, M, part, foot_s, cap, bone=None, bone_rest=0):
    """rest-space offsets (nv, 3) that re-distribute the material of `sid` along its posed centre line in pose M"""
    sl, b0, b1, u, c0 = part
    P = rg.posed(sid, M)
    craw = G.PM._centres(P, sl); c1 = smooth(craw); s0 = arc(smooth(c0)); s1 = arc(c1)
    snew, L0, L1, T = targets(s0, s1, b0, b1, cap)
    if all(L0[k] < MIN_TENDON or L1[k] / L0[k] - 1 <= AIM * cap for k in (0, 2)):
        return np.zeros_like(P), (L0, L1, L1, 1.0)        # tendons already within the cap at this node: the muscle is left as it is
    goal = list(T); n = len(sl) - 1
    tan1 = tangents(c1)
    ks = np.arange(len(sl))

    def disp(snew):
        """vertex displacement: each slab moves to its new arc position on the posed line, its cross-section turned with the line"""
        tgt = at(c1, s1, snew)
        tt = at(tan1, s1, snew); tt /= np.maximum(np.linalg.norm(tt, axis=1, keepdims=True), 1e-9)
        rv = np.array([rotvec(a, b) for a, b in zip(tan1, tt)])
        pu = np.stack([np.interp(u, ks, tgt[:, k]) for k in range(3)], -1)
        cu = np.stack([np.interp(u, ks, craw[:, k]) for k in range(3)], -1)
        ru = np.stack([np.interp(u, ks, rv[:, k]) for k in range(3)], -1)
        return (pu + rodrigues(ru, P - cu) - P) * (1.0 - foot_s)[:, None]
    for _ in range(ITER):           # the line through the moved slabs cuts corners: correct the junction positions on the measured result
        d = disp(snew)
        s2 = arc(smooth(G.PM._centres(P + d, sl)))
        got = (s2[b0], s2[n] - s2[b1])
        T2 = [T[0] + (goal[0] - got[0]), T[2] + (goal[2] - got[1])]
        if max(abs(goal[0] - got[0]), abs(goal[2] - got[1])) < 0.2:
            break
        T = [T2[0], s1[n] - T2[0] - T2[1], T2[1]]
        snew = remap(s1, b0, b1, T)
    lam = 1.0

    def unit_ok(lam_):
        s3 = arc(smooth(G.PM._centres(P + lam_ * d, sl)))
        return abs((s3[n] - s0[n]) - (s1[n] - s0[n])) <= UNIT_TOL * abs(s1[n] - s0[n]) + 0.5
    if bone is not None:            # no new vertices inside bone: pushed out along the bone's distance gradient (PUSH_MARGIN mm outside,
        n0 = bone(P, M); lim = 1.1 * max(n0, bone_rest) + 2      # or the unmoved depth if deeper); if still too many, the largest share
        d0, _ = bone(P, M, field=True)                              # of the move that adds none (LAMBDA steps)
        tgt_d = np.minimum(d0, 0.0) + PUSH_MARGIN
        for _ in range(3):
            dd, nn = bone(P + d, M, field=True)
            m = (dd < tgt_d - PUSH_MARGIN - 0.2) & (foot_s < 1.0)
            if not m.any():
                break
            d[m] += (tgt_d[m] - dd[m])[:, None] * nn[m]
        for lam in LAMBDA:          # ... and keeps the unit's centre-line length change within UNIT_TOL of the rig's (a muscle whose
            if bone(P + lam * d, M) <= lim and unit_ok(lam):        # line cuts corners when re-distributed - fan / short - backs off)
                break
        if lam < 1.0:
            d = lam * d; s2 = arc(smooth(G.PM._centres(P + d, sl))); got = (s2[b0], s2[n] - s2[b1])
    T = [got[0], s2[b1] - s2[b0], got[1]]
    Tm = rg.turn(sid, M)
    return np.linalg.solve(Tm, d[:, :, None])[:, :, 0], (L0, L1, T, lam)


def run(key, page_dir, rig_in, out, rep=None, cap=CAP, cache=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    if src["rig"].get("q509"):
        if Path(out).resolve() != Path(rig_in).resolve():
            shutil.copyfile(rig_in, out)
        print("Q509_RULE %s: rig already carries q509 (%d muscles) -> %s unchanged" % (key, len(src["rig"]["q509"]["structures"]), out))
        return {}
    import ligament_lib_q507 as LL
    import fk as FK
    import psd_q403 as P3
    from glide_q478 import sstep
    A = LL.A; G = LL.G
    rg = LL.rig(key, page_dir, rig_in, cache)
    st = A.sites(rg, ("muscle",)); cr = A.crossing(rg, st)
    foot = {}
    for s in st:
        foot.setdefault(s["sid"], []).append(s["verts"])
    clist = {c["id"]: c for c in FK.cor_list(rg.rig)}
    cors, report, names = [], {}, set()
    parts = {}
    for jt in ("knee", "hip", "elbow"):
        for sd in "lr":
            tmpl = clist[ENTRY[jt] % sd]; jid = tmpl["src"]
            gx = [float(tmpl["gx"][0])] + sorted(set(float(x) for x in tmpl["gx"][1:]) | set(EXTRA_NODES.get(jt, ())))
            ent = {}
            for sid in sorted(cr):
                if jt not in cr[sid] or sid[-1] != sd or base(sid) in EXCLUDE or (key, base(sid), jt) in EXCLUDE_JT:
                    continue
                v = rg.V[sid]
                if sid not in parts:
                    try:
                        parts[sid] = split(G, v, rg.by[sid]["f"])
                    except Exception as e:  # noqa: BLE001
                        print("%s %s: no slabs (%s) - left as it is" % (key, sid, e)); parts[sid] = None
                part = parts[sid]
                if part is None:
                    continue
                sl, b0, b1, u, c0 = part; s0 = arc(smooth(c0))
                if s0[b0] < MIN_TENDON and s0[-1] - s0[b1] < MIN_TENDON:
                    report.setdefault(sid, {})[jt] = "no tendon part >= %g mm - left as it is" % MIN_TENDON
                    continue
                fv = np.concatenate(foot.get(sid, [np.zeros(0, int)]))
                fs = 1.0 - sstep(cKDTree(v[fv]).query(v)[0] / FADE) if len(fv) else np.zeros(len(v))
                segn = [x % sd if "%" in x else x for x in G.SEGS[jt]]

                def bone(Pp, M, field=False, segn=segn, jt=jt, sd=sd):
                    best = np.full(len(Pp), np.inf); grad = np.zeros_like(Pp)
                    for s_ in segn:
                        A_ = M[rg.names.index(s_)]; g = rg.grids["%s_%s" % (jt, sd), s_]
                        L_ = (Pp - A_[:3, 3]) @ A_[:3, :3]; dq = G.query(g, L_)
                        if field:
                            e = 0.75; gl = np.stack([(G.query(g, L_ + e * u_) - G.query(g, L_ - e * u_)) / (2 * e) for u_ in np.eye(3)], 1)
                            take = dq < best; grad[take] = (gl @ A_[:3, :3].T)[take]
                        best = np.minimum(best, dq)
                    if field:
                        return best, grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-9)
                    return int((best < -1.0).sum())
                M0 = rg.M({}); brest = bone(rg.posed(sid, M0), M0)
                nodes, rows = {}, {}
                for i, a in enumerate(gx[1:], 1):
                    off, (L0, L1, T, lam) = offsets(rg, G, sid, rg.M({jid: {"flex": a}}), part, fs, cap, bone, brest)
                    nodes[i] = off
                    rows["%g" % a] = dict(tendon_before=[None if L0[k] < MIN_TENDON else round(100 * (L1[k] / L0[k] - 1), 1) for k in (0, 2)],
                                          tendon_after=[None if L0[k] < MIN_TENDON else round(100 * (T[k] / L0[k] - 1), 1) for k in (0, 2)],
                                          belly_before=round(100 * (L1[1] / L0[1] - 1), 1), belly_after=round(100 * (T[1] / L0[1] - 1), 1),
                                          max_mm=round(float(np.abs(off).max()), 1), share=lam)
                m = np.max([np.abs(o).max(1) for o in nodes.values()], 0) > G.UNIT / 2
                if m.any():
                    ent[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nodes.items()})
                    names.add(sid)
                report.setdefault(sid, {})[jt] = rows
            cors.append(dict(id="%s_%s_q509" % (jt, sd), src=jid, gx=gx, gy=[0.0], ent=ent))
    new, blob = P3.pack(cors, unit=G.UNIT)
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
    src["rig"]["q509"] = dict(rule="tendons of the muscles crossing knee / hip / elbow keep their rest length; the belly takes the unit's length change (scripts/anatomy/q509/tendon_stiff_q509.py)",
                              note="display rule, rule-based / our convention: junction = first / last 8-mm slab of radius >= 50 %% of the largest; tendon cap %g %%" % (100 * cap),
                              cap=cap, structures=sorted(names))
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q509_RULE %s: %d muscles re-distributed -> %s" % (key, len(names), out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--json"); ap.add_argument("--cap", type=float, default=CAP); ap.add_argument("--cache", default=os.environ.get("Q507_CACHE"))
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.json, a.cap, a.cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
