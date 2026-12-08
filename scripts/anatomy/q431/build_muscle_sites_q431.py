#!/usr/bin/env python3
"""Q431: WHERE in a muscle an injection goes -- six sites per muscle mesh of a Base page, from the page's own data and meshes.

Owner, 2026-12-08: "in ultrasound mode it should also be possible to define only a MUSCLE for the injection; then ask WHERE in the
muscle [origin, neuromuscular junction (motor endplate zone), belly, musculotendinous junction, tendon, insertion] and recommend up to
3 approaches". The needle tool (clinical/needle_tool.js, block Q431) reads this table; nothing here is drawn or invented: a site that
cannot be located from the data below is written with its reason and the page greys it.

Sources, per site (every point in REST coordinates of the page, the frame of its meshes and of parts_data.json):
  origin / insertion  the page's own parts_data.json (Q219/Q220/Q323 attachment data, data/anatomy/structure_parts.json placed on
                      this body): every PLACED origin_part / insertion_point of the mesh's structure on the mesh's side, with its
                      rule, error bound and source class as the sidecar gives them; unplaced parts keep the sidecar's own reason.
  nmj                 the documented motor points (clinical_motor_points.json of the page = clinical/data/motor_points.json, the
                      needle tool's own matching rule: structure_id / atlas_id equal to the mesh id, or starting with "<id>_") and the
                      PLACED innervation-zone bands of the page's innervation_q322.json (their dots; Q322 rule-based placement).
  belly               MEASURED: the mesh is cut by planes perpendicular to its principal axis (area-weighted vertex covariance) every
                      `step` mm; the cross-section area of each cut is measured exactly (the oriented section polygon); the belly is
                      the cut with the largest area (3-cut moving average), its point the section's innermost point (the point of the
                      section farthest from the section's boundary, 2-D grid), its thickness = 2 x that distance.
  mtj / tendon        (1) a separate tendon mesh of the page (category "insertion") that touches the muscle mesh (<= 3 mm) AND belongs
                      to it (its id names the muscle, or the muscle's own insertion record names the tendon, or the contact lies in the outer 15 % of the muscle's length with the two
                      principal axes within 30 deg -- touching alone is not belonging in a crowded region): tendon =
                      that mesh's innermost point at its mid cut; MTJ = the centroid of the muscle's vertices within 3 mm of it, moved
                      to the innermost point of the muscle's cut there. (2) a placed muscle_tendon_junction part of parts_data.json.
                      (3) OUR CONVENTION on the mesh profile (the viewing meshes do not separate tendon tissue from muscle): walking
                      from the belly to an end, the MTJ is the first cut whose equivalent diameter falls below MTJ_FRAC of the belly's
                      and stays below it to that end for at least TENDON_MIN_MM with a median equivalent diameter of at least
                      TENDON_MIN_D_MM; the tendon point is the innermost point of the cut in the middle of that thin segment.
                      A mesh with length / width < ELONG_MIN (3) gets no profile-based MTJ / tendon (one axis does not describe it).
An end is named by the placed attachments when the mesh has them (the end nearer an origin point = origin side), else by height.

    python3 scripts/anatomy/q431/build_muscle_sites_q431.py base_m <Base M page dir> base_f <Base F page dir>
        -> clinical/data/muscle_sites_q431.json (private; one file, keyed by the needle tool's viewer key like motor_points.json)
    python3 scripts/anatomy/q431/build_muscle_sites_q431.py --check <page dir>     every mesh id of the table exists on the page
The regen (scripts/regen_template_only.py) copies the committed file to the Base pages as clinical_muscle_sites.json (no recompute).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
for p in ("scripts", "scripts/anatomy/q220", ""):
    sys.path.insert(0, str(REPO / p))
import build_parts_sidecar as sc  # noqa: E402

OUT = REPO / "clinical/data/muscle_sites_q431.json"
PAGES = ("base_m", "base_f")
MTJ_FRAC = 0.5          # convention: the MTJ is where the equivalent diameter falls below half the belly's ...
TENDON_MIN_MM = 15.0    # ... and stays below it for at least 15 mm to the end
TENDON_MIN_D_MM = 2.0   # ... with a median equivalent diameter of at least 2 mm (a thin cap tapering to nothing is not a tendon)
ELONG_MIN = 3.0         # convention: no profile-based MTJ / tendon on a mesh shorter than 3 x its width (a flat / fan muscle tapers without a tendon)
TOUCH_MM = 3.0          # a separate tendon mesh "belongs" to a muscle mesh it touches within 3 mm
LICENCE = ("PRIVATE -- owner's clinical layer (see clinical/LICENSE_PRIVATE.md). Not CC BY-SA, not for redistribution. "
           "Holds measurements about the anatomy model and references to the page's own sourced data, not the model.")
ONLY = __import__("os").environ.get("Q431_ONLY")
SITES = ("origin", "nmj", "belly", "mtj", "tendon", "insertion")


def r1(v):
    return [round(float(x), 1) for x in v]


def merge(pieces):
    Vs, Fs, n = [], [], 0
    for V, F in pieces:
        Vs.append(V); Fs.append(F + n); n += len(V)
    return np.vstack(Vs), np.vstack(Fs)


def axis_of(V, F):
    """principal axis from the area-weighted triangle centroids (a decimated mesh has uneven vertex density)"""
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    w = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1) + 1e-12
    c = (A + B + C) / 3
    m = (c * w[:, None]).sum(0) / w.sum()
    d = c - m
    C3 = (d * w[:, None]).T @ d / w.sum()
    ev, vec = np.linalg.eigh(C3)
    o = np.argsort(ev)[::-1]
    return m, vec[:, o].T, np.sqrt(np.maximum(ev[o], 0))


def section(V, F, n, t):
    """the cut of the mesh by the plane x.n = t: oriented segments (a, b) and the signed area"""
    d = V @ n - t
    s = d[F]
    pos = s > 0
    k = pos.sum(1)
    sel = (k == 1) | (k == 2)
    if not sel.any():
        return None
    Fi, si = F[sel], s[sel]
    P = V[Fi]                                            # (m, 3, 3)
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    Q, CR = [], []
    for e0, e1 in ((0, 1), (1, 2), (2, 0)):
        a, b = si[:, e0], si[:, e1]
        cr = (a > 0) != (b > 0)
        u = np.where(cr, a / np.where(cr, a - b, 1), 0)
        Q.append(P[:, e0] + (P[:, e1] - P[:, e0]) * u[:, None]); CR.append(cr)
    Q, CR = np.stack(Q, 1), np.stack(CR, 1)              # (m, 3 edges, 3), (m, 3)
    ok = CR.sum(1) == 2
    if not ok.any():
        return None
    Q, CR, fn = Q[ok], CR[ok], fn[ok]
    idx = np.argsort(~CR, axis=1, kind="stable")[:, :2]
    pts = Q[np.arange(len(Q))[:, None], idx]             # (m, 2, 3)
    tan = np.cross(n, fn)                                # boundary tangent of a CCW loop seen from +n for an outward face normal
    flip = ((pts[:, 1] - pts[:, 0]) * tan).sum(1) < 0
    pts[flip] = pts[flip][:, ::-1]
    area = 0.5 * (np.cross(pts[:, 0], pts[:, 1]) @ n).sum()
    return pts, abs(area)


def innermost(pts, n, e2, e3, t):
    """the point of a section farthest from its boundary (2-D grid, parity inside test); (point, distance)"""
    a2 = np.stack([pts[:, :, :] @ e2, pts[:, :, :] @ e3], -1)   # (m, 2, 2)
    lo, hi = a2.reshape(-1, 2).min(0), a2.reshape(-1, 2).max(0)
    ext = (hi - lo).max()
    if not ext > 0:
        return None, 0.0
    h = max(ext / 48.0, 0.25)
    gx, gy = np.meshgrid(np.arange(lo[0] + h / 2, hi[0], h), np.arange(lo[1] + h / 2, hi[1], h))
    G = np.stack([gx.ravel(), gy.ravel()], 1)
    A, B = a2[:, 0], a2[:, 1]
    # parity: horizontal ray to +x
    ya, yb = A[:, 1][None, :], B[:, 1][None, :]
    gyv = G[:, 1][:, None]
    cr = (ya > gyv) != (yb > gyv)
    xint = A[:, 0][None, :] + (gyv - ya) * (B[:, 0] - A[:, 0])[None, :] / np.where(yb - ya == 0, 1e-12, yb - ya)
    inside = ((cr & (xint > G[:, 0][:, None])).sum(1) % 2) == 1
    if not inside.any():
        return None, 0.0
    Gi = G[inside]
    AB = B - A
    L2 = (AB * AB).sum(1) + 1e-12
    best_d, best = -1.0, None
    for c0 in range(0, len(Gi), 2048):
        g = Gi[c0:c0 + 2048]
        w = ((g[:, None, :] - A[None]) * AB[None]).sum(2) / L2[None]
        w = np.clip(w, 0, 1)
        q = A[None] + w[:, :, None] * AB[None]
        dd = np.sqrt(((g[:, None, :] - q) ** 2).sum(2)).min(1)
        j = int(dd.argmax())
        if dd[j] > best_d:
            best_d, best = float(dd[j]), g[j]
    p = n * t + e2 * best[0] + e3 * best[1]
    return p, best_d


def profile(V, F):
    c, E, sd = axis_of(V, F)
    n, e2, e3 = E
    proj = V @ n
    lo, hi = float(proj.min()), float(proj.max())
    L = hi - lo
    w2 = V @ e2
    wid = float(w2.max() - w2.min())
    step = max(1.5, L / 120.0)
    ts = np.arange(lo + step / 2, hi, step)
    areas, secs = [], []
    for t in ts:
        r = section(V, F, n, t)
        secs.append(r[0] if r else None)
        areas.append(r[1] if r else 0.0)
    A = np.array(areas)
    As = np.convolve(A, np.ones(3) / 3, mode="same") if len(A) >= 3 else A
    return {"n": n, "e2": e2, "e3": e3, "lo": lo, "hi": hi, "L": L, "wid": wid, "step": step, "ts": ts, "A": A, "As": As, "secs": secs}


def point_at(pr, k):
    s = pr["secs"][k]
    if s is None:
        return None, 0.0
    return innermost(s, pr["n"], pr["e2"], pr["e3"], pr["ts"][k])


def nearest_ok(pr, k):
    """k itself or the nearest cut with a section"""
    for dk in range(0, len(pr["ts"])):
        for kk in (k - dk, k + dk):
            if 0 <= kk < len(pr["ts"]) and pr["secs"][kk] is not None:
                return kk
    return None


def side_of(mid):
    m = re.search(r"_(l|r)(_zfill\d+s?)?$", mid)
    return m.group(1) if m else "m"


def load_parts(d: Path):
    P = json.loads((d / "parts_data.json").read_text())
    parts = P["parts"]
    placed: dict = {}
    for x in P["placed"]:
        placed.setdefault((x["p"], x["s"]), []).append(x)
    return P, parts, placed


def attach(P, parts, placed, mid, sd, ty):
    mp = P["mesh_parts"].get(mid)
    if not mp:
        return [], "no attachment record for this mesh in the atlas attachment data (structure_parts.json / parts_data.json)"
    pts, why = [], []
    for pi in mp["p"]:
        pt = parts[pi]
        if pt["ty"] != ty:
            continue
        got = [x for x in placed.get((pi, sd), []) if not x.get("car") or mid in x["car"] or len(x["car"]) == 0] or placed.get((pi, sd), [])
        if got:
            for x in got:
                pts.append({"p": r1(x["xyz"]), "lab": pt["n"], "part": pt["id"], "src": "parts_data.json placed (" + (x.get("rule") or x.get("c") or "") + ")",
                            "eb": x.get("e"), "cls": x.get("c")})
        else:
            why.append(pt["n"] + ": " + str(P["text_only"].get(pt["id"]) or P["partial"].get(pt["id"]) or "not placed on this body"))
    if pts:
        return pts, None
    if why:
        return [], "the attachment is recorded but not placed on this body: " + " | ".join(why)
    return [], "no " + ("origin" if ty == "origin_part" else "insertion") + " part recorded for this structure in the attachment data"


def build_page(page: str, d: Path, tendon_meshes, risk_viewer):
    html = sorted(p for p in d.glob("atlas_viewer_*.html") if p.suffix == ".html")[0]
    _, rows = sc.load_page(html)
    by: dict = {}
    for mid, sd, cat, V, F in rows:
        by.setdefault(mid, [cat, []])[1].append((V, F))
    P, parts, placed = load_parts(d)
    mpdoc = json.loads((d / "clinical_motor_points.json").read_text())
    mps = [p for p in (mpdoc["viewers"].get(risk_viewer) or {}).get("points", []) if p.get("pos") and len(p["pos"]) == 3]
    inn = json.loads((d / "innervation_q322.json").read_text())
    izby: dict = {}
    for b in inn["bands"]:
        if b.get("st") != "placed" or not b.get("dot"):
            continue
        for sid in inn["muscles"].get(b["m"], {}).get("structures", []):
            if side_of(sid) == b["s"]:
                izby.setdefault(sid, []).append(b)
    tend = {}
    for mid, (cat, pcs) in by.items():
        if cat == "insertion":
            V, F = merge(pcs); tend[mid] = (V, F, cKDTree(V))
    out = {}
    t0 = time.time()
    muscles = sorted(m for m, (cat, _) in by.items() if cat == "muscle")
    if ONLY:   # a development filter (environment Q431_ONLY=regex); the committed table is always built without it
        muscles = [m for m in muscles if re.search(ONLY, m)]
    for mid in muscles:
        V, F = merge(by[mid][1])
        sd = side_of(mid)
        e = {"sites": {}}
        S = e["sites"]
        # -- origin / insertion
        for key, ty in (("origin", "origin_part"), ("insertion", "insertion_point")):
            pts, why = attach(P, parts, placed, mid, sd, ty)
            S[key] = {"pts": pts} if pts else {"pts": [], "why": why}
        # -- NMJ
        nm = []
        for p in mps:
            sid = p.get("structure_id") or ""
            if sid == mid or p.get("atlas_id") == mid or sid.startswith(mid + "_"):
                nm.append({"p": r1(p["pos"]), "lab": ("innervation zone" if p.get("kind") == "innervation_zone" else "motor point"), "mp": p["id"],
                           "src": ((p.get("source") or {}).get("citation") or "").split(".")[0]})
        for b in izby.get(mid, []):
            iz = (inn["muscles"].get(b["m"], {}).get("iz") or [])
            sk = (iz[b["iz"]].get("src") or [None])[0] if b["iz"] < len(iz) else None
            src = inn["sources"].get(sk) if sk else None
            nm.append({"p": r1(b["dot"]), "lab": "innervation zone band" + (" (" + b["part"].replace("_", " ") + ")" if b.get("part") else ""), "iz": [b["m"], b["iz"]],
                       "src": "Q322 band (rule-based): " + ((src or {}).get("label") or inn["primary"]["label"])})
        ded = []
        for x in nm:   # the motor-point file and the Q322 bands can give the same zone twice: one point within 3 mm is kept (the first)
            if all(np.linalg.norm(np.array(x["p"]) - np.array(y["p"])) > 3.0 for y in ded):
                ded.append(x)
        nm = ded
        S["nmj"] = {"pts": nm} if nm else {"pts": [], "why": "no documented motor point or innervation-zone band for this muscle in the page's motor-point data (clinical_motor_points.json) or innervation data (innervation_q322.json)"}
        # -- profile
        pr = profile(V, F)
        e["len"] = round(pr["L"], 1); e["wid"] = round(pr["wid"], 1); e["ax"] = r1(pr["n"] * 1000 / 1000.0)
        As = pr["As"]
        if not len(As) or As.max() <= 0:
            for k in ("belly", "mtj", "tendon"):
                S[k] = {"pts": [], "why": "the mesh gave no closed cross-section along its principal axis"}
            out[mid] = e
            continue
        kb = int(As.argmax())
        kb2 = nearest_ok(pr, kb)
        bp, bd = point_at(pr, kb2) if kb2 is not None else (None, 0)
        Amax = float(As[kb])
        dmax = 2 * np.sqrt(Amax / np.pi)
        if bp is not None:
            S["belly"] = {"pts": [{"p": r1(bp), "lab": "thickest cross-section", "src": "measured", "thk": round(2 * bd, 1), "deq": round(dmax, 1),
                                   "at": round(float((pr["ts"][kb2] - pr["lo"]) / max(pr["L"], 1e-6)), 3)}]}
        else:
            S["belly"] = {"pts": [], "why": "no inside point found in the largest cross-section"}
        # end names: by the placed attachments, else by height
        ends = {}
        for sg, tE in ((-1, pr["lo"]), (1, pr["hi"])):
            ends[sg] = tE
        oP = [np.array(x["p"]) for x in S["origin"]["pts"]]
        iP = [np.array(x["p"]) for x in S["insertion"]["pts"]]
        cent = V.mean(0)

        def end_name(sg):   # the end nearer the placed origin points is the origin side (the other end the insertion side); none placed: by height
            pe = cent + pr["n"] * ((pr["lo"] if sg < 0 else pr["hi"]) - cent @ pr["n"])
            pf = cent + pr["n"] * ((pr["hi"] if sg < 0 else pr["lo"]) - cent @ pr["n"])
            if oP or iP:
                dmin = lambda x, Q: min((float(np.linalg.norm(x - q)) for q in Q), default=0.0)
                here = dmin(pe, oP) + dmin(pf, iP)
                there = dmin(pf, oP) + dmin(pe, iP)
                return "origin" if here < there else "insertion"
            return "upper" if pr["n"][1] * sg > 0 else "lower"
        mt, td, whyp = [], [], []
        # (1) a separate tendon mesh touching this muscle
        tree = cKDTree(V)
        for tid, (TV, TF, TT) in tend.items():
            if side_of(tid) != sd:
                continue
            dd, _ = TT.query(V, k=1, distance_upper_bound=TOUCH_MM)
            near = np.isfinite(dd)
            if near.sum() < 3:
                continue
            tpr = profile(TV, TF)
            # touching is not belonging (the hyoid region is crowded): the tendon mesh is this muscle's when its id names the muscle,
            # or when the contact lies at an END of the muscle (outer 15 % of its length) and the two principal axes agree within 30 deg
            stem = re.sub(r"_(l|r)$", "", mid)
            ax = float((V[near].mean(0) @ pr["n"] - pr["lo"]) / max(pr["L"], 1e-6))
            ang = float(np.degrees(np.arccos(min(1.0, abs(float(tpr["n"] @ pr["n"]))))))
            key = re.sub(r"^zan_|_tendon.*$|_(l|r)$", "", tid)          # e.g. "calcaneal"
            itxt = " ".join((parts[pi]["n"] + " " + parts[pi].get("d", "")).lower() for pi in (P["mesh_parts"].get(mid) or {}).get("p", []) if parts[pi]["ty"] == "insertion_point")
            named = key in itxt or (key == "calcaneal" and "achilles" in itxt)   # the muscle's own insertion record names the tendon (calcaneal = Achilles, TA synonym)
            if not (stem in tid or named or ((ax < 0.15 or ax > 0.85) and ang < 30)):
                continue
            km = nearest_ok(tpr, len(tpr["ts"]) // 2)
            tp, tdd = point_at(tpr, km) if km is not None else (None, 0)
            if tp is not None:
                td.append({"p": r1(tp), "lab": "separate tendon mesh", "mesh": tid, "src": "measured: middle cut of the tendon mesh", "thk": round(2 * tdd, 1)})
            ic = V[near].mean(0)
            kk = nearest_ok(pr, int(np.clip(round((ic @ pr["n"] - pr["lo"]) / pr["step"] - 0.5), 0, len(pr["ts"]) - 1)))
            mp_, _ = point_at(pr, kk) if kk is not None else (None, 0)
            mt.append({"p": r1(mp_ if mp_ is not None else ic), "lab": "junction with the tendon mesh", "mesh": tid,
                       "src": "measured: centroid of the muscle vertices within %g mm of the tendon mesh, at its innermost point of that cut" % TOUCH_MM})
        # (2) placed MTJ parts
        mpp = P["mesh_parts"].get(mid)
        if mpp:
            for pi in mpp["p"]:
                if parts[pi]["ty"] != "muscle_tendon_junction":
                    continue
                for x in placed.get((pi, sd), []):
                    mt.append({"p": r1(x["xyz"]), "lab": parts[pi]["n"], "part": parts[pi]["id"], "src": "parts_data.json placed (" + (x.get("rule") or "") + ")", "eb": x.get("e")})
        # (3) the profile (our convention)
        elong = pr["L"] / max(pr["wid"], 1e-6)
        if elong < ELONG_MIN:
            whyp.append("the mesh is not elongated (length %.0f mm / width %.0f mm = %.1f < %.1f): one axis does not describe it, no thickness profile" % (pr["L"], pr["wid"], elong, ELONG_MIN))
        else:
            dq = 2 * np.sqrt(np.maximum(As, 0) / np.pi)
            for sg in (-1, 1):
                rng = range(kb, -1, -1) if sg < 0 else range(kb, len(As))
                kt = None
                for k in rng:
                    if dq[k] < MTJ_FRAC * dmax:
                        tail = dq[:k + 1] if sg < 0 else dq[k:]
                        if (tail < MTJ_FRAC * dmax).all():
                            kt = k
                            break
                nm_ = end_name(sg)
                if kt is None:
                    whyp.append("%s end: the thickness stays above %d%% of the belly's to the end" % (nm_, MTJ_FRAC * 100)); continue
                seg = list(range(0, kt + 1)) if sg < 0 else list(range(kt, len(As)))
                Ls = len(seg) * pr["step"]
                med = float(np.median(dq[seg]))
                if Ls < TENDON_MIN_MM or med < TENDON_MIN_D_MM:
                    whyp.append("%s end: the thin end segment is %.0f mm long (median diameter %.1f mm): below the %g mm / %g mm rule, no tendon resolved" % (nm_, Ls, med, TENDON_MIN_MM, TENDON_MIN_D_MM)); continue
                k1 = nearest_ok(pr, kt)
                p1, _ = point_at(pr, k1) if k1 is not None else (None, 0)
                kmid = nearest_ok(pr, seg[len(seg) // 2])
                p2, d2 = point_at(pr, kmid) if kmid is not None else (None, 0)
                lab = {"origin": "origin side", "insertion": "insertion side", "upper": "upper end", "lower": "lower end"}[nm_]
                conv = "our convention: diameter < %d%% of the belly's (%.1f mm) for %.0f mm to the end" % (MTJ_FRAC * 100, dmax, Ls)
                if p1 is not None:
                    mt.append({"p": r1(p1), "lab": lab, "end": nm_, "src": "mesh profile", "conv": conv})
                if p2 is not None:
                    td.append({"p": r1(p2), "lab": lab, "end": nm_, "src": "mesh profile", "conv": conv, "thk": round(2 * d2, 1), "seg": round(Ls, 1)})
        S["mtj"] = {"pts": mt} if mt else {"pts": [], "why": "; ".join(whyp) or "no junction found"}
        S["tendon"] = {"pts": td} if td else {"pts": [], "why": "; ".join(whyp) or "no tendon found"}
        if mt and whyp:
            S["mtj"]["note"] = "; ".join(whyp)
        if td and whyp:
            S["tendon"]["note"] = "; ".join(whyp)
        out[mid] = e
    cov = {k: sum(1 for m in out.values() if m["sites"][k]["pts"]) for k in SITES}
    print(page, len(out), "muscle meshes", cov, "%.0fs" % (time.time() - t0), flush=True)
    return {"page": page, "n": len(out), "coverage": cov, "muscles": out}


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if a[:1] == ["--check"]:
        doc = json.loads(OUT.read_text())
        d = Path(a[1])
        risk = json.loads((d / "clinical_risk.json").read_text())
        v = doc["viewers"].get(risk.get("viewer"))
        _, rows = sc.load_page(sorted(p for p in d.glob("atlas_viewer_*.html") if p.suffix == ".html")[0])
        ids = {r[0] for r in rows}
        miss = [m for m in (v or {}).get("muscles", {}) if m not in ids]
        print("viewer", risk.get("viewer"), "muscles", len((v or {}).get("muscles", {})), "missing on page", len(miss))
        return 1 if (not v or miss) else 0
    if len(a) < 2 or len(a) % 2:
        print(__doc__); return 2
    doc = {"schema": "nmsk.muscle_sites.v1", "round": "Q431", "licence": LICENCE, "generated": dt.date.today().isoformat(),
           "method": {"origin_insertion": "parts_data.json placed origin_part / insertion_point of the mesh's structure and side (Q219/Q220/Q323 attachment data); eb = the sidecar's error bound in mm (max(contact-patch radius, median gap) + 1 mm for the end_snap_bone rule)",
                      "nmj": "clinical_motor_points.json (needle tool matching rule) + placed innervation-zone band dots of innervation_q322.json",
                      "belly": "measured: largest cross-section perpendicular to the principal axis (3-cut moving average), its innermost point",
                      "mtj_tendon": "a touching separate tendon mesh, or a placed MTJ part, or OUR CONVENTION on the mesh profile",
                      "conventions": {"mtj_frac": MTJ_FRAC, "tendon_min_mm": TENDON_MIN_MM, "tendon_min_d_mm": TENDON_MIN_D_MM, "elong_min": ELONG_MIN, "touch_mm": TOUCH_MM},
                      "script": "scripts/anatomy/q431/build_muscle_sites_q431.py"},
           "viewers": {}}
    for k in range(0, len(a), 2):
        page, d = a[k], Path(a[k + 1])
        if page not in PAGES:
            sys.exit("page must be base_m or base_f")
        risk = json.loads((d / "clinical_risk.json").read_text())
        doc["viewers"][risk["viewer"]] = build_page(page, d, None, risk["viewer"])
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, OUT.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
