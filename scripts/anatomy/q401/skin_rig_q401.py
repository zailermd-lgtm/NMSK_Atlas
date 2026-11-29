#!/usr/bin/env python3
"""Q401: the SKIN's pose weights round the shoulder (Base · Male / Base · Female): the skin of the shoulder girdle, axilla and upper
arm takes the weights of what lies directly under it.

    python3 scripts/anatomy/q401/skin_rig_q401.py --page-dir DIR --out RIG.json [--rig RIG0.json] [--donor-rig RIG_Q399.json]
                                                  [--params JSON] [--cache C] [--json REPORT]

Measured first (Q401 diagnosis, data/derived/Q401_diag_<page>.json): in the arm poses the structures that leave the skin lie under
the deltoid, arm and lateral-thorax skin, and that skin was bound unlike the tissue under it -- deltoid skin humerus 0.48 / scapula
0.43 over a deltoid bound humerus 0.95; skin of the upper arm with 12-30 %% trunk weight over vessels / coracobrachialis bound
humerus 0.92-0.99; lateral-thorax skin trunk 0.82-0.88 over the humeral ends of latissimus dorsi / teres major (humerus 0.67).

RULE (a display rule of the pose preview; the anatomy it rests on: the skin is carried by the superficial fascia over the deep
fascia of the muscle under it, and moves with it -- the skin / soft-tissue artefact of motion analysis is mostly a rigid motion of
the skin with the tissue under it (Blache 2017, PMID 27793408; Duprey 2017, PMID 27986326); the floor of the axilla is the axillary
fascia, continuous with the fascia of serratus anterior medially and of the arm laterally (Mannan, PDF p. 131)):
  * donors: the vertices of every bone and muscle, the muscles with their weights BEFORE the skin-follow rounds (Q398 / Q400: the
    muscles' own binding -- Q384 limb field + placed attachments), so the skin does not copy weights that were copied from it;
  * W_under(x) = sum_k exp(-(d_k - d_min) / SIGMA) W_k over the KNN nearest donor vertices: the nearest layer decides (bone where the
    skin lies on bone: acromion, clavicle, spine of the scapula; else the muscle under it);
  * W_new = a(x) W_under + (1 - a(x)) W_old, a = 1 within R1 of the nearer shoulder joint centre falling smoothly to 0 at R2, the
    distance scaled by KY below the shoulder (the region ends above the lower thorax) and by KX towards the midline (it ends before
    the neck, sternum and spine); then SMOOTH Laplacian steps over the WELDED skin surface (border vertices of different pieces that
    coincide at rest are one node, so no seam can open) inside the region; everything outside keeps its bytes;
  * the subcutaneous fat compartments in the region (fat_subcut_*, soft_unlabelled_upper_arm_*) take, at depth fraction
    s = d_muscle / (d_skin + d_muscle), s (new skin weights over them) + (1 - s) (weights of the muscle / bone under them).
Re-encoded entries: every vertex a control vertex, 3 influences (q392 encode_all); round trip checked.
"""
from __future__ import annotations

