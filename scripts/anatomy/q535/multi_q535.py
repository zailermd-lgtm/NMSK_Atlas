#!/usr/bin/env python3
"""Q535: several origins / insertions per structure, fascial attachments included -- merged into the Q451 attachments sidecar.

Owner, 2026-12-31 (translated): "Many tissues have several origins and/or several insertions. Check anatomy textbooks and the most recent
papers ... e.g. the multiple insertion points of semimembranosus, the ITB's attachment in several places. Also handle attachments to fascia,
e.g. gluteus medius and gluteus maximus attaching to the ITB. Do this for every relevant tissue."

Source of facts: data/anatomy/attachments_q535.json (curated rows: label, target = a bone or a soft-tissue mesh, placement rule, sources,
status verified / recalled-unverified / contested).  For each curated structure the item's ends become the curated rows, numbered per role
("insertion 3/8"); parts-data rows the curation does not use stay as unnumbered detail rows (`sub`).

Placement (no new geometry: every point is a vertex of a mesh the page already carries):
  part          the row's existing parts-data placement (Q219/Q220/Q323 rules, error bound as stored)
  mesh_contact  the TARGET mesh's vertex nearest the centre of the patch where the structure's own mesh comes within (closest gap + 4 mm)
                of it; source vertices limited to the proximal / distal 35 % of the structure's height when the row gives a zone;
                error = max(80th-percentile distance of the patch from the point, closest gap) + 1 mm; not placed when the closest gap
                exceeds the row's limit (the card says so)
  bone_contact  the same rule against the named bone's mesh
  none          listed, not drawn
Q540 options of the two contact rules (forearm and hand; none of them is set on a Q535 row, so those rows are unchanged):
  from "=id"    exactly this mesh (side / zan_ prefix ignored) instead of a name fragment
  zf            height fraction of the source zone instead of 0.35 (fascial origins: the upper part of the muscle only)
  comp          one connected piece of the source mesh: the n-th of `of` by decreasing |x| (thumb side first), y or z of its centre
                (interossei, lumbricals, the two heads of a thenar muscle); not placed when the mesh does not fall into `of` pieces
  tz            target vertices limited to the proximal / distal third of the target bone's long axis (a phalanx or metacarpal BASE)
  tr            target vertices limited to a published stretch of the bone's length, as a fraction from its distal end
Q558 options (leg and foot; not set on a Q535 / Q540 row that Q558 did not rewrite).  The foot lies along z, so height says little there:
  sb / tb       a box of the source / target mesh as fractions of its own bounding box: x 0 = medial .. 1 = lateral, y 0 = sole .. 1 = top,
                z 0 = heel .. 1 = toes (a phalanx or metatarsal BASE is tb z 0-0.35; the medial half of the heel bone is tb x 0-0.5)
  tcomp         one connected piece of the TARGET mesh, as comp (the extensor digitorum longus tendon of one toe)
  sm            the source meshes by name, for a structure whose record carries no mesh of its own (the tendon records) or not this part of it
                (the long plantar ligament in the plantar ligament complex)
Q571 option (trunk):
  sx            "r" / "l": only the source and target vertices on that side of the midline (x = 0; right = x > 0), for structures with one mesh
                for both sides (the crura of the diaphragm on the vertebral bodies, the intertransverse ligaments)
  also (row)    further parts-data rows that say the same as this row: not repeated as detail
A structure with a mesh but no item in the page's data is added (`item`: group, name, region, meshes; Q540 lumbricals), and a mesh of
the other side that the item lacks is attached to it (`add_mesh`); a mesh that belongs to another structure is taken out (`drop_mesh`, Q577:
the stylohyoid ligament in the record of the muscle, so that a click on it opens the ligament).
A point on a soft-tissue target carries `tm` (that side's target mesh ids): the viewer projects it onto those meshes, not onto bone.
So does a point on a jaw bone (JAWS), which shares its surface with the tooth roots.

    python3 scripts/anatomy/q535/multi_q535.py --audit <base_m dir> <base_f dir>     per-structure table (markdown) on stdout
Deterministic: same inputs, same bytes.
"""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data" / "anatomy" / "attachments_q535.json"
JAWS = ("mandible", "maxilla_l", "maxilla_r")
BIN_RE = re.compile(r"^window\.__ANATOMY_BIN_FILES__=(.*);$", re.M)
ZONE_FRAC = 0.35
BAND_MM = 4.0
SOFT = {"fascia", "ligament", "tendon", "retinaculum", "aponeurosis", "capsule", "meniscus", "membrane"}


