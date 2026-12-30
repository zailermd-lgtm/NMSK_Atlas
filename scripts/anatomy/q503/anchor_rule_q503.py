#!/usr/bin/env python3
"""Q503: attachment footprints of the muscles that cross the knee, the hip or the elbow move 100 % with their bone (Base · Male / Base · Female).

    python3 scripts/anatomy/q503/anchor_rule_q503.py base_m --page-dir DIR --rig IN.json --out OUT.json [--fade MM] [--json REP]

Owner 2026-12-29: "the tendon is anchored to the bone, but the bone cannot change shape when the posture changes".
Measured on the live rig (scripts/anatomy/q503/verify_anchor_q503.py): every bone mesh moves rigidly, but the placed footprints of
some crossing muscles slide on their bone in a pose (popliteus femoral origin up to 15 mm at knee 140, gracilis origin up to 28 mm
at hip 90, biceps brachii radial insertion up to 11 mm at elbow 140), because the skinning weights there are mixed and pose
correctives (Q404 / Q478 / Q497 / Q502) move them.

Rule (a display rule, not anatomy; numbers are rule-based / our convention):
  * footprint = the structure's vertices of a placed site (data/derived/Q220_parts_z<page>.json, rule end_snap_bone, as
    scripts/anatomy/q384/attach_q384.py reads it: within the patch radius 8..30 mm of the site centre and within 10 mm of the bone);
  * a footprint vertex takes 100 % of its bone's segment and no corrective offset -> it moves exactly with the bone;
  * the vertices of the same structure within FADE mm of the footprint (rest distance to the nearest footprint vertex) blend
    from that (s = 1 at the footprint) to their own weights and offsets (s = 0 at FADE mm), s = smoothstep, so the tendon leaves the
    footprint without a step; the belly beyond FADE mm keeps its weights and correctives: its length still changes with the pose.
Only the structures named in rig["q503"]["structures"] change (weights re-encoded with every vertex a control vertex, as Q392 does;
their corrective entries re-encoded with one control per vertex). Every other byte of weights and correctives is kept.
Idempotent: a structure already listed in rig["q503"] is left as it is. Chain position: LAST (after every rule that writes correctives).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import pose_replica_q384 as PR  # noqa: E402

FADE = 5.0             # mm, rule-based / our convention (Q503): 5 / 8 / 12 / 25 / 40 / 50 tried; longer fades cut the length change of pronator teres, vasti, biceps
JOINTS = ("knee", "hip", "elbow")
SYSTEMS = ("muscle",)
SITE_FADE = {("base_m", "popliteus", "femur"): 21.0, ("base_f", "popliteus", "femur"): 19.0}   # (page, structure, bone) or (structure, bone) -> fade mm; chosen in Q503 (summary)
FADE_DEEP = {("popliteus", "femur"): 26.0}   # fade at knee >= 120 deg (ramped from the weight fade over 60..120 deg), per-node correctives only
# Q514 knee motion (rig["q514"]): the tibia also turns inwards, and the popliteus exit direction at the femoral footprint changed 20 deg
# at 140 with the 26-mm fade (limit 15, verify_anchor_q503): [[deg, mm], ...] from the weight fade at 60 deg (rule-based / our convention).
# Tried on the round-1 Q514 rigs (exit k120 / k140, fold <= 60): 30 / 38 mm -> M 11.6 / 9.9, F 12.5 / 9.9 deg (folds 43-50);
# 32 / 46 mm -> M 10.4 / 6.8, F 11.2 / 6.8; the smaller change kept.
FADE_DEEP_Q514 = {("popliteus", "femur"): [[120, 30.0], [140, 38.0]]}
if os.environ.get("Q503_FADE_DEEP_Q514"):       # experiments only: "120:28,140:36"
    FADE_DEEP_Q514 = {("popliteus", "femur"): [[float(x) for x in t.split(":")] for t in os.environ["Q503_FADE_DEEP_Q514"].split(",")]}


def deep_fade(f0, tab, a):
    """fade (mm) at knee angle a: tab is a number (Q503: ramped from f0 over 60..120 deg, then constant) or a Q514 [[deg, mm], ...] table"""
    if isinstance(tab, (int, float)):
        u = float(np.clip((a - 60.0) / 60.0, 0.0, 1.0))
        return (1 - u) * f0 + u * tab
    return float(np.interp(a, [60.0] + [t[0] for t in tab], [f0] + [t[1] for t in tab]))


if os.environ.get("Q503_SITE_FADE_X"):          # experiments only: "struct:bone:mm,..."
    SITE_FADE.update({tuple(t.split(":")[:2]): float(t.split(":")[2]) for t in os.environ["Q503_SITE_FADE_X"].split(",")})


def fade_of(key, struct, bone, default):
    return SITE_FADE.get((key, struct, bone), SITE_FADE.get((struct, bone), default))


EXCLUDE = {("base_f", "semitendinosus_r", "tibia_r"), ("base_m", "biceps_brachii", "radius"), ("base_f", "biceps_brachii", "radius")}    # left as they are: anchoring put the semitendinosus centre line into bone (Q497 cell) and kinked the biceps at elbow 120 (q384 kink > 35 deg); Q503 summary
SITE_PLATEAU = {}      # (structure, bone) -> mm beyond the footprint still fully carried by the bone
RETARGET = {"popliteus"}   # knee correctives re-solved per node (keeps the Q502 path beyond the fade)


def quant3(W):
    top = np.argsort(-W, axis=1, kind="stable")[:, :3]
    tw = np.take_along_axis(W, top, 1); tw = tw / np.maximum(tw.sum(1, keepdims=True), 1e-9)
    q = np.round(tw * 255).astype(np.int32); q[:, 0] += 255 - q.sum(1)
    return top, np.clip(q, 0, 255)


class Light:
    """page geometry + decoded rig (no bone grids): what anchor_lib_q503.sites / crossing need"""
    def __init__(self, key, page_dir, rig_path):
        os.environ["Q241_SRC_" + key] = str(Path(page_dir).resolve())
        import model as MD
        self.key = key
        self.S = MD.Model(key).S
        self.by = {x["id"]: x for x in self.S}
        self.V = {x["id"]: np.asarray(x["v"], float) for x in self.S}
        self.rig, self.blob = PR.load_rig(rig_path)
        if self.rig["nv"] != [len(x["v"]) for x in self.S]:
            raise SystemExit("%s: the page geometry differs from the rig's" % key)
        self.names = [s[0] for s in self.rig["segs"]]
        self.W = PR.decode_all(self.rig, self.blob, self.S)


def sstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def parse_skin(entry, blob):
    i, nv, K, pal, off, nc = entry
    p = off + ((nv + 7) >> 3) + K * nc + (K - 1) * nc
    return p - off


def encode_all(W):
    """every vertex a control (scripts/anatomy/q392/rig_weights_q392.py encode_all) -> (pal, K, bytes)"""
    nv = len(W)
    top = np.argsort(-W, axis=1, kind="stable")[:, :3]
    tw = np.take_along_axis(W, top, 1); tw = tw / np.maximum(tw.sum(1, keepdims=True), 1e-9)
    q = np.round(tw * 255).astype(np.int32); q[:, 0] += 255 - q.sum(1); q = np.clip(q, 0, 255)
    used = np.unique(top[q > 0]); pal = sorted(int(s) for s in used); pm = {s: n for n, s in enumerate(pal)}
    K = max(1, int((q > 0).any(0).nonzero()[0].max() + 1))
    pi = np.zeros((nv, K), np.uint8)
    for k in range(K):
        pi[:, k] = [pm.get(int(s), 0) for s in top[:, k]]
        if k:
            pi[q[:, k] == 0, k] = pi[q[:, k] == 0, 0]
    b = np.packbits(np.ones(nv, bool)).tobytes() + b"".join([pi[:, k].tobytes() for k in range(K)] + [q[:, k].astype(np.uint8).tobytes() for k in range(1, K)])
    return pal, K, b


def cor_chunk_len(nv, off, nn, nc):
    p = off + 4 * nv + 2 * nn + 6 * nv + 2 * nv
    p += p % 2
    return p + 6 * nn * nc - off


def cor_chunk(vi, nd, D, unit, off):
    """one control per vertex: -> bytes starting at absolute offset `off` (4-aligned)"""
    nv, nn = len(vi), len(nd)
    b = bytearray()
    b += np.asarray(vi, "<u4").tobytes() + np.asarray(nd, "<u2").tobytes()
    cid = np.repeat(np.arange(nv, dtype="<u2")[:, None], 3, 1)
    b += cid.tobytes() + np.zeros((nv, 2), np.uint8).tobytes()
    if (off + len(b)) % 2:
        b += b"\0"
    Dq = np.clip(np.round(D / unit), -32767, 32767).astype("<i2")      # (nn, nv, 3)
    b += Dq.tobytes()
    return bytes(b)


def run(key, page_dir, rig_in, out, fade=FADE, rep=None):
    sys.path.insert(0, str(HERE))
    import anchor_lib_q503 as A
    import fk as FK
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    L = Light(key, page_dir, rig_in)
    rig = src["rig"]; blob = L.blob; nseg = len(rig["segs"])
    done = set((rig.get("q503") or {}).get("structures") or [])
    st = [s for s in A.sites(L, SYSTEMS)]
    cr = A.crossing(L, st)
    targ = {}
    for s in st:
        if (key, s["sid"][:-2], s["bid"][:-2]) in EXCLUDE or (key, s["sid"], s["bid"]) in EXCLUDE:
            continue
        if s["sid"] in cr and cr[s["sid"]] & set(JOINTS) and s["sid"] not in done:
            targ.setdefault(s["sid"], []).append(s)
    cblob = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])) if src.get("corrective_zlib_b64") else b""
    cdec = FK.cor_decode(rig, cblob) if cblob else {}
    clist = FK.cor_list(rig)
    newW, S_of, report, ret = {}, {}, {}, {}
    for sid, ss in sorted(targ.items()):
        x = L.by[sid]; i = x["idx"]; o = L.W[i]; v = L.V[sid]; nv = len(v)
        W = np.zeros((nv, nseg)); np.add.at(W, (np.repeat(np.arange(nv), o[1].shape[1]), o[1].ravel()), o[2].ravel())
        s_all = np.zeros(nv); seg_all = np.full(nv, -1); d_tip = tip_seg = tip_key = None
        for s in ss:                       # each footprint: s = 1 on it, smoothstep to 0 at `fade` mm
            d = cKDTree(v[s["verts"]]).query(v)[0]
            if s.get("tip_only"):
                d_tip, tip_seg, tip_key = d, s["seg"], (sid[:-2], s["bid"][:-2])
            fd = fade_of(key, sid[:-2], s["bid"][:-2], fade)
            pl = SITE_PLATEAU.get((sid[:-2], s["bid"][:-2]), 0.0)
            sv = 1.0 - sstep((d - pl) / max(fd - pl, 1e-6))
            take = sv > s_all
            s_all[take] = sv[take]; seg_all[take] = s["seg"]
        oh = np.zeros_like(W); m = seg_all >= 0
        oh[np.where(m)[0], seg_all[m]] = 1.0
        W2 = s_all[:, None] * oh + (1.0 - s_all[:, None]) * W
        newW[i] = W2; S_of[i] = s_all
        if sid[:-2] in RETARGET:
            ret[i] = (sid, s_all, seg_all, d_tip, tip_seg, tip_key)
        report[sid] = dict(sites=[dict(type=s["type"], bone=s["bid"], footprint_vertices=int(len(s["verts"]))) for s in ss],
                           blended_vertices=int((s_all > 0).sum()))
    # weights blob
    chunks, off, new_skin = [], 0, []
    for e in rig["skin"]:
        n = e[0]
        if n in newW:
            pal, K, b = encode_all(newW[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
        else:
            b = blob[e[4]:e[4] + parse_skin(e, blob)]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    rig["skin"] = new_skin
    src["weights_zlib_b64"] = base64.b64encode(zlib.compress(b"".join(chunks), 9)).decode("ascii")
    # RETARGET structures: all their correctives of the knee go into the finest knee entry of that side, re-solved per node so that
    # posed = s x (carried by the bone) + (1 - s) x (as before), exactly at each node; the posed shape beyond the fade is the same as before
    retD = {}
    fdeep = FADE_DEEP_Q514 if rig.get("q514") else FADE_DEEP
    for i, (sid, s_all, seg_all, d_tip, tip_seg, tip_key) in ret.items():
        sd = sid[-1]; jid = "knee_%s" % sd
        # Q514: never the thigh-twist entry (knee_<s>_q514tw, thigh-side rule): the anchors go into the finest glide entry as before
        cands = [(len(c["gx"]), ci) for ci, c in enumerate(clist) if c["src"] == jid and len(c.get("gy") or [0]) == 1
                 and not c["id"].endswith("_q514tw")]
        if not cands:
            continue
        ci_best = max(cands)[1]; c = clist[ci_best]
        v = L.V[sid]; o = L.W[i]; blend = PR.blend_of(rig)
        top, q = quant3(newW[i]); w_new = q / 255.0
        D = []
        for a in c["gx"]:
            M = PR.fk(L.rig, {jid: {"flex": a}})
            P_old = blend(PR.cor_apply(M, i, v), o[1], o[2], M)
            s_n, seg_n = s_all, seg_all
            if d_tip is not None and tip_key in fdeep:            # deeper flexion: the bone carries the tendon farther out
                fd = deep_fade(fade_of(key, *tip_key, fade), fdeep[tip_key], a)
                st_ = 1.0 - sstep(d_tip / fd); other = np.where(seg_all == tip_seg, 0.0, s_all)
                use = st_ > other
                s_n = np.where(use, st_, other); seg_n = np.where(use, tip_seg, seg_all)
            Ab = np.stack([M[g] if g >= 0 else np.eye(4) for g in seg_n])
            P_bone = np.einsum("nij,nj->ni", Ab[:, :3, :3], v) + Ab[:, :3, 3]
            P_t = s_n[:, None] * P_bone + (1.0 - s_n[:, None]) * P_old
            t0 = blend(np.zeros_like(v), top, w_new, M)
            Rv = np.stack([blend(np.tile(e, (len(v), 1)), top, w_new, M) - t0 for e in np.eye(3)], 2)
            D.append(np.einsum("nji,nj->ni", Rv, P_t - t0) - v)
        D = np.array(D); D[:, s_all >= 1.0, :] = 0.0
        keep = np.abs(D).max((0, 2)) > 0.005
        retD[i] = (ci_best, jid, np.where(keep)[0], D[:, keep, :])
        report[sid]["retarget"] = dict(entry=c["id"], vertices=int(keep.sum()), max_offset_mm=round(float(np.abs(D).max()), 2))
    # correctives blob: entries of the named structures scaled by (1 - s) per vertex (footprint: none); the rest copied
    if cblob:
        out_b = bytearray(); dmap = {}
        for si, L_ in cdec.items():
            for ci, vi, nd, D in L_:
                dmap[(ci, si)] = (vi, nd, D)
        for ci, c in enumerate(clist):
            u = c.get("unit", 0.01); ents = []
            for en in c["ent"]:
                si, nv_, off0, nn, nc = en
                while len(out_b) % 4:
                    out_b += b"\0"
                if si in retD and c["src"] == retD[si][1]:
                    if ci != retD[si][0]:
                        continue
                    _, _, vk, Dk = retD.pop(si)
                    b = cor_chunk(vk, np.arange(len(c["gx"])), Dk, u, len(out_b))
                    ents.append([si, int(len(vk)), len(out_b), int(len(c["gx"])), int(len(vk))])
                elif si in S_of:
                    vi, nd, D = dmap[(ci, si)]
                    f = 1.0 - S_of[si][vi]
                    keep = f > 1e-6
                    D2 = D[:, keep, :] * f[keep][None, :, None]
                    if keep.sum() == 0:
                        continue
                    b = cor_chunk(vi[keep], nd, D2, u, len(out_b))
                    ents.append([si, int(keep.sum()), len(out_b), int(nn), int(keep.sum())])
                    report[L.S[si]["id"]].setdefault("corrective_vertices_dropped", 0)
                    report[L.S[si]["id"]]["corrective_vertices_dropped"] += int((~keep).sum())
                else:
                    b = cblob[off0:off0 + cor_chunk_len(nv_, off0, nn, nc)]
                    # the in-chunk pad depends on the absolute offset: both offsets are 4-aligned, so it is the same
                    ents.append([si, nv_, len(out_b), nn, nc])
                out_b += b
            for si in [k for k, r in retD.items() if r[0] == ci]:      # the chosen entry did not list the structure before
                while len(out_b) % 4:
                    out_b += b"\0"
                _, _, vk, Dk = retD.pop(si)
                ents.append([si, int(len(vk)), len(out_b), int(len(c["gx"])), int(len(vk))])
                out_b += cor_chunk(vk, np.arange(len(c["gx"])), Dk, u, len(out_b))
            c["ent"] = ents
        src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(out_b), 9)).decode("ascii")
    q = rig.get("q503") or dict(rule="attachment footprints of the muscles crossing knee / hip / elbow move 100 % with their bone (scripts/anatomy/q503/anchor_rule_q503.py)",
                               note="display rule, not anatomy: footprint vertices take their bone's segment only and no corrective; within fade_mm of the footprint the weights and correctives blend back (smoothstep); the belly keeps its own, so its length still follows the pose",
                               fade_mm=fade, contact_mm=A.CONTACT, structures=[])
    q["structures"] = sorted(set(q["structures"]) | set(report))
    rig["q503"] = q
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q503_RULE %s: %d structures re-anchored (%d already) -> %s" % (key, len(report), len(done), out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--fade", type=float, default=FADE); ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.fade, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
