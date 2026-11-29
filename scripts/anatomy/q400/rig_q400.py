#!/usr/bin/env python3
"""Q400: pose-rig weights of the structures that leave the skin only in a pose (Base · Male / Base · Female).

    python3 scripts/anatomy/q400/rig_q400.py --page-dir DIR --census CUR.json --out RIG.json [--rig RIG0.json] [--cache C]
                                             [--mirror a_l=a_r,...] [--min-mm 5] [--json REP]

Two rules, both display rules of the pose rig (no anatomy is measured; the rest pose is untouched):
 1. MIRROR (--mirror dst=src): a structure whose weights differ from its other side's for no anatomical reason takes the mirrored
    weights of that side (each vertex: the weights of the nearest vertex of the mirrored source, left / right segments swapped).
    Measured cause, Base·M: lateral pectoral n. L was bound scapula 0.55 / clavicle 0.41 / humerus 0.04 with NO thoracic weight
    (R: T7-T9 0.70, scapula 0.21, clavicle 0.10; Base·F both sides thoracic ~0.6), so in abduction it swung out with the
    scapula through the chest skin (70.6 mm). The nerve runs on the thoracic wall to the deep surface of pectoralis major
    (Mannan's Regional Dissection and Surface Anatomy, PDF pp. 121-122).
 2. SKIN-FOLLOW (Q398's rule, now for every system but bone / cartilage, guarded): for a structure that is further outside the
    skin in a pose than at rest by >= --min-mm, each vertex takes W = s W_skin + (1 - s) W_old, W_skin = the weights of the closest
    inner-sheet skin triangle (barycentric), s = 1 at depth <= S_NEAR under the skin's inner sheet falling to 0 at S_FAR; variants
    (3, 10), (6, 20), (10, 30) mm. For a muscle s is also 0 at its placed origins / insertions (attach_q384 sites) and rises
    to 1 over PROT_MM (20 mm), so its ends stay on their bones. Kept per structure only when (a) no state of the census is
    worse than now (more than 2 or 5 % more vertices outside, or deeper by > 0.25 mm) and the total falls, (b) for vessels / nerves / muscles the q384 tube measures in the five q384 poses stay
    inside the q384 limits or do not get worse (kink +35 deg, cross-section 0.6, length 12 % -- length not for a muscle), (c) no placed bony end of a muscle
    drifts more than now beyond 5 mm (attach_q384). The structures the browser pose verifier measures (q384 part B list) are
    never re-weighted.
Writes the rig with the changed entries re-encoded (every vertex a control vertex, 3 influences: q392 encode_all); other bytes kept.
"""
from __future__ import annotations

import argparse, base64, json, os, sys, time, zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q399", "q398", "q394", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import eval_q399 as EV  # noqa: E402
import rig_q398 as RQ  # noqa: E402
import rig_weights_q392 as R  # noqa: E402
import pose_metrics_q384 as PM  # noqa: E402

U = EV.U
NO_RIG = ("bone", "cartilage", "skin")
VARIANTS = ((3.0, 10.0), (6.0, 20.0), (10.0, 30.0))
PROT_MM = 20.0
EPS = 0.005
TOL_N, TOL_MM = 2, 0.25      # a state is worse beyond this (fix_q400's tolerance); within it the entry goes to the open list
Q384_POSES = {
    "hipknee_l": {"hip_l": {"flex": 90}, "knee_l": {"flex": 90}},
    "hipknee_r": {"hip_r": {"flex": 90}, "knee_r": {"flex": 90}},
    "elbow_l": {"elbow_l": {"flex": 120}},
    "shoulder_l": {"shoulder_l": {"abd": 120}},
    "arm_r": {"shoulder_r": {"abd": 90, "flex": 30}, "elbow_r": {"flex": 120}},
}
_LEG = ["zan_great_saphenous_vein_%s", "zan_femoral_artery_%s", "zan_femoral_vein_%s", "sciatic_n_%s", "rectus_femoris_%s", "gastrocnemius_%s"]
_ARM = ["zan_cephalic_vein_%s", "zan_basilic_vein_%s", "zan_brachial_artery_%s", "ulnar_n_%s", "biceps_brachii_%s"]
MONITORED = {t % s for t in _LEG + _ARM for s in "lr"}
LIM = dict(bend=35.0, xsec=0.6, dlen=12.0)


def entry_from_dense(W):
    top, qq = R.quant3(W)
    W2 = np.zeros_like(W); np.put_along_axis(W2, top, qq / 255.0, 1)
    return W2, ("skin", top.astype(np.int16), (qq / 255.0).astype(np.float32))