def load_data() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


class Page:
    """The page's meshes, decoded on demand (rest pose, atlas mm)."""

    def __init__(self, d: Path, html: str, man: dict):
        self.d, self.man = d, man
        self.by = {m["id"]: m for m in man["meshes"]}
        self.files = json.loads(BIN_RE.search(html).group(1))
        self._blob = None
        self._v = {}

    def blob(self):
        if self._blob is None:
            self._blob = b"".join(base64.b64decode((self.d / f["path"]).read_text().strip()) for f in self.files)
        return self._blob

    def verts(self, mid):
        if mid not in self._v:
            r = self.by[mid]
            q = np.frombuffer(self.blob(), "<u2", r["vc"] * 3, r["vo"]).reshape(-1, 3).astype(np.float64)
            self._v[mid] = np.asarray(r["min"]) + q / 65535.0 * np.asarray(r["span"])
        return self._v[mid]

    def pieces(self, mid, by):
        """Connected pieces (>= 12 vertices; vertices within 0.02 mm are one) of a mesh, by decreasing |x|, y or z of the centre."""
        V, r = self.verts(mid), self.by[mid]
        t = np.frombuffer(self.blob(), "<u2" if r["vc"] < 65536 else "<u4", r["ic"] * 3, r["io"]).reshape(-1, 3).astype(np.int64)
        e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], cKDTree(V).query_pairs(0.02, output_type="ndarray")])
        k, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V), len(V))), directed=False)
        ax = "xyz".index(by)
        out = [V[lab == c] for c in range(k) if (lab == c).sum() >= 12]
        return sorted(out, key=lambda W: -(abs(W[:, ax].mean()) if ax == 0 else W[:, ax].mean()))

    def resolve(self, names, side):
        """Mesh ids for the given base names on one side: name_s, zan_name_s, then a midline name / zan_name."""
        out = []
        for n in names or []:
            for c in (f"{n}_{side}", f"zan_{n}_{side}", n, f"zan_{n}"):
                if c in self.by and c not in out:
                    out.append(c)
                    break
        return out


def contact(src, tgt, gap_max, excl=None, excl_mm=15.0):
    """Point on the target nearest the centre of the contact patch; (xyz, err, gap, n) or (None, reason)."""
    tree = cKDTree(src)
    d, _ = tree.query(tgt)
    if excl is not None:
        keep = np.linalg.norm(tgt - np.asarray(excl), axis=1) > excl_mm
        tgt, d = tgt[keep], d[keep]
        if not len(tgt):
            return None, "no target surface left away from the other placed end"
    g = float(d.min())
    if g > gap_max:
        return None, f"this body's mesh does not reach the target (closest {g:.0f} mm, limit {gap_max:.0f} mm)"
    patch = tgt[d <= g + BAND_MM]
    c = patch.mean(axis=0)
    p = patch[int(np.argmin(np.linalg.norm(patch - c, axis=1)))]
    r80 = float(np.percentile(np.linalg.norm(patch - p, axis=1), 80)) if len(patch) > 1 else 0.0
    return (p, max(r80, g) + 1.0, g, len(patch)), None


def target_cut(T, pl):
    """The part of a target bone a row names: its proximal / distal third (tz) or a stretch of its length from the distal end (tr)."""
    if pl.get("tz"):
        c = T - T.mean(axis=0)
        u = np.linalg.svd(c, full_matrices=False)[2][0]
        h = c @ (u if u[1] > 0 else -u)
        a, b = h.min(), h.max()
        return T[h >= b - (b - a) / 3] if pl["tz"] == "proximal" else T[h <= a + (b - a) / 3]
    if pl.get("tr"):
        a, b = T[:, 1].min(), T[:, 1].max()
        f = (T[:, 1] - a) / (b - a)
        return T[(f >= pl["tr"][0]) & (f <= pl["tr"][1])]
    return T


