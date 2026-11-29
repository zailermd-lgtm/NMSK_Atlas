#!/usr/bin/env python3
"""Q402: axillary HELPER segments for the pose rig (Base · Male / Base · Female), and the weights that use them.

    python3 scripts/anatomy/q402/helper_rig_q402.py --page-dir DIR --rig RIG_IN.json --abd ABD.pkl [--flex FLEX.pkl]
                                                    --out RIG_OUT.json [--json REPORT.json]

Measured first (Q401, docs/Q401_skin_shoulder.md): with ONE weight set per vertex the axilla cannot be right in both abduction
and flexion -- the skin-follows-tissue weights clear abduction and make flexion 120 deg worse. In a dual-quaternion blend a
plain half-rotation helper (a segment turning by half the humerus' rotation) is the same motion as a 50/50 blend of trunk and
humerus, so it adds nothing a weight cannot do (checked). What a weight cannot do is behave differently in different planes.

HELPER (rig key "helpers"; viewer/pose/pose.js fk / planeShare / dqMix; scripts/anatomy/q241/fk.py helper_M / plane_share): a
segment appended after every existing one (no index moves) whose motion is the dual-quaternion blend dqMix(base, humerus, fs):
  base = dqMix(trunk vertebra `tref` (default the shoulder's ref), scapula, rho);
  fs   = f_flex cos^2 + f_abd sin^2 of the direction of the humerus' swing relative to the trunk (swing / twist about the arm's
         rest axis) between the flexion and the abduction axis, rising from f_flex over the first 20 deg of swing (continuous
         through the rest pose; with the arm at rest the helper is the stored binding). Rest pose: identity.
Each helper follows the humerus fully in one plane and by a share r (LEVELS) in the other.

WEIGHTS: two fields per vertex, each a plain binding right in ONE plane -- ABD (the Q401 rule: skin follows the tissue under it,
which cleared abduction) and FLEX (default the stored, Q400 weights) -- are composed (compose()) so that in flexion the vertex
moves as FLEX says (its arm share exact) and in abduction as ABD's arm share says, with 3 influences as before: one helper, the
rest on the vertex's own non-humeral segments (helper base chosen so the least weight is misplaced or dropped; where a helper
would misplace more than half what it corrects the vertex keeps FLEX). Only vertices whose fields differ change; every other
entry keeps its bytes. Re-encoded entries: every vertex a control vertex (q392 encode_all); round trip checked. Display rule of
the pose preview (fractions fitted to the under-skin census), not measured anatomy; that the shoulder complex moves differently
in flexion and abduction: Ludewig 2009 (PMID 19181982), McClure 2001 (PMID 11408911).
"""
from __future__ import annotations