import argparse, base64, json, re, sys, zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = Path(__file__).resolve().parent
for _p in ("q399", "q398", "q394", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import under_skin_q394 as U  # noqa: E402
import rig_q398 as RQ  # noqa: E402
import rig_weights_q392 as R  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402

DONOR_SYS = ("bone", "muscle")
_LEG = ["zan_great_saphenous_vein_%s", "zan_femoral_artery_%s", "zan_femoral_vein_%s", "sciatic_n_%s", "rectus_femoris_%s", "gastrocnemius_%s"]
_ARM = ["zan_cephalic_vein_%s", "zan_basilic_vein_%s", "zan_brachial_artery_%s", "ulnar_n_%s", "biceps_brachii_%s"]
MONITORED = {t % s for t in _LEG + _ARM for s in "lr"}
PARAMS = dict(a_max=1.0, r1=140.0, r2=230.0, sigma=6.0, knn=24, smooth=6, alpha=0.5, fat=True, ky=1.6, kx=1.3,
              fat_re="^(fat_subcut_|soft_unlabelled_upper_arm)", d0=None, d1=10.0)


class Ctx:
    """the page, its rig, the shoulder centres, the rest skin test surfaces, the tested structures near the shoulders"""
    def __init__(self, page, rig=None, cache=None, roi=320.0):
        self.pg = pg = U.Page(Path(page), rig, cache)
        self.rig, self.Wd, self.blend = pg.rig()
        self.segs = [s[0] for s in self.rig["segs"]]; self.nseg = len(self.segs)
        J = {j["id"]: j for j in self.rig["joints"]}
        self.sh = {s: np.array(J["shoulder_" + s]["c"]) for s in "lr"}
        inc, _ = pg.tested()
        C_ = np.vstack(list(self.sh.values()))
        self.ids = [k for k in inc if np.min(np.linalg.norm(pg.V[k][:, None, :] - C_[None], axis=2)) < roi]
        self.sk = {"rest": U.Skin(pg.skin_ids, {k: pg.V[k] for k in pg.skin_ids}, pg.F, pg.cls(), seen=pg.seen())}

    def dense(self, k):
        return RQ.dense_of(self.Wd[self.pg.idx[k]], len(self.pg.V[k]), self.nseg)

    dense_k = dense




class SkinRule:
    def __init__(self, Rg, donor_rig=None, donors="musclebone"):
        self.Rg = Rg; pg = Rg.pg
        ids = pg.skin_ids
        self.offs = np.r_[0, np.cumsum([len(pg.V[k]) for k in ids])]
        self.X = np.vstack([pg.V[k] for k in ids])
        self.Wold = np.vstack([Rg.dense(k) for k in ids])
        # welded nodes
        pairs = cKDTree(self.X).query_pairs(0.05, output_type="ndarray")
        n = len(self.X)
        A = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
        self.ncomp, self.node = connected_components(A, directed=False)
        # node graph from the faces
        E = np.vstack([np.vstack([pg.F[k][:, [0, 1]], pg.F[k][:, [1, 2]], pg.F[k][:, [2, 0]]]) + self.offs[i] for i, k in enumerate(ids)])
        e = self.node[E]; e = e[e[:, 0] != e[:, 1]]
        m = self.ncomp
        G = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(m, m)).tocsr()
        G = ((G + G.T) > 0).astype(float)
        deg = np.asarray(G.sum(1)).ravel()
        self.Lap = G.multiply(1.0 / np.maximum(deg, 1)[:, None]).tocsr()
        self.xtree = cKDTree(self.X)
        self.Xn = np.zeros((m, 3)); np.add.at(self.Xn, self.node, self.X); self.Xn /= np.bincount(self.node, minlength=m)[:, None]
        # donors
        if donor_rig is not None:
            import pose_replica_q384 as PR
            rig, blob = PR.load_rig(donor_rig)
            S = [dict(idx=i, id=k, v=pg.V[k]) for i, k in enumerate(pg.ids)]
            Wdon = PR.decode_all(rig, blob, S)
        else:
            Wdon = Rg.Wd
        dv, dw = [], []
        inc = set(pg.tested()[0])
        for k in pg.ids:
            if donors == "musclebone" and pg.sys.get(k) not in DONOR_SYS:
                continue
            if donors == "all" and not (k in inc or pg.sys.get(k) == "bone"):
                continue
            v = pg.V[k]
            dv.append(v); dw.append(RQ.dense_of(Wdon[pg.idx[k]], len(v), Rg.nseg).astype(np.float32))
        self.DV = np.vstack(dv); self.DW = np.vstack(dw)
        self.dtree = cKDTree(self.DV)

    def rdist(self, X):
        """distance to the nearer shoulder centre, scaled by KY below the shoulder (the region ends above the lower thorax) and by
        KX towards the midline (it ends before the neck / sternum)"""
        out = []
        for side, c in self.Rg.sh.items():
            d = X - c
            lat = np.sign(c[0])
            dx = np.where(d[:, 0] * lat < 0, d[:, 0] * self.kx, d[:, 0])
            dy = np.where(d[:, 1] < 0, d[:, 1] * self.ky, d[:, 1])
            out.append(np.sqrt(dx * dx + dy * dy + d[:, 2] ** 2))
        return np.min(np.stack(out, 1), 1)

    def piece_mask(self, rx, smooth=6):
        import re
        m = np.zeros(self.ncomp)
        for i, k in enumerate(self.Rg.pg.skin_ids):
            if re.search(rx, k):
                m[self.node[self.offs[i]:self.offs[i + 1]]] = 1.0
        for _ in range(smooth):
            m = 0.5 * m + 0.5 * (self.Lap @ m)
        return m

    def build(self, a_max=1.0, r1=140.0, r2=230.0, sigma=6.0, knn=24, smooth=6, alpha=0.5, fat=False, ky=1.0, kx=1.0, fat_re=None, d0=None, d1=10.0, amul=None, pieces=None):
        Rg = self.Rg; m = self.ncomp
        self.ky, self.kx, self.fat_re = ky, kx, fat_re
        if pieces:
            pm = self.piece_mask(pieces)
            amul = pm if amul is None else amul * pm
        dist = self.rdist(self.Xn)
        u = np.clip((r2 - dist) / (r2 - r1), 0, 1)
        a = a_max * u * u * (3 - 2 * u)
        if amul is not None:
            a = a * amul
        roi = (a_max * u) > 0
        Wn_old = np.zeros((m, Rg.nseg)); np.add.at(Wn_old, self.node, self.Wold); Wn_old /= np.bincount(self.node, minlength=m)[:, None]
        Wu = Wn_old.copy()
        idx = np.where(roi)[0]
        d, nn = self.dtree.query(self.Xn[idx], k=knn)
        w = np.exp(-(d - d[:, :1]) / sigma)
        Wu[idx] = np.einsum("nk,nks->ns", w, self.DW[nn]) / w.sum(1, keepdims=True)
        if d0 is not None:      # skin far above any muscle / bone (thick fat: breast, flank) keeps its weights
            a[idx] *= np.exp(-np.maximum(d[:, 0] - d0, 0) / d1)
        Wn = a[:, None] * Wu + (1 - a[:, None]) * Wn_old
        for _ in range(smooth):
            Ws = self.Lap @ Wn
            Wn[roi] = (1 - alpha) * Wn[roi] + alpha * Ws[roi]
        Wn = Wn / np.maximum(Wn.sum(1, keepdims=True), 1e-9)
        Wv = Wn[self.node]
        out = {}
        changed_v = roi[self.node]
        for i, k in enumerate(Rg.pg.skin_ids):
            sl = slice(self.offs[i], self.offs[i + 1])
            if changed_v[sl].any():
                W = self.Wold[sl].copy(); W[changed_v[sl]] = Wv[sl][changed_v[sl]]
                out[k] = W
        info = dict(nodes_changed=int(roi.sum()), dmin_mm=[round(float(np.percentile(d[:, 0], q)), 1) for q in (5, 50, 95)])
        if fat:
            info["layer"] = self.layer(Wv, out, r1, r2, a_max, sigma, knn, amul=amul)
        return out, info

    def layer(self, Wv, out, r1, r2, a_max, sigma, knn, systems=("fat", "lymph"), amul=None):
        """the subcutaneous layer between the skin and the muscle / bone (fat compartments, lymph nodes) takes, at depth fraction
        s = d_muscle / (d_skin + d_muscle), s * (the new skin weights over it) + (1 - s) * (the weights of the muscle / bone under it),
        in the same shoulder region; the q384-monitored structures are never touched"""
        Rg = self.Rg; pg = Rg.pg
        sk = Rg.sk["rest"]
        mon = MONITORED
        n = 0
        for k in Rg.ids:
            if pg.sys.get(k) not in systems or k in mon:
                continue
            if self.fat_re and not re.search(self.fat_re, k):
                continue
            v = pg.V[k]
            dist = self.rdist(v)
            u = np.clip((r2 - dist) / (r2 - r1), 0, 1); a = a_max * u * u * (3 - 2 * u)
            if amul is not None:      # the layer under a skin node that was taken back is taken back too
                a = a * amul[self.node[self.xtree.query(v)[1]]]
            if not (a > 0).any():
                continue
            m = a > 0
            si, q, ti, _ = sk.inner.query(v[m])
            F = sk.inner.F[ti]
            b = RQ.bary(q, sk.inner.V[F[:, 0]], sk.inner.V[F[:, 1]], sk.inner.V[F[:, 2]])
            Wsk = sum(b[:, j:j + 1] * Wv[F[:, j]] for j in range(3))
            d, nn = self.dtree.query(v[m], k=knn)
            w = np.exp(-(d - d[:, :1]) / sigma)
            Wmu = np.einsum("nk,nks->ns", w, self.DW[nn]) / w.sum(1, keepdims=True)
            ds = np.abs(si); dm = d[:, 0]
            s = dm / np.maximum(ds + dm, 1e-6)
            W = Rg.dense_k(k)
            W[m] = a[m, None] * (s[:, None] * Wsk + (1 - s[:, None]) * Wmu) + (1 - a[m, None]) * W[m]
            out[k] = W / W.sum(1, keepdims=True); n += 1
        return n