def box_cut(V, b):
    """The part of a vertex set inside a box given as fractions of its own bounding box (x counted from the midline outwards)."""
    if not b or not len(V):
        return V
    W = np.column_stack([np.abs(V[:, 0]), V[:, 1], V[:, 2]])
    lo = W.min(axis=0); f = (W - lo) / np.maximum(W.max(axis=0) - lo, 1e-9)
    keep = np.ones(len(V), bool)
    for ax, (a, c) in b.items():
        j = "xyz".index(ax)
        keep &= (f[:, j] >= a) & (f[:, j] <= c)
    return V[keep]


def zone_cut(V, zone, half=None, frac=ZONE_FRAC):
    if half and len(V):   # medial = nearer the midline (x = 0)
        ax = np.abs(V[:, 0]); c = 0.5 * (ax.min() + ax.max())
        V = V[ax <= c] if half == "medial" else V[ax > c]
    if not zone or not len(V):
        return V
    y0, y1 = V[:, 1].min(), V[:, 1].max()
    h = y1 - y0
    return V[V[:, 1] >= y1 - frac * h] if zone == "proximal" else V[V[:, 1] <= y0 + frac * h]


def apply(doc: dict, d: Path, html: str, man: dict, refs_all: dict) -> dict:
    """Rewrite the curated items of a built Q451 sidecar document in place; returns a small summary."""
    Q = load_data()
    pg = Page(d, html, man)
    items = {it["k"]: it for it in doc["items"]}
    summ = {"structures": 0, "rows": 0, "placed": 0, "soft_placed": 0, "failed": []}
    for k, spec in Q["structures"].items():
        it = items.get(k)
        if not it and spec.get("item"):
            q = spec["item"]
            it = {"k": k, "g": q["g"], "n": q["n"], "rg": q["rg"], "m": {}, "ends": []}
            for s in ("l", "r"):
                ids = [m for m in pg.resolve(q["mesh"], s) if m.endswith("_" + s)]
                if ids:
                    it["m"][s] = ids
            if not it["m"] and pg.resolve(q["mesh"], "m"):   # Q571: one midline mesh (the ligamenta flava)
                it["m"]["m"] = pg.resolve(q["mesh"], "m")
            doc["items"].append(it)
            doc["items"].sort(key=lambda x: (["mus", "ten", "lig", "fas"].index(x["g"]), x["n"].lower()))
        for s, names in ((spec.get("add_mesh") or {}).items() if it else ()):
            if not it["m"].get(s):
                it["m"][s] = [m for m in pg.resolve(names, s) if m.endswith("_" + s)]
        for s in (it["m"] if it and spec.get("drop_mesh") else ()):
            it["m"][s] = [m for m in it["m"][s] if re.sub(r"^zan_|_[lr]$", "", m) not in spec["drop_mesh"]]
        if not it:
            summ["failed"].append(f"{k}: no such item on this page")
            continue
        summ["structures"] += 1
        old = {e.get("pid"): e for e in it["ends"] if e.get("pid")}
        used = set()
        rows = spec["rows"]
        nrole = {r: sum(1 for x in rows if x["r"] == r) for r in ("o", "i")}
        seen = {"o": 0, "i": 0}
        new = []
        for ri, row in enumerate(rows):
            seen[row["r"]] += 1
            base = old.get(row.get("part")) if row.get("part") else None
            if base is not None:
                used.add(row["part"])
            used.update(row.get("also") or ())
            tg = row.get("tg") or {"k": "bone"}
            st = row["st"]
            if st == "verified" and not any(x.split(":")[0] in Q["sources"] for x in row.get("src", [])) and base is not None and base.get("u"):
                st = "recalled-unverified"   # resting only on an earlier round's source that round left unverified
            e = {"r": row["r"], "n": seen[row["r"]], "of": nrole[row["r"]], "lab": row["lab"], "q535": 1,
                 "tk": tg["k"], "st": st, "src": [s for s in row.get("src", [])], "u": 1 if st == "recalled-unverified" else 0,
                 "bone": (tg.get("bone") or [None])[0] if tg["k"] == "bone" else None, "lm": row["lab"], "t": row["lab"], "pts": {}}
            if base is not None:
                e["pid"] = base["pid"]
                if e["bone"] is None and tg["k"] == "bone":
                    e["bone"] = base.get("bone")
                if tg["k"] == "bone" and base.get("bone"):
                    e["bone"] = base["bone"]
            if tg.get("grp"):   # Q540: the bone group the panel lists by, and the exact bone for the tag
                e["bone"], e["tn"] = tg["grp"], tg["tn"]
            if tg.get("mesh"):
                e["tg"] = tg["mesh"][0]
            if row.get("var"):
                e["var"] = 1
            if row.get("note"):
                e["note"] = row["note"]
            if st == "contested":
                e["ct"] = 1
            if tg["k"] in ("ligament", "fascia") and it["g"] in ("lig", "fas"):
                e["conv"] = 1
            pl = row.get("pl") or {"rule": "none"}
            rule = pl["rule"]
            if rule == "part":
                if base is not None and base.get("pts"):
                    e["pts"] = base["pts"]
                    if base.get("why"):
                        e["why"] = base["why"]
                else:
                    e["why"] = (base or {}).get("why") or "no placed point for this part on this body"
            elif rule in ("mesh_contact", "bone_contact"):
                for s in sorted(it.get("m") or ({"l": 1, "r": 1} if pl.get("sm") else {})):
                    if s not in ("l", "r", "m"):
                        continue
                    sids = pg.resolve(pl["sm"], s) if pl.get("sm") else [m for m in it["m"][s] if m in pg.by and (not pl.get("from") or any(re.sub("^zan_", "", m[:-2]) == f[1:] if f[0] == "=" else f in m for f in pl["from"]))]
                    sids = [m for m in sids if pg.by[m].get("sys") != "joint" or it["g"] in ("lig", "fas") or pl.get("sm")]
                    if not sids:
                        continue
                    tids = pg.resolve(tg.get("mesh") if rule == "mesh_contact" else tg.get("bone"), s)
                    tids = [t for t in tids if t not in sids]
                    if not tids:
                        e.setdefault("why_s", {})[s] = "the target has no mesh on this side of this page"
                        continue
                    cm = pl.get("comp")
                    if cm:
                        W = pg.pieces(sids[0], cm["by"])
                        if len(W) != cm["of"]:
                            e.setdefault("why_s", {})[s] = f"the mesh does not separate into its {cm['of']} parts here"
                            continue
                    S = zone_cut(box_cut(W[cm["n"] - 1] if cm else np.vstack([pg.verts(m) for m in sids]), pl.get("sb")), pl.get("zone"), pl.get("half"), pl.get("zf", ZONE_FRAC))
                    tc = pl.get("tcomp")
                    if tc:
                        X = pg.pieces(tids[0], tc["by"])
                        if len(X) != tc["of"]:
                            e.setdefault("why_s", {})[s] = f"the target mesh does not separate into its {tc['of']} parts here"
                            continue
                    T = box_cut(target_cut(X[tc["n"] - 1] if tc else np.vstack([pg.verts(t) for t in tids]), pl), pl.get("tb"))
                    ex = None
                    x = pl.get("excl")
                    if x and x.startswith("row:"):
                        ex = (new[int(x[4:])]["pts"].get(s) or {}).get("xyz") if int(x[4:]) < len(new) else None
                    elif x:
                        ex = ((old.get(x) or {}).get("pts", {}).get(s) or {}).get("xyz")
                    if pl.get("sx"):
                        g = 1 if pl["sx"] == "r" else -1
                        S, T = S[S[:, 0] * g > 0], T[T[:, 0] * g > 0]
                    res, why = contact(S, T, float(pl.get("gap", 12)), ex)
                    if res is None:
                        e.setdefault("why_s", {})[s] = why
                        continue
                    p, err, g, n = res
                    pt = {"xyz": [round(float(v), 2) for v in p], "e": round(err, 1), "c": "rule_based", "rule": rule, "gap": round(g, 1), "np": n,
                          "eb": f"Q535 {rule}: {n} target vertices in the contact patch, closest gap {g:.1f} mm"}
                    if tg["k"] in SOFT or rule == "mesh_contact" or all(pg.by[t].get("sys") == "cartilage" or t in JAWS for t in tids):
                        pt["tm"] = tids   # Q571: also a costal cartilage, which the viewer does not count among the bones (the marker would jump to the nearest rib);
                        # Q577: also a jaw bone: a tooth root shares its surface (0.01 mm), and the marker would land on the tooth
                    e["pts"][s] = pt
                if not e["pts"]:
                    ws = e.get("why_s") or {}
                    e["why"] = "; ".join(sorted(set(ws.values()))) or "no mesh of this structure to measure from"
            else:
                e["why"] = row.get("note") or "listed, not drawn (no separate geometry on this page)"
            if e["pts"]:
                summ["placed"] += 1
                summ["soft_placed"] += (tg["k"] in SOFT or rule == "mesh_contact") and any("tm" in p for p in e["pts"].values())
            summ["rows"] += 1
            new.append(e)
        for e in it["ends"]:   # rows of the record the curation does not use: kept as unnumbered detail
            if e.get("pid") and e["pid"] not in used:
                e = dict(e)
                e["sub"] = 1
                new.append(e)
        it["ends"] = new
        it["q535"] = {"n_o": nrole["o"], "n_i": nrole["i"], "note": spec.get("note")}
    # every other structure with more than one origin (or insertion) in the page's data: numbered too, in the record's order
    for it in doc["items"]:
        if it.get("q535"):
            continue
        for r in ("o", "i"):
            L = [e for e in it["ends"] if e["r"] == r and not e.get("sub")]
            if len(L) > 1:
                for n, e in enumerate(L, 1):
                    e["n"], e["of"] = n, len(L)
    # the sources: this round's references next to the parts-data ones; page refs "mannan14:240" resolve to the book + page
    used_src = sorted({s for it in doc["items"] for e in it["ends"] for s in e.get("src") or []})
    for s in used_src:
        key, _, page = s.partition(":")
        r = Q["sources"].get(key) or refs_all.get(key)
        if r and s not in doc["refs"]:
            rr = dict(r)
            if page:
                rr["t"] = r["t"].split(" (owner")[0] + f", p. {page}"
            doc["refs"][s] = rr
    doc["q535"] = {"schema": Q["schema"], "status": Q["status"], "rules": Q["rules"], "summary": summ}
    return summ