def tube_metrics(E, k, o, Mq):
    pg = E.pg
    v = pg.V[k]; f = pg.F[k]
    try:
        sl, h, L = PM.slabs(v, f, cluster=pg.sys[k] != "muscle")
    except Exception:  # noqa: BLE001
        return None
    out = {}
    for pn, M in Mq.items():
        P = v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3] if o[0] == "rigid" else E.blend(v, o[1], o[2], M)
        try:
            out[pn] = PM.tube(v, P, sl, h, f)
        except Exception:  # noqa: BLE001
            out[pn] = None
    return out


def tube_ok(m0, m1, muscle=False):
    """every pose: inside the q384 limits, or not worse than before. A muscle's length is not held (a muscle that follows the
    skin over a moving joint shortens / lengthens with it -- the deltoid in abduction); its kink and cross-section are."""
    if m0 is None or m1 is None:
        return True, ""
    for pn in m1:
        a, b = m0.get(pn), m1.get(pn)
        if a is None or b is None:
            continue
        if b["bend_add"] > LIM["bend"] and b["bend_add"] > a["bend_add"] + 0.5:
            return False, f"{pn}: kink +{b['bend_add']:.0f} deg (was +{a['bend_add']:.0f})"
        if b["xsec"] < LIM["xsec"] and b["xsec"] < a["xsec"] - 0.01:
            return False, f"{pn}: cross-section {b['xsec']:.2f} (was {a['xsec']:.2f})"
        if not muscle and abs(b["dlen"]) > LIM["dlen"] and abs(b["dlen"]) > abs(a["dlen"]) + 0.2:
            return False, f"{pn}: length {b['dlen']:+.1f} % (was {a['dlen']:+.1f})"
    return True, ""