def write_rig(ctx, newW, rig_in, rig_out, params):
    pg, rig = ctx.pg, ctx.rig
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    blob = zlib.decompress(base64.b64decode(src["weights_zlib_b64"]))
    changed = {}
    for k, W in newW.items():
        top, qq = R.quant3(W)
        W2 = np.zeros_like(W); np.put_along_axis(W2, top, qq / 255.0, 1)
        if np.abs(W2 - ctx.dense(k)).max() > 0.5 / 255:
            changed[pg.idx[k]] = W2
    chunks, off, new_skin, have = [], 0, [], set()
    for e in rig["skin"]:
        n = e[0]; have.add(n)
        if n in changed:
            pal, K, bts = R.encode_all(changed[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
        else:
            _, _, _, ln = R.parse_skin(e, blob); bts = blob[e[4]:e[4] + ln]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(bts); off += len(bts)
    rigid = [[g[0], [i for i in g[1] if i not in changed]] for g in rig["rigid"]]
    rigid = [g for g in rigid if g[1]]
    for n in sorted(changed):
        if n in have:
            continue
        pal, K, bts = R.encode_all(changed[n]); nv = len(pg.V[pg.ids[n]])
        new_skin.append([n, nv, K, pal, off, nv]); chunks.append(bts); off += len(bts)
    rig2 = dict(rig); rig2["skin"] = new_skin; rig2["rigid"] = rigid
    ch = sorted(pg.ids[n] for n in changed)
    rig2["q401"] = dict(rule="the skin of the shoulder girdle, axilla and upper arm takes the weights of the bone / muscle directly under it "
                             "(nearest layer; muscle weights = their own binding before the skin-follow rounds), blended in over a region round "
                             "each shoulder joint and smoothed over the welded skin surface; the subcutaneous fat between takes the depth blend of "
                             "the two. Display rule of the pose preview (scripts/anatomy/q401/skin_rig_q401.py)",
                        params=params, skin=[k for k in ch if pg.sys.get(k) == "skin"], layer=[k for k in ch if pg.sys.get(k) != "skin"])
    out = dict(src); out["rig"] = rig2
    blob2 = b"".join(chunks)
    out["weights_zlib_b64"] = base64.b64encode(zlib.compress(blob2, 9)).decode("ascii")
    Path(rig_out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    bad = 0
    for e in new_skin:
        if e[0] in changed:
            ctrl, pi, wq, _ = R.parse_skin(e, blob2)
            W3 = R.decode(pg.V[pg.ids[e[0]]], ctrl, R.dense_controls(pi, wq, e[3], ctx.nseg))
            bad += int(np.abs(W3 - changed[e[0]]).max() > 1.5 / 255)
    return ch, bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--donor-rig", help="rig whose MUSCLE weights are the donors (default: the --rig itself)")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--cache")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    ctx = Ctx(a.page_dir, a.rig, a.cache)
    params = dict(PARAMS); params.update(json.loads(a.params))
    rule = SkinRule(ctx, donor_rig=a.donor_rig)
    newW, info = rule.build(**params)
    ch, bad = write_rig(ctx, newW, ctx.pg.rig_path, a.out, params)
    if a.json:
        Path(a.json).write_text(json.dumps(dict(schema="nmsk.q401.skin_rig.v1", page=ctx.pg.d.name, params=params, info=info, changed=ch,
                                                roundtrip_mismatch=bad), indent=1, default=float) + "\n")
    print(f"Q401_SKIN_RIG {'OK' if not bad else 'MISMATCH'} {ctx.pg.d.name}: {len(ch)} entries re-weighted "
          f"({sum(1 for k in ch if ctx.pg.sys.get(k) == 'skin')} skin) -> {a.out}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
