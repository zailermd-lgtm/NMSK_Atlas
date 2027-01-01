#!/usr/bin/env python3
"""Q545: tendon masks for the muscles Z-Anatomy did not paint, from published extents (data/anatomy/tendon_rules_q545.json).

rule-based: the extent is a published length or landmark, laid on the page mesh by the mesh's own shape. How a vertex gets its place:
u = d_origin / (d_origin + d_insertion), with d the shortest path over the mesh's own edges from each end; the centre line is the mean
position per step of u, and s is the length along it. `tendon_mm` paints the last mm before the insertion end, `belly_mm` everything
beyond that length from the origin end, `between` a middle part, `landmark` a line or neighbour named by the source, `whole` all of it.
The right side is computed and carried to the left by mirroring, so the two sides agree. Every muscle that has neither a source painting
nor a rule must be in the table's `red` or `unpainted` list, or the build stops.

    python3 scripts/anatomy/q545/tendon_rules_q545.py --build base_m=DIR base_f=DIR   # writes data/anatomy/tendon_mask_q545.json
scripts/anatomy/q531/tendon_mask_q531.py --inject puts both masks, and the note shown on the card, into the page.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q531"))
import tendon_mask_q531 as T  # noqa: E402

RULES = REPO / "data/anatomy/tendon_rules_q545.json"
OUT = REPO / "data/anatomy/tendon_mask_q545.json"
MIR = np.array([-1.0, 1.0, 1.0])
STEPS = 40


def base(i):
    return i[:-2] if i[-2:] in ("_l", "_r") else i


class Page:
    def __init__(self, d):
        man, self.buf = T.page(Path(d))
        self.m = {x["id"]: x for x in man}

    def V(self, i):
        m = self.m[i]
        q = np.frombuffer(self.buf, "<u2", m["vc"] * 3, m["vo"]).reshape(-1, 3)
        return np.array(m["min"]) + q / 65535.0 * np.array(m["span"])

    def F(self, i):
        m = self.m[i]
        return np.frombuffer(self.buf, "<u2", m["ic"] * 3, m["io"]).reshape(-1, 3).astype(int)


def graph(P, F):
    """edge graph of the mesh: coincident vertices welded, loose pieces joined at their closest pair"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    _, inv = np.unique(np.round(P, 2), axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    W = np.zeros((n, 3)); W[inv] = P
    e = np.vstack([inv[F[:, [0, 1]]], inv[F[:, [1, 2]]], inv[F[:, [2, 0]]]])
    e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], axis=1), axis=0)
    while True:
        w = np.maximum(np.linalg.norm(W[e[:, 0]] - W[e[:, 1]], axis=1), 1e-6)
        A = coo_matrix((w, (e[:, 0], e[:, 1])), (n, n)).tocsr()
        k, lab = connected_components(A, False)
        if k == 1:
            return A, W, inv
        a = np.flatnonzero(lab == 0); b = np.flatnonzero(lab != 0)
        d, j = cKDTree(W[b]).query(W[a]); q = int(d.argmin())
        e = np.vstack([e, [a[q], b[j[q]]]])


def ends(pg, W, rule, side):
    """vertices of the insertion / origin end: the outermost 2 % (at least 3) along each named direction, or nearest to / farthest from a neighbour"""
    from scipy.spatial import cKDTree
    n = max(3, int(round(len(W) * 0.02)))
    out = []
    for r in (rule["ins"], rule["org"]):
        if isinstance(r, dict):
            (how, nb), = r.items()
            d = cKDTree(pg.V(f"{nb}_{side}")).query(W)[0]
            vs = [-d if how == "near" else d]
        else:
            vs = [W @ v for v in np.atleast_2d(np.array(r, float))]
        out.append(np.unique(np.concatenate([np.argsort(-v)[:n] for v in vs])))
    return out


def along(pg, i, rule, side):
    """s (mm from the origin end) per vertex and the centre line's length"""
    from scipy.sparse.csgraph import dijkstra
    P = pg.V(i)
    A, W, inv = graph(P, pg.F(i))
    ins, org = ends(pg, W, rule, side)
    di = dijkstra(A, False, ins, min_only=True); do = dijkstra(A, False, org, min_only=True)
    u = do / np.maximum(do + di, 1e-9)
    c = np.linspace(0, 1, STEPS + 1)
    line = np.array([(W * k[:, None]).sum(0) / k.sum() for k in (np.exp(-0.5 * ((u - x) / 0.025) ** 2) + 1e-12 for x in c)])
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.interp(u, c, s)[inv], float(s[-1]), P


def outer_edge(pg, side, y):
    """x of the outer border of the rectus abdominis at height y (mean of the outermost 3 vertices within 12 mm, held at both ends)"""
    R = pg.V(f"rectus_abdominis_{side}"); sg = 1 if side == "r" else -1
    ys = np.arange(R[:, 1].min() + 6, R[:, 1].max() - 6, 6.0)
    xs = np.array([np.sort((R[np.abs(R[:, 1] - t) < 12][:, 0]) * sg)[-3:].mean() for t in ys])
    return np.interp(y, ys, xs)