def audit(pairs) -> str:
    sys.path.insert(0, str(REPO / "scripts" / "anatomy" / "q451"))
    import build_sidecar_q451 as B   # noqa: E402
    rows = ["| page | structure | group | curated | origins | insertions | placed rows | on soft tissue | contested | recalled-unverified | detail rows |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for page, dd in pairs:
        doc = B.build(page, Path(dd))
        for it in doc["items"]:
            E = [e for e in it["ends"] if not e.get("sub")]
            o = sum(1 for e in E if e["r"] == "o"); i = sum(1 for e in E if e["r"] == "i")
            if not it.get("q535") and o <= 1 and i <= 1:
                continue
            rows.append(f"| {page} | {it['k']} | {it['g']} | {'yes' if it.get('q535') else 'no'} | {o} | {i} | {sum(1 for e in E if e.get('pts'))} | "
                        f"{sum(1 for e in E if any('tm' in p for p in (e.get('pts') or {}).values()))} | {sum(1 for e in E if e.get('ct'))} | "
                        f"{sum(1 for e in E if e.get('st') == 'recalled-unverified' or (not e.get('st') and e.get('u')))} | {sum(1 for e in it['ends'] if e.get('sub'))} |")
    return "\n".join(rows)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--audit" and len(a) == 3:
        print(audit([("base_m", a[1]), ("base_f", a[2])]))
    else:
        raise SystemExit(__doc__)
