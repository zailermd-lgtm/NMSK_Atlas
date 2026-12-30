#!/usr/bin/env python3
"""Q507: both ends of every ligament crossing the knee, the hip or the elbow are fixed to their bone; the iliotibial tract's tibial
insertion (Gerdy's tubercle) is fixed to the tibia (Base · Male / Base · Female).

    python3 scripts/anatomy/q507/ligament_anchor_q507.py base_m|base_f --page-dir DIR --rig IN.json --out OUT.json [--json REP]

Owner 2026-12-29: "the tendon is anchored to the bone, but the bone cannot change shape when the posture changes"; "anchor the
ligaments"; "a muscle stretches; tendons and ligaments almost do not, unless they tear".
Measured on the live rig (census_q507.py): the bony ends of the ligaments slide on their bone in POSE (iliotibial tract tibial
insertion 47 mm at knee 140, ACL tibial 28-29 mm, popliteofibular femoral 26-36 mm, iliofemoral descending part 21-22 mm at hip 90 ...).

Rule (a display rule, numbers rule-based / our convention):
  LIGAMENTS (two or more footprints on different segments): footprints = ligament_lib_q507 (placed sites as Q503; contact
    footprints for the ligaments in CONTACT_LIGS, which have no placed site). Every vertex is re-weighted to the footprint
    segments only, by inverse squared rest distance to each footprint (a footprint vertex: 100 % its bone); no corrective offset.
    So each end moves exactly with its bone and the part between follows the two bones - its length is whatever the two bones'
    motion gives (nothing imposed; ligament_lib_q507.lengths reports it).
  ILIOTIBIAL TRACT: its two placed ends (pelvis origin, Gerdy's tubercle) are pinned as Q503 pins a muscle footprint (100 % the bone,
    no corrective), with a smoothstep fade back to the tract's own weights / correctives over ITB_FADE mm from the tibial footprint
    (FADE_ORIGIN mm at the pelvis), so the proximal tract stays with the pelvis / thigh fascia as now and may slide over the lateral
    femoral epicondyle (real).
Only the structures written to rig["q507"]["structures"] change (weights re-encoded every vertex a control, as Q392 / Q503; their
corrective entries dropped (ligaments) or scaled by 1 - s (tract)). Every other byte is kept. Idempotent: a listed structure is
skipped. Chain position: LAST (after Q503 anchor_rule_q503.py).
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
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q503"))
import anchor_rule_q503 as Q  # noqa: E402

TRACT = ("iliotibial_tract",)
ITB_FADE = 60.0          # mm from Gerdy's tubercle footprint (rule-based / our convention, Q507; see summary for the values tried)
ITB_FADE_Q514 = 40.0     # Q514 knee (tibia turning inwards + roll-back): with 60 the tract part at the lateral epicondyle went with the tibia and
                         # left it (0 vertices within 30 mm at knee 120, verify_ligaments_q507 'tract' cell); 40 keeps 2-8 there (Base M)
FADE_ORIGIN = 5.0        # mm, as Q503
IDW_P = 2.0
CONTACT_LIGS = ("ischiofemoral_ligament", "pubofemoral_ligament", "transverse_part_of_iliofemoral_ligament", "oblique_popliteal_ligament",
                "arcuate_popliteal_ligament", "radial_collateral_ligament", "ulnar_collateral_ligament", "annular_ligament")
ONLY_BONES = {"annular_ligament": ("ulna",), "ulnar_collateral_ligament": ("humerus", "ulna")}   # contact footprints that are not attachments
# (the annular ligament rings the radial head and attaches only to the ulna's radial notch; the ulnar collateral ligament does not
# attach to the radius) - recalled / unverified textbook anatomy
END_ONLY = {"popliteofibular_ligament": "fibula", "arcuate_popliteal_ligament": "fibula"}
# only the fibular end is bony: LaPrade et al. 2003 (doi:10.1177/03635465030310062101, abstract) gives the popliteofibular ligament's
# two divisions attaching at the fibular styloid and no femoral attachment (its proximal end joins the popliteus tendon - recalled /
# unverified); the arcuate ligament arches from the styloid into the posterior capsule (recalled / unverified). Their placed /
# contact "femoral" footprints are not attachments: pinned there, the popliteofibular ligament lengthened +164 % at knee 140 (M).
# The fibular end is pinned with a END_FADE smoothstep fade (as the tract); the rest keeps its weights and correctives.
END_FADE = 3.0             # mm (rule-based / our convention): 3 / 10 / 20 tried; 10 and 20 put 12-22 more popliteofibular vertices outside the skin at knee 140 (M)
END_TIP = 4.0           # mm (rule-based / our convention; LaPrade 2003: divisions attach 1.6-2.8 mm from the styloid tip); 8 mm put 8 more F PFL_l vertices outside the skin at knee 140
EXCLUDE: set = set()     # (page, structure) left as they are


def base(sid):
    s = sid[4:] if sid.startswith("zan_") else sid
    return s[:-2] if s[-2:] in ("_l", "_r") else s


def footprints(rg):
    sys.path.insert(0, str(HERE))
    import ligament_lib_q507 as LL
    pl, cr = LL.placed(rg)
    ct = [s for s in LL.contact(rg, set(cr)) if base(s["sid"]) in CONTACT_LIGS
          and (base(s["sid"]) not in ONLY_BONES or s["bid"][:-2] in ONLY_BONES[base(s["sid"])])]
    pl = [s for s in pl + ct if base(s["sid"]) not in END_ONLY or s["bid"][:-2] == END_ONLY[base(s["sid"])]]; ct = []
    for s in pl:                      # END_ONLY: the footprint is the tip of the patch (within END_TIP mm of the patch vertex farthest
        if base(s["sid"]) in END_ONLY:   # from the ligament's centroid) - LaPrade 2003: the divisions attach 1.6-2.8 mm from the styloid tip
            v = rg.V[s["sid"]]; pv = v[s["verts"]]
            tip = pv[np.argmax(np.linalg.norm(pv - v.mean(0), axis=1))]
            s["verts"] = s["verts"][np.linalg.norm(pv - tip, axis=1) <= END_TIP]
    by = {}
    for s in pl + ct:
        by.setdefault(s["sid"], []).append(s)
    return {k: v for k, v in by.items() if len({s["seg"] for s in v}) >= 2 or base(k) in TRACT or base(k) in ONLY_BONES or base(k) in END_ONLY}


def run(key, page_dir, rig_in, out, rep=None, itb_fade=ITB_FADE, push=True):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    L = Q.Light(key, page_dir, rig_in)
    rig = src["rig"]; blob = L.blob; nseg = len(rig["segs"])
    if rig.get("q514") and itb_fade == ITB_FADE:
        itb_fade = ITB_FADE_Q514
    done = set((rig.get("q507") or {}).get("structures") or [])
    fps = {k: v for k, v in footprints(L).items() if k not in done and (key, base(k)) not in EXCLUDE}
    if not fps:                       # nothing new: the output is the input, byte for byte
        Path(out).write_bytes(Path(rig_in).read_bytes())
        print("Q507_RULE %s: 0 structures anchored (%d already) -> %s" % (key, len(done), out))
        return {}
    newW, S_of, report = {}, {}, {}
    for sid, ss in sorted(fps.items()):
        x = L.by[sid]; i = x["idx"]; o = L.W[i]; v = L.V[sid]; nv = len(v)
        if base(sid) in TRACT or base(sid) in END_ONLY:
            W = np.zeros((nv, nseg)); np.add.at(W, (np.repeat(np.arange(nv), o[1].shape[1]), o[1].ravel()), o[2].ravel())
            s_all = np.zeros(nv); seg_all = np.full(nv, -1)
            for s in ss:
                d = cKDTree(v[s["verts"]]).query(v)[0]
                fd = END_FADE if base(sid) in END_ONLY else itb_fade if s["type"] == "insertion_point" else FADE_ORIGIN
                sv = 1.0 - Q.sstep(d / fd); take = sv > s_all
                s_all[take] = sv[take]; seg_all[take] = s["seg"]
            oh = np.zeros_like(W); m = seg_all >= 0; oh[np.where(m)[0], seg_all[m]] = 1.0
            newW[i] = s_all[:, None] * oh + (1.0 - s_all[:, None]) * W; S_of[i] = s_all
            kind = ("fibular end pinned, fade %g mm; the non-bony end keeps its weights" % END_FADE if base(sid) in END_ONLY
                    else "tract: ends pinned, fade %g mm (tibia) / %g mm (pelvis)" % (itb_fade, FADE_ORIGIN))
        else:
            segs = sorted({s["seg"] for s in ss})
            D = np.full((nv, len(segs)), np.inf)
            for s in ss:
                d = cKDTree(v[s["verts"]]).query(v)[0]; d[s["verts"]] = 0.0
                k = segs.index(s["seg"]); D[:, k] = np.minimum(D[:, k], d)
            zero = D <= 1e-9
            Wk = np.where(zero.any(1, keepdims=True), zero.astype(float), 1.0 / np.maximum(D, 1e-9) ** IDW_P)
            Wk /= Wk.sum(1, keepdims=True)
            W = np.zeros((nv, nseg)); W[:, segs] = Wk
            newW[i] = W; S_of[i] = np.ones(nv)
            kind = "ligament: ends pinned, between = inverse-square blend of the end bones, no corrective"
        report[sid] = dict(rule=kind, sites=[dict(type=s["type"], bone=s["bid"], src=s["src"], footprint_vertices=int(len(s["verts"]))) for s in ss])
    # weights blob
    chunks, off, new_skin = [], 0, []
    for e in rig["skin"]:
        n = e[0]
        if n in newW:
            pal, K, b = Q.encode_all(newW[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
        else:
            b = blob[e[4]:e[4] + Q.parse_skin(e, blob)]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    rig["skin"] = new_skin
    src["weights_zlib_b64"] = base64.b64encode(zlib.compress(b"".join(chunks), 9)).decode("ascii")
    # correctives: named structures scaled by (1 - s) per vertex (ligaments: s = 1 -> dropped); the rest copied byte for byte
    if src.get("corrective_zlib_b64"):
        import fk as FK
        cblob = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"]))
        cdec = FK.cor_decode(rig, cblob); clist = FK.cor_list(rig)
        dmap = {(ci, si): (vi, nd, D) for si, L_ in cdec.items() for ci, vi, nd, D in L_}
        out_b = bytearray()
        for ci, c in enumerate(clist):
            u = c.get("unit", 0.01); ents = []
            for en in c["ent"]:
                si, nv_, off0, nn, nc = en
                while len(out_b) % 4:
                    out_b += b"\0"
                if si in S_of:
                    vi, nd, D = dmap[(ci, si)]
                    f = 1.0 - S_of[si][vi]; keep = f > 1e-6
                    report[L.S[si]["id"]]["corrective_vertices_dropped"] = report[L.S[si]["id"]].get("corrective_vertices_dropped", 0) + int((~keep).sum())
                    if keep.sum() == 0:
                        continue
                    b = Q.cor_chunk(vi[keep], nd, D[:, keep, :] * f[keep][None, :, None], u, len(out_b))
                    ents.append([si, int(keep.sum()), len(out_b), int(nn), int(keep.sum())])
                else:
                    b = cblob[off0:off0 + Q.cor_chunk_len(nv_, off0, nn, nc)]
                    ents.append([si, nv_, len(out_b), nn, nc])
                out_b += b
            c["ent"] = ents
        src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(out_b), 9)).decode("ascii")
    q = rig.get("q507") or dict(rule="both ends of the ligaments crossing knee / hip / elbow move 100 % with their bone; the iliotibial tract's tibial insertion moves with the tibia (scripts/anatomy/q507/ligament_anchor_q507.py)",
                               note="display rule, rule-based / our convention: ligament = inverse-square blend of its end bones (no imposed length, no corrective); tract ends pinned with a smoothstep fade",
                               itb_fade_mm=itb_fade, structures=[])
    q["structures"] = sorted(set(q["structures"]) | set(report))
    rig["q507"] = q
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if push:
        pushout(key, page_dir, out, [k for k in report if base(k) not in TRACT and base(k) not in END_ONLY], fps, report)
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q507_RULE %s: %d structures anchored (%d already) -> %s" % (key, len(report), len(done), out))
    return report


PUSH_ENTRY = {"knee": "knee_%s_q497", "hip": "hip_%s_q478", "elbow": "elbow_%s_q478"}   # existing one-dof entries the push-out rides on
# SLACK BOW: a two-ended ligament whose centre line comes out shorter than at rest (slack) is bowed - a parabolic arc of its rest
# length over the current chord, sin(pi t) along it, away from the nearest bone - instead of compressed along its line (owner
# 2026-12-29: "tendons and ligaments almost do not stretch"; rule-based / our convention). Then the push-out below.
PUSH_MARGIN = 0.3        # mm outside the bone surface (or the rest depth, if deeper) a pushed vertex is put at
SMOOTH_IT = 4            # neighbour-averaging passes over the push field (spreads a push to the neighbouring vertices: a bow, not a spike)


def pushout(key, page_dir, rig_path, sids, fps, report):
    """Ligament vertices the bone motion would put deeper into a bone of the joint than they are at rest are pushed back out along the
    bone's distance gradient, per node of the joint's one-dof corrective entry; the push is stored as that entry's rest-space offsets
    (exact at the nodes, linear between, as every corrective). Footprint vertices are never pushed."""
    sys.path.insert(0, str(HERE))
    import ligament_lib_q507 as LL
    import fk as FK
    import pose_replica_q384 as PR
    G = LL.G
    src = json.loads(Path(rig_path).read_text(encoding="utf-8")); rig = src["rig"]
    rg = LL.rig(key, page_dir, rig_path, os.environ.get("Q507_CACHE"))
    clist = FK.cor_list(rig); blend = PR.blend_of(rg.rig)
    cblob = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    for sid in sids:
        ss = fps[sid]; names = {rg.names[s["seg"]] for s in ss}
        jt = "knee" if any(n[:3] in ("tib", "pat") for n in names) else "elbow" if any(n[:3] in ("uln", "rad") for n in names) else "hip"
        sd = sid[-1]; eid = PUSH_ENTRY[jt] % sd
        ci = [k for k, c in enumerate(clist) if c["id"] == eid]
        if not ci:
            continue
        c = clist[ci[0]]; jid = c["src"]
        i = rg.by[sid]["idx"]; o = rg.W[i]; v = rg.V[sid]; nv = len(v)
        segn = [x % sd if "%" in x else x for x in G.SEGS[jt]]
        foot = np.zeros(nv, bool)
        for s_ in ss:
            foot[s_["verts"]] = True
        f = np.asarray(rg.by[sid]["f"], int)
        nb = [set() for _ in range(nv)]
        for a_, b_ in ((0, 1), (1, 2), (2, 0)):
            for x, y in zip(f[:, a_], f[:, b_]):
                nb[x].add(y); nb[y].add(x)
        nb = [np.array(sorted(n), int) for n in nb]

        def sdist(P, M):
            best = np.full(len(P), np.inf); grad = np.zeros_like(P)
            for sg in segn:
                A_ = M[rg.names.index(sg)]; g = rg.grids["%s_%s" % (jt, sd), sg]
                L_ = (P - A_[:3, 3]) @ A_[:3, :3]; d = G.query(g, L_)
                e = 0.75; gl = np.stack([(G.query(g, L_ + e * u) - G.query(g, L_ - e * u)) / (2 * e) for u in np.eye(3)], 1)
                take = d < best; best[take] = d[take]; grad[take] = (gl @ A_[:3, :3].T)[take]
            n = grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-9)
            return best, n
        d_rest, _ = sdist(v, rg.M({}))
        tgt = np.minimum(d_rest, 0.0) + PUSH_MARGIN
        segs2 = sorted({s_["seg"] for s_ in ss})
        sl = None
        if len(segs2) == 2:              # slack bow: parameter t along the ligament = its share of the second end's bone
            t_par = np.zeros(nv)
            for k_ in range(o[1].shape[1]):
                t_par += np.where(o[1][:, k_] == segs2[1], o[2][:, k_], 0.0)
            sl, _, _ = G.PM.slabs(v, rg.by[sid]["f"], cluster=False)
            L0 = float(np.linalg.norm(np.diff(G.PM._centres(v, sl), axis=0), axis=1).sum())
            ca = [np.mean(np.vstack([v[s_["verts"]] for s_ in ss if s_["seg"] == g]), 0) for g in segs2]
        D = []; npush = 0; bowmax = 0.0
        for a in c["gx"]:
            M = rg.M({jid: {"flex": float(a)}}); P0 = blend(v, o[1], o[2], M); P = P0.copy()
            if sl is not None:
                Lc = float(np.linalg.norm(np.diff(G.PM._centres(P, sl), axis=0), axis=1).sum())
                if Lc < L0 - 0.5:
                    A0, A1 = M[segs2[0]], M[segs2[1]]
                    e0 = A0[:3, :3] @ ca[0] + A0[:3, 3]; e1 = A1[:3, :3] @ ca[1] + A1[:3, 3]
                    ch = (e1 - e0) / max(np.linalg.norm(e1 - e0), 1e-9)
                    mid = np.abs(t_par - 0.5) < 0.2
                    _, nrm = sdist(P[mid] if mid.any() else P, M)
                    dvec = nrm.mean(0); dvec -= ch * (dvec @ ch)
                    if np.linalg.norm(dvec) > 1e-6:
                        dvec /= np.linalg.norm(dvec)
                        h = np.sqrt(3.0 * Lc * (L0 - Lc) / 8.0)          # parabolic arc: arc length ~ chord + 8 h^2 / (3 chord)
                        bow = h * np.sin(np.pi * np.clip(t_par, 0, 1)); bow[foot] = 0.0
                        P = P + bow[:, None] * dvec; bowmax = max(bowmax, float(h))
            P0b = P.copy()
            for _ in range(3):
                d, n = sdist(P, M); m = (d < tgt - PUSH_MARGIN - 0.2) & ~foot
                if not m.any():
                    break
                P[m] += (tgt[m] - d[m])[:, None] * n[m]
            dlt = P - P0
            for _ in range(SMOOTH_IT):
                dn = np.array([dlt[k] if len(nb[k]) == 0 else 0.5 * dlt[k] + 0.5 * dlt[nb[k]].mean(0) for k in range(nv)])
                big = np.linalg.norm(dlt, axis=1) > np.linalg.norm(dn, axis=1)
                dlt = np.where(big[:, None], dlt, dn); dlt[foot] = 0.0
            P = P0 + dlt
            d, n = sdist(P, M); m = (d < tgt - PUSH_MARGIN - 0.2) & ~foot
            P[m] += (tgt[m] - d[m])[:, None] * n[m]
            dlt = P - P0; dlt[foot] = 0.0; npush = max(npush, int((np.linalg.norm(dlt, axis=1) > 0.05).sum()))
            t0 = blend(np.zeros_like(v), o[1], o[2], M)
            Rv = np.stack([blend(np.tile(e, (nv, 1)), o[1], o[2], M) - t0 for e in np.eye(3)], 2)
            D.append(np.linalg.solve(Rv, dlt[:, :, None])[:, :, 0])
        D = np.array(D); keep = np.abs(D).max((0, 2)) > 0.02
        if not keep.any():
            continue
        while len(cblob) % 4:
            cblob += b"\0"
        off = len(cblob)
        cblob += Q.cor_chunk(np.where(keep)[0], np.arange(len(c["gx"])), D[:, keep, :], c.get("unit", 0.01), off)
        c["ent"].append([i, int(keep.sum()), off, int(len(c["gx"])), int(keep.sum())])
        report[sid]["pushout"] = dict(entry=eid, vertices=int(keep.sum()), max_mm=round(float(np.abs(D).max()), 2), slack_bow_max_mm=round(bowmax, 1))
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(cblob), 9)).decode("ascii")
    Path(rig_path).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--json"); ap.add_argument("--itb-fade", type=float, default=ITB_FADE)
    ap.add_argument("--no-push", action="store_true", help="skip the push-out correctives (diagnosis)")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.json, a.itb_fade, not a.no_push)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