import argparse, base64, json, pickle, sys, zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("q399", "q398", "q394", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import under_skin_q394 as U  # noqa: E402
import rig_q398 as RQ  # noqa: E402
import rig_weights_q392 as R  # noqa: E402

LEVELS = (0.0, 0.03, 0.06, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)   # the less-followed plane's share r (fine near 0)
R_HUM = 0.95        # r above this: the humerus itself
RHOS = tuple(i / 8 for i in range(9))   # the helper's base: 0 = on the trunk, 1 = on the scapula, between = part of the way
TREFS = ("vT4", "vT6", "vT8", "vT10")   # vertebrae a helper's trunk end may sit on (trunk poses: the vertebrae move apart)
FADE = True        # E_MIN as a fade (True) or a hard cut
BODY_MIN = 0.9     # helpers only where the non-humeral weight sits on the trunk / shoulder girdle (not the forearm)
FLEX_EXACT = False  # True: w = h_flex / level (flexion share exact, w jumps where the level does); False: w = max (continuous)
EAT = "prop"       # "prop": the base part from every non-humeral entry in proportion (continuous); "greedy": fewest influences
LOST_K = 2.0       # a helper is used only where it corrects (abduction) more than LOST_K x what it misplaces (flexion)
TOL = 0.5 / 255
E_MIN = 0.04      # smallest arm-share difference worth a helper (below it the vertex keeps the flexion field)


class Helpers:
    """the helper segments of a rig, made on demand: kind = (dominant plane, level index k, rho, tref, side). Segment index =
    n_seg of the rig without helpers + order of first use."""
    def __init__(self, rig):
        assert not rig.get("helpers"), "rig already has helpers"
        self.rig = rig
        self.n0 = len(rig["segs"])
        self.J = {j["id"]: j for j in rig["joints"]}
        self.kinds = []
        self.col = {}

    def tsnap(self, c):
        """the trunk vertebra a helper may sit on: the nearest of TREFS (T4, T6, T8, T10) to vertebra c"""
        names = [x[0] for x in self.rig["segs"]]
        T = [names.index(t) for t in TREFS]
        return min(T, key=lambda t: abs(t - c))

    def get(self, kind):
        if kind not in self.col:
            self.col[kind] = self.n0 + len(self.kinds); self.kinds.append(kind)
        return self.col[kind]

    def spec(self, kind, seg):
        dom, k, rho, tref, s = kind
        src = self.J["shoulder_" + s]
        r = LEVELS[k]
        sid = f"{'axh' if dom == 'abd' else 'fxh'}{k}b{int(round(rho * 8))}t{tref}_{s}"
        seg_row = [sid, src["par"], s, f"Axillary helper {s.upper()} (full in {dom}, {r:g} in the other plane; base: "
                                       f"{self.rig['segs'][tref][0]} .. scapula {rho:g}; display)"]
        h = {"id": sid, "seg": seg, "src": src["id"], "f": [r, 1.0] if dom == "abd" else [1.0, r], "rho": rho}
        if tref != src["ref"]:
            h["tref"] = tref
        return seg_row, h

    def rig_with(self, kinds=None):
        """-> (rig copy with the helpers of `kinds` (default all made) appended, {kind: seg})"""
        rig = json.loads(json.dumps(self.rig))
        rig["helpers"] = []
        idx = {}
        for kind in (self.kinds if kinds is None else [k for k in self.kinds if k in kinds]):
            n = len(rig["segs"]); row, h = self.spec(kind, n)
            rig["segs"].append(row); rig["helpers"].append(h); idx[kind] = n
        return rig, idx


def pad(W, nseg):
    return W if W.shape[1] == nseg else np.hstack([W, np.zeros((len(W), nseg - W.shape[1]))])


def eat(n_, cols, e, first=None):
    """take e out of n_[cols] (entry `first` first, then the smallest entries, so whole influences go); -> what could not be taken"""
    order = sorted(np.where(cols & (n_ > 1e-12))[0], key=lambda c: (c != first, n_[c]))
    for c in order:
        t = min(e, n_[c]); n_[c] -= t; e -= t
        if e <= 1e-12:
            return 0.0
    return e


def compose(Wa, Wf, hum, gird, reg, nmix="flex"):
    """Wa, Wf: (nv, n0) dense (no helper columns); hum {side: humerus seg}; gird {side: [scapula, clavicle]}; reg: Helpers
    -> (W (nv, n0) non-helper part, helper entries [(vertex, helper seg, weight)]).

    Per side: w = max(h_abd, h_flex), r = min / max. Within E_MIN (or r > R_HUM) the humerus keeps the flexion field's share;
    else ONE helper takes the vertex's arm share: it follows the humerus fully in the dominant plane and by the nearest LEVELS
    value in the other. The FLEXION share is exact (w = h_flex / level for an abduction-dominant helper). Its base -- what it is
    in the less-followed plane -- is a blend rho of a trunk vertebra (tref) and the scapula; the base part w (1 - level) is taken
    out of the vertex's own non-humeral weights (scapula / clavicle part rho, the vertebra part 1 - rho, tref first, then the
    smallest entries), choosing rho and tref with the least weight misplaced (taken from the wrong part) or dropped by the
    3-influence limit; if that is more than the helper corrects, the vertex keeps the flexion field. A flexion-dominant helper keeps
    the flexion field's non-humeral proportions exactly. Non-humeral proportions from the flexion field (nmix "flex")."""
    rest_a, rest_f = Wa.copy(), Wf.copy()
    for hs in hum.values():
        rest_a[:, hs] = 0; rest_f[:, hs] = 0
    na = rest_a / np.maximum(rest_a.sum(1, keepdims=True), 1e-12)
    nf = rest_f / np.maximum(rest_f.sum(1, keepdims=True), 1e-12)
    nm = nf if nmix == "flex" else na if nmix == "abd" else 0.5 * (na + nf)
    out = np.zeros_like(Wf)
    ent = []
    L = np.asarray(LEVELS)
    plan = {}
    for s, hs in hum.items():
        ha, hf = Wa[:, hs], Wf[:, hs]
        d = ha - hf
        if FADE:
            ha = hf + d * np.clip((np.abs(d) - E_MIN) / E_MIN, 0, 1)    # differences below E_MIN fade out (continuous)
        else:
            ha = np.where(np.abs(d) < E_MIN, hf, ha)                    # ... or are dropped
        w = np.maximum(ha, hf); lo = np.minimum(ha, hf)
        r = lo / np.maximum(w, 1e-12)
        k = np.abs(r[:, None] - L[None, :]).argmin(1)
        G_ = np.zeros(Wf.shape[1], bool); G_[gird[s]] = True
        isv = np.array([x[0][0] == "v" for x in reg.rig["segs"]])
        body = (nm[:, G_].sum(1) + nm[:, isv].sum(1))                     # trunk + girdle share of the non-humeral weight
        plain = (np.abs(ha - hf) < 1e-6) | (r > R_HUM) | (w <= 0) | (body < BODY_MIN)
        adom = ha > hf
        if FLEX_EXACT:
            w = np.where(adom & (L[k] > 0), np.minimum(1.0, hf / np.maximum(L[k], 1e-12)), w)
        plan[s] = (ha, hf, w, k, plain, adom)
    arm = sum(np.where(p[4], p[1], p[2] * L[p[3]]) for p in plan.values())      # follows the arm in the less-followed plane
    N = np.clip(1 - arm, 0, 1)[:, None] * nm
    ref = reg.J["shoulder_r"]["ref"]
    for s, hs in hum.items():
        ha, hf, w, k, plain, adom = plan[s]
        out[plain, hs] = hf[plain]
        G = np.zeros(Wf.shape[1], bool); G[gird[s]] = True
        for i in np.where(~plain)[0]:
            e = w[i] * (1 - L[k[i]])
            trunk = sorted({reg.tsnap(c) for c in np.where(~G & (nm[i] > 1e-9))[0] if reg.rig["segs"][c][0][0] == "v"}) or [ref]
            if not adom[i]:
                g, t = nm[i, G].sum(), nm[i, ~G].sum()
                rho = min(RHOS, key=lambda x: abs(x - g / max(g + t, 1e-12)))
                tref = reg.tsnap(max([c for c in np.where(~G & (nm[i] > 1e-9))[0] if reg.rig["segs"][c][0][0] == "v"] or [ref], key=lambda c: nm[i, c]))
                ent.append((i, reg.get(("flex", int(k[i]), rho, int(tref), s)), w[i]))
                N[i] = nm[i] * max(0.0, 1 - w[i] - (arm[i] - w[i] * L[k[i]]))
                continue
            if EAT == "prop":
                # continuous: the base part comes out of every non-humeral entry in proportion (neighbouring vertices stay
                # alike in abduction); the helper's base is the nearest RHOS blend to the vertex's own scapula share
                g, t = N[i, G].sum(), N[i, ~G].sum()
                if g + t <= e + 1e-9:
                    out[i, hs] = hf[i]; continue
                nzv = np.sort(N[i][N[i] > 1e-9])
                if len(nzv) > 2 and nzv[0] * (1 - e / (g + t)) > e:
                    # a 4th influence: the smallest one would be dropped and it weighs more than the helper corrects
                    a_ = w[i] * L[k[i]]
                    out[i, hs] = hf[i]; N[i] *= max(0.0, 1 - hf[i]) / max(1e-12, 1 - a_) if a_ < 1 else 0.0
                    continue
                rho = min(RHOS, key=lambda x: abs(x - g / max(g + t, 1e-12)))
                tref = reg.tsnap(max([c for c in np.where(~G & (nm[i] > 1e-9))[0] if reg.rig["segs"][c][0][0] == "v"] or [ref], key=lambda c: nm[i, c]))
                ent.append((i, reg.get(("abd", int(k[i]), rho, int(tref), s)), w[i]))
                N[i] *= 1 - e / (g + t)
                continue
            best = None
            for rho in RHOS:
                for tref in trunk:
                    n_ = N[i].copy()
                    o1 = eat(n_, G, e * rho)
                    tr0 = n_[tref]
                    o2 = eat(n_, ~G, e * (1 - rho), first=tref)
                    other_t = max(0.0, e * (1 - rho) - o2 - tr0)          # vertebra share taken from another vertebra
                    eat(n_, ~G, o1); eat(n_, G, o2)
                    nz = np.sort(n_[n_ > 1e-9])[::-1]
                    lost = o1 + o2 + 0.25 * other_t + nz[2:].sum()
                    if best is None or lost < best[0] - 1e-12:
                        best = (lost, rho, int(tref), n_)
            if LOST_K * best[0] > abs(ha[i] - hf[i]):        # misplacing weight costs the plane that was right (flexion)
                a_ = w[i] * L[k[i]]
                out[i, hs] = hf[i]; N[i] *= max(0.0, 1 - hf[i]) / max(1e-12, 1 - a_) if a_ < 1 else 0.0
                continue
            ent.append((i, reg.get(("abd", int(k[i]), best[1], best[2], s)), w[i]))
            N[i] = best[3]
    out += N
    return out, ent


def assemble(Wn, ent, ncol):
    W = pad(Wn, ncol)
    for i, c, w in ent:
        W[i, c] += w
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def keep_humeral(W, hcols):
    """the viewer keeps 3 influences: keep every humerus / helper influence and give the non-humeral rest to the largest
    remaining ones in proportion (so the share that follows the arm in each plane survives the quantisation)"""
    W = W.copy()
    H = np.zeros(W.shape[1], bool); H[list(hcols)] = True
    for i in np.where((W > 1e-9).sum(1) > 3)[0]:
        hs = np.where(H & (W[i] > 1e-9))[0]
        rest = np.where(~H & (W[i] > 1e-9))[0]
        free = 3 - len(hs)
        if free <= 0:
            continue
        keep = rest[np.argsort(-W[i, rest], kind="stable")[:free]]
        m, kv = W[i, rest].sum(), W[i, keep].copy()
        W[i, rest] = 0
        W[i, keep] = m * kv / kv.sum()
    return W


def quantised(W):
    top, qq = R.quant3(W)
    W2 = np.zeros_like(W); np.put_along_axis(W2, top, qq / 255.0, 1)
    return W2


def write_rig(src, rig2, pg, Wd_old, changed, rig_out, info):
    """changed {structure index: dense (nv, nseg)} -> rig_out (other entries byte for byte)"""
    blob = zlib.decompress(base64.b64decode(src["weights_zlib_b64"]))
    nseg = len(rig2["segs"])
    chunks, off, new_skin, have = [], 0, [], set()
    for e in rig2["skin"]:
        n = e[0]; have.add(n)
        if n in changed:
            pal, K, bts = R.encode_all(changed[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
        else:
            _, _, _, ln = R.parse_skin(e, blob); bts = blob[e[4]:e[4] + ln]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(bts); off += len(bts)
    rigid = [[g[0], [i for i in g[1] if i not in changed]] for g in rig2["rigid"]]
    rigid = [g for g in rigid if g[1]]
    for n in sorted(changed):
        if n in have:
            continue
        pal, K, bts = R.encode_all(changed[n]); nv = len(pg.V[pg.ids[n]])
        new_skin.append([n, nv, K, pal, off, nv]); chunks.append(bts); off += len(bts)
    new_skin.sort(key=lambda e: e[4])
    rig2 = dict(rig2); rig2["skin"] = new_skin; rig2["rigid"] = rigid; rig2["q402"] = info
    out = dict(src); out["rig"] = rig2
    blob2 = b"".join(chunks)
    out["weights_zlib_b64"] = base64.b64encode(zlib.compress(blob2, 9)).decode("ascii")
    Path(rig_out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    bad = 0
    for e in new_skin:
        if e[0] in changed:
            ctrl, pi, wq, _ = R.parse_skin(e, blob2)
            W3 = R.decode(pg.V[pg.ids[e[0]]], ctrl, R.dense_controls(pi, wq, e[3], nseg))
            bad += int(np.abs(W3 - quantised(changed[e[0]])).max() > 1.5 / 255)
    return bad


# per page (measured, docs/Q402_axillary_helper.md): Base·M keeps the flexion share exact (its skin passes the tear / fold guard
# that way); the defaults above are the continuous variant
PAGE_PARAMS = {"base_m": dict(FLEX_EXACT=True, EAT="greedy", FADE=False, BODY_MIN=0.0, RHOS=(0.0, 0.25, 0.5, 0.75, 1.0)), "base_f": dict(FLEX_EXACT=False, EAT="prop")}
_DEFAULTS = {}


def set_params(key):
    g = globals()
    for k, v in PAGE_PARAMS.get(key, {}).items():
        _DEFAULTS.setdefault(k, g[k]); g[k] = v
    for k, v in _DEFAULTS.items():
        if k not in PAGE_PARAMS.get(key, {}):
            g[k] = v


def composite(Wa, Wf, hum, gird, reg, nmix="flex"):
    """-> (dense (nv, n0 + len(reg.kinds)) quantised the viewer's way, helper columns used)"""
    set_params(reg.rig.get("key"))
    Wn, ent = compose(Wa, Wf, hum, gird, reg, nmix)
    ncol = reg.n0 + len(reg.kinds)
    W = assemble(Wn, ent, ncol)
    return quantised(keep_humeral(W, list(hum.values()) + list(range(reg.n0, ncol)))), {c for _, c, _ in ent}


def build(pg, rig, Wd, abd, flex=None, nmix="flex", reg=None):
    """abd / flex: {structure id: dense (nv, n0)} (flex None: the stored weights) -> (rig with the helpers used, {kind: seg},
    changed {structure index: dense})"""
    reg = reg or Helpers(rig)
    n0 = reg.n0
    names = [x[0] for x in rig["segs"]]
    hum = {s: names.index("hum_" + s) for s in "rl"}
    gird = {s: [names.index("scap_" + s), names.index("clav_" + s)] for s in "rl"}
    raw = {}
    for k in sorted(set(abd) | set(flex or {})):
        n = pg.idx[k]; nv = len(pg.V[k])
        old = RQ.dense_of(Wd[n], nv, n0)
        Wa = abd[k][:, :n0] if k in abd else old
        Wf = flex[k][:, :n0] if (flex and k in flex) else old
        if np.abs(Wa - Wf).max() <= TOL and np.abs(Wf - old).max() <= TOL:
            continue
        raw[n] = (composite(Wa, Wf, hum, gird, reg, nmix), old)
    used = set().union(*[u for (W, u), _ in raw.values()]) if raw else set()
    kinds = [kd for kd in reg.kinds if reg.col[kd] in used]
    rig2, idx = reg.rig_with(kinds)
    m = {reg.col[kd]: idx[kd] for kd in kinds}
    ncol = len(rig2["segs"])
    changed = {}
    for n, ((W, u), old) in raw.items():
        W2 = np.zeros((len(W), ncol)); W2[:, :n0] = W[:, :n0]
        for c in range(n0, W.shape[1]):
            if W[:, c].any():
                W2[:, m[c]] += W[:, c]
        if np.abs(W2 - pad(old, ncol)).max() > TOL:
            changed[n] = W2
    return rig2, idx, changed


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True)
    ap.add_argument("--abd", required=True, help="pickle {structure id: dense weights} right in abduction (Q401 rule)")
    ap.add_argument("--flex", help="pickle {structure id: dense weights} right in flexion (default: the stored weights)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    src = json.loads(Path(a.rig).read_text(encoding="utf-8"))
    pg = U.Page(Path(a.page_dir), a.rig, None)
    rig, Wd, _ = pg.rig()
    abd = pickle.load(open(a.abd, "rb")); abd = abd.get("newW", abd)
    flex = None
    if a.flex:
        flex = pickle.load(open(a.flex, "rb")); flex = flex.get("newW", flex)
    rig2, idx, changed = build(pg, rig, Wd, abd, flex)
    info = dict(rule=__doc__.split("HELPER")[1].strip()[:2000] if False else
                "axillary helper segments (abduction-plane axh, flexion-plane fxh; fraction of the humerus' trunk-relative rotation, "
                "swing split by plane, half twist) and composed weights: in abduction the vertex moves as the Q401 skin-follows-tissue "
                "weights, in flexion as the stored weights. Display rule (pose preview), not measured anatomy.",
                helpers=rig2["helpers"], structures=sorted(pg.ids[n] for n in changed), note=a.note)
    bad = write_rig(src, rig2, pg, Wd, changed, a.out, info)
    if a.json:
        Path(a.json).write_text(json.dumps(dict(changed=info["structures"], roundtrip_mismatch=bad, helpers=rig2["helpers"]), indent=1))
    print(f"Q402_HELPER_RIG {'OK' if not bad else 'MISMATCH'} {pg.d.name}: {len(changed)} entries re-encoded, "
          f"{len(rig2['helpers'])} helper segments -> {a.out}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