def landmark(pg, rule, side, P, i):
    sg = 1 if side == "r" else -1
    x, y, z = P[:, 0] * sg, P[:, 1], P[:, 2]
    if rule == "trochlea":
        s, L, _ = along(pg, i, TAB["rules"]["superior_oblique"], side)
        from scipy.spatial import cKDTree
        d = cKDTree(pg.V(f"zan_trochlea_of_superior_oblique_muscle_{side}")).query(P)[0]
        s0 = float(np.median(s[d <= d.min() + 1.0]))
        return s >= s0, {"length_mm": round(L, 1), "tendon_mm": round(L - s0, 1)}
    inner = x <= outer_edge(pg, side, y)
    if rule == "internal_oblique":
        return inner, {}
    if rule == "external_oblique":
        C = pg.V(f"zan_costal_cartilage_of_ninth_rib_{side}"); c = C[C[:, 2].argmax()]      # its prominence = its foremost point
        H = pg.V(f"hip_bone_{side}"); top = H[H[:, 1] > np.percentile(H[:, 1], 50)]; a = top[top[:, 2].argmax()]      # anterior superior iliac spine
        t = (y - a[1]) / (c[1] - a[1])
        front = x <= sg * (a[0] + t * (c[0] - a[0]))
        return np.where(y > c[1], inner, front) & (z > min(a[2], c[2]) - 40), {"ninth_cartilage": np.round(c, 1).tolist(), "asis": np.round(a, 1).tolist()}
    raise SystemExit(f"unknown landmark rule {rule}")


def mask(pg, i, r, side):
    P = pg.V(i)
    k = r["kind"]
    if k == "whole":
        return np.ones(len(P), bool), {}
    if k == "landmark":
        return landmark(pg, r["rule"], side, P, i)
    s, L, _ = along(pg, i, r, side)
    a, b = {"tendon_mm": (L - r.get("mm", 0), L), "belly_mm": (r.get("mm", 0), L), "between": (r.get("a", 0) * L, r.get("b", 1) * L)}[k]
    return (s >= a - 1e-6) & (s <= b + 1e-6), {"length_mm": round(L, 1), "tendon_mm": round(b - a, 1)}


def b64(w):
    return [len(w), base64.b64encode(np.packbits(w.astype(bool), bitorder="little").tobytes()).decode()]


def mirrored(pg, tab):
    """left masks of the source-painted pairs taken from the right side: the meshes are mirror images, the Q531 alignment ran per side"""
    from scipy.spatial import cKDTree
    out = {}
    for i, m in tab.items():
        j = base(i) + "_l"
        if not i.endswith("_r") or j not in tab:
            continue
        d, n = cKDTree(pg.V(i) * MIR).query(pg.V(j))
        if np.median(d) > 2.0:
            raise SystemExit(f"{i}: the two sides are not mirror images ({np.median(d):.1f} mm)")
        new = b64(np.unpackbits(np.frombuffer(base64.b64decode(m[1]), np.uint8), bitorder="little")[:m[0]][n])
        if new != tab[j]:
            out[j] = new
    return out


def build(dirs):
    from scipy.spatial import cKDTree
    q531 = json.loads(T.DATA.read_text(encoding="utf-8"))["pages"]
    rules = {**TAB["rules"], **TAB["source_whole"]}
    out = {"schema": "nmsk.tendon_mask.v1", "round": "Q545", "doc": "made by scripts/anatomy/q545/tendon_rules_q545.py from data/anatomy/tendon_rules_q545.json; "
           "pages: id -> [vertex count, base64 bit per vertex (LSB first)], 1 = tendon by rule; mirrored: the left masks of the Q531 source-painted pairs, taken from the right side", "pages": {}, "mirrored": {}, "report": {}}
    for key, d in dirs.items():
        pg = Page(d); tab, rep = {}, {}
        todo = [i for i, m in pg.m.items() if m["sys"] == "muscle" and i not in q531[key]]
        miss = [i for i in todo if base(i) not in rules and base(i) not in TAB["red"] and base(i) not in TAB["unpainted"]]
        if miss:
            raise SystemExit(f"{key}: no decision for {miss}")
        for i in todo:
            b = base(i)
            if b not in rules or i.endswith("_l"):
                continue
            side = "r"
            bits, info = mask(pg, i, rules[b], side)
            pair = [(i, bits)]
            if i.endswith("_r"):
                j = b + "_l"
                pair.append((j, bits[cKDTree(pg.V(i) * MIR).query(pg.V(j))[1]]))
            for n, w in pair:
                if not w.any():
                    raise SystemExit(f"{key} {n}: empty mask")
                tab[n] = b64(w)
                rep[n] = {"fraction": round(float(w.mean()), 3), **info}
        out["pages"][key], out["report"][key], out["mirrored"][key] = tab, rep, mirrored(pg, q531[key])
        print(key, "painted by rule", len(tab), "left red", sum(base(i) in TAB["red"] for i in todo), "unpainted", sum(base(i) in TAB["unpainted"] for i in todo))
    OUT.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")


TAB = json.loads(RULES.read_text(encoding="utf-8"))
if __name__ == "__main__":
    if sys.argv[1:2] != ["--build"]:
        raise SystemExit(__doc__)
    build({a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[2:]})