def score(c, ref, states):
    viol = [s for s in states if c[s][0] > ref[s][0] + max(TOL_N, int(0.05 * ref[s][0])) or c[s][1] > ref[s][1] + TOL_MM]
    return len(viol), round(sum(c[s][1] + 0.02 * c[s][0] for s in states), 4)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--census", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--cache")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mirror", default="")
    ap.add_argument("--min-mm", type=float, default=5.0)
    ap.add_argument("--only")
    ap.add_argument("--json")
    ap.add_argument("--part", help="i/n: only every n-th target from the i-th (parallel workers; with --save)")
    ap.add_argument("--save", help="worker: pickle of the kept weights and the report instead of a rig")
    ap.add_argument("--merge", help="pickles of the workers (comma separated): written as one rig, nothing recomputed")
    a = ap.parse_args(argv)
    import pickle
    t0 = time.time()
    E = EV.Eval(Path(a.page_dir).resolve(), a.rig, cache=a.cache)
    pg = E.pg; states = E.states
    rig, Wd, _ = pg.rig()
    src = json.loads(pg.rig_path.read_text(encoding="utf-8"))
    blob = zlib.decompress(base64.b64decode(src["weights_zlib_b64"]))
    segs = [s[0] for s in rig["segs"]]; nseg = len(segs)
    log = lambda s: print(s, flush=True)  # noqa: E731
    cen = json.loads(Path(a.census).read_text())["states"]
    Mq = {pn: U.fk(rig, {"j": p}) for pn, p in Q384_POSES.items()}
    changed, report = {}, {}

    # ---- 1. mirror
    swap = np.arange(nseg)
    for i, n in enumerate(segs):
        m = n[:-2] + ("_l" if n.endswith("_r") else "_r") if n.endswith(("_l", "_r")) else n
        swap[i] = segs.index(m) if m in segs else i
    for pair in [p for p in a.mirror.split(",") if p and not a.merge]:
        dst, srcid = pair.split("=")
        vd, vs = pg.V[dst], pg.V[srcid]
        Ws = RQ.dense_of(Wd[pg.idx[srcid]], len(vs), nseg)[:, np.argsort(swap)] if False else RQ.dense_of(Wd[pg.idx[srcid]], len(vs), nseg)
        Wm = np.zeros_like(Ws); Wm[:, swap] = Ws
        d, nn = cKDTree(vs * np.array([-1.0, 1, 1])).query(vd)
        W2, o = entry_from_dense(Wm[nn])
        cur = E.struct(dst); new = E.struct(dst, pg.V[dst], o)
        m0 = tube_metrics(E, dst, Wd[pg.idx[dst]], Mq); m1 = tube_metrics(E, dst, o, Mq)
        ok, why = tube_ok(m0, m1)
        sc0, sc1 = score(cur, cur, states), score(new, cur, states)
        keep = ok and sc1[0] == 0 and sc1[1] < sc0[1]
        report[dst] = dict(rule="mirror", source=srcid, mirror_distance_mm=[round(float(np.median(d)), 3), round(float(d.max()), 3)],
                           before={s: list(cur[s][:2]) for s in states}, after={s: list(new[s][:2]) for s in states}, tube=why, kept=bool(keep))
        log(f"  mirror {dst} <- {srcid}: nearest mirrored vertex median {np.median(d):.2f} / max {d.max():.2f} mm; "
            f"total {sc0[1]:.1f} -> {sc1[1]:.1f}, states worse {sc1[0]}, tube {'ok' if ok else why} -> {'KEPT' if keep else 'refused'}")
        if keep:
            changed[pg.idx[dst]] = W2

    # ---- 2. skin-follow
    rest = cen.get("rest", {})
    targets = {}
    for s in states:
        if s == "rest":
            continue
        for k, e in cen.get(s, {}).items():
            ex = e["max_mm"] - rest.get(k, {}).get("max_mm", 0.0)
            if ex >= a.min_mm:
                targets[k] = max(targets.get(k, 0.0), ex)
    if a.only:
        targets = {k: targets.get(k, 0.0) for k in a.only.split(",")}
    skipped = sorted(k for k in targets if pg.sys.get(k) in NO_RIG or k in MONITORED or pg.idx[k] in changed)
    todo = sorted((k for k in targets if k not in skipped), key=lambda k: -targets[k])
    ntodo = len(todo)
    if a.part:
        i_, n_ = (int(x) for x in a.part.split("/"))
        todo = todo[i_::n_]
    if a.merge:
        todo = []
        for f_ in a.merge.split(","):
            c_, r_ = pickle.load(open(f_, "rb"))
            changed.update(c_); report.update(r_)
    log(f"{pg.d.name}: {len(todo)} structures >= {a.min_mm:g} mm further outside in a pose than at rest "
        f"(not re-weighted: {len(skipped)} bone / cartilage / q384-monitored); loaded {time.time() - t0:.0f}s")
    cls = pg.cls()
    sk = E.sk["rest"]
    offs = np.r_[0, np.cumsum([len(pg.V[k]) for k in pg.skin_ids])]
    skinW = {}

    def skin_rows(gidx):
        out = np.zeros((len(gidx), nseg))
        piece = np.searchsorted(offs, gidx, "right") - 1
        for p in np.unique(piece):
            k = pg.skin_ids[p]
            if k not in skinW:
                skinW[k] = RQ.dense_of(Wd[pg.idx[k]], len(pg.V[k]), nseg)
            m = piece == p
            out[m] = skinW[k][gidx[m] - offs[p]]
        return out
    # muscles: placed bony ends
    prot = {}
    try:
        import attach_q384 as AT
        import model as MD
        os.environ["Q241_SRC_" + pg.key] = str(pg.d)
        S = MD.Model(pg.key).S
        for s_ in AT.sites(pg.key, S, rig):
            prot.setdefault(s_["mid"], []).append(np.asarray(s_["verts"]))
        at0 = AT.table(pg.key, S=S, verbose=False, rig_blob=(rig, blob))
    except Exception as ex:  # noqa: BLE001
        log(f"  (attach_q384 unavailable: {ex}; muscles are not re-weighted)")
        AT = None; at0 = None
    for i, k in enumerate(todo):
        n = pg.idx[k]; v = pg.V[k]
        if pg.sys[k] == "muscle" and AT is None:
            continue
        Wold = RQ.dense_of(Wd[n], len(v), nseg)
        si, q, ti, _ = sk.inner.query(v)
        F = sk.inner.F[ti]
        b = RQ.bary(q, sk.inner.V[F[:, 0]], sk.inner.V[F[:, 1]], sk.inner.V[F[:, 2]])
        Ws = sum(b[:, j:j + 1] * skin_rows(F[:, j]) for j in range(3))
        pr = np.ones(len(v))
        if k in prot:
            pv = v[np.unique(np.concatenate(prot[k]))]
            pr = np.clip(cKDTree(pv).query(v)[0] / PROT_MM, 0.0, 1.0)
        cur = E.struct(k)
        m0 = tube_metrics(E, k, Wd[n], Mq) if pg.sys[k] in ("vessel", "nerve", "muscle") else None
        best = None; tried = {}
        for sn, sf in VARIANTS:
            s = np.clip((sf - si) / (sf - sn), 0, 1) * pr
            W2, o = entry_from_dense(s[:, None] * Ws + (1 - s[:, None]) * Wold)
            new = E.struct(k, v, o)
            sc = score(new, cur, states)
            ok, why = tube_ok(m0, tube_metrics(E, k, o, Mq), pg.sys[k] == "muscle") if m0 is not None else (True, "")
            tried[f"{sn:g}-{sf:g}"] = dict(states_worse=sc[0], total=sc[1], tube=why)
            if ok and sc[0] == 0 and (best is None or sc[1] < best[0]):
                best = (sc[1], W2, new, (sn, sf))
        sc0 = score(cur, cur, states)[1]
        keep = best is not None and best[0] < sc0 - 1e-6
        report[k] = dict(rule="skin-follow", sys=pg.sys[k], excess_mm=round(targets[k], 2), before_total=sc0, tried=tried, kept=bool(keep),
                         protected_ends=int(k in prot))
        if keep:
            changed[n] = best[1]
            report[k].update(variant=list(best[3]), after_total=best[0], before={s: list(cur[s][:2]) for s in states},
                             after={s: list(best[2][s][:2]) for s in states})
        log(f"  [{i + 1}/{len(todo)}] {k:55s} {pg.sys[k]:8s} total {sc0:8.1f} -> " + (f"{best[0]:8.1f} ({best[3][0]:g}-{best[3][1]:g}) KEPT" if keep else
            "refused " + "; ".join(f"{a_}: worse {t['states_worse']}, {t['total']:.1f}{' ' + t['tube'] if t['tube'] else ''}" for a_, t in tried.items())[:200]))

    if a.save:
        pickle.dump((changed, report), open(a.save, "wb"))
        log(f"Q400_RIG worker {pg.d.name}: kept {len(changed)} of {len(todo)} -> {a.save}")
        return 0

    # ---- write
    def write(changed):
        chunks, off, new_skin, have = [], 0, [], set()
        for e in rig["skin"]:
            n = e[0]; have.add(n)
            if n in changed:
                pal, K, bts = R.encode_all(changed[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
            else:
                _, _, _, ln = R.parse_skin(e, blob); bts = blob[e[4]:e[4] + ln]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
            chunks.append(bts); off += len(bts)
        rigid = [[g[0], [i for i in g[1] if not (i in changed and i not in have)]] for g in rig["rigid"]]
        rigid = [g for g in rigid if g[1]]
        for n in sorted(changed):
            if n in have:
                continue
            pal, K, bts = R.encode_all(changed[n]); nv = len(pg.V[pg.ids[n]])
            new_skin.append([n, nv, K, pal, off, nv]); chunks.append(bts); off += len(bts)
        rig2 = dict(rig); rig2["skin"] = new_skin; rig2["rigid"] = rigid
        rig2["q400"] = dict(rule="mirrored weights for a structure bound unlike its other side; skin-follow weights (depth blend, placed "
                                 "muscle ends protected) for structures that left the skin only in a pose, each kept only when no "
                                 "state got worse and the q384 tube / attachment measures hold",
                            structures=sorted(pg.ids[n] for n in changed))
        out = dict(src); out["rig"] = rig2
        blob2 = b"".join(chunks)
        out["weights_zlib_b64"] = base64.b64encode(zlib.compress(blob2, 9)).decode("ascii")
        return out, rig2, blob2
    out, rig2, blob2 = write(changed)
    # (c) attachments: muscles whose placed ends are newly lost are taken back
    if AT is not None and changed:
        at1 = AT.table(pg.key, S=S, verbose=False, rig_blob=(rig2, blob2))
        newlost = {x.split("|")[0] for x in at1["lost"] if x not in at0["lost"]}
        back = [n for n in changed if pg.ids[n] in newlost]
        for n in back:
            report[pg.ids[n]].update(kept=False, taken_back="a placed bony end drifted > 5 mm off its bone")
            del changed[n]
        if back:
            out, rig2, blob2 = write(changed)
            at1 = AT.table(pg.key, S=S, verbose=False, rig_blob=(rig2, blob2))
        log(f"  attachments: lost before {len(at0['lost'])}, after {len(at1['lost'])} (worst {at0['worst']:.2f} -> {at1['worst']:.2f} mm); taken back {len(back)}")
        report["__attach__"] = dict(lost_before=sorted(at0["lost"]), lost_after=sorted(at1["lost"]), worst=[at0["worst"], at1["worst"]])
    Path(a.out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    bad = 0
    for e in rig2["skin"]:
        if e[0] in changed:
            ctrl, pi, wq, _ = R.parse_skin(e, blob2)
            Wd2 = R.decode(pg.V[pg.ids[e[0]]], ctrl, R.dense_controls(pi, wq, e[3], nseg))
            bad += int(np.abs(Wd2 - changed[e[0]]).max() > 1.5 / 255)
    kept = sorted(pg.ids[n] for n in changed)
    if a.json:
        Path(a.json).write_text(json.dumps(dict(schema="nmsk.q400.rig.v1", page=pg.d.name, kept=kept, not_reweighted=skipped,
                                                structures=report, roundtrip_mismatch=bad), indent=1, default=float) + "\n")
    log(f"Q400_RIG {'OK' if not bad else 'MISMATCH'} {pg.d.name}: {len(kept)} structures re-weighted of {ntodo} tried -> {a.out}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
