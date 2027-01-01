#!/usr/bin/env python3
"""Q531: which vertices of the muscle meshes are tendon / aponeurosis, so the Base pages draw them white.

Source of truth: Z-Anatomy's own painting. Its MuscularSystem100.fbx gives every polygon a material, one of them "Tendon"
(github.com/LluisV/Z-Anatomy, commit 6c7f9016, CC BY-SA 4.0; the file is NOT committed). The page meshes are those meshes
registered / resampled to each body, so the label is carried per structure: the FBX surface is aligned to the page mesh
(axis permutation + scale, then affine ICP) and each page vertex takes the label of the nearest sampled surface point.
A structure whose alignment is poor, or with no FBX counterpart, is left unpainted and reported.

    python3 scripts/anatomy/q531/tendon_mask_q531.py --build FBX base_m=DIR base_f=DIR   # writes data/anatomy/tendon_mask_q531.json
    python3 scripts/anatomy/q531/tendon_mask_q531.py --inject DIR...                     # block nmsk-tendons into each page html
"""
from __future__ import annotations

import base64
import collections
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data/anatomy/tendon_mask_q531.json"
DATA545 = REPO / "data/anatomy/tendon_mask_q545.json"      # Q545: masks by rule, for muscles the source did not paint
RULES545 = REPO / "data/anatomy/tendon_rules_q545.json"
BEGIN, END = "<!-- NMSK-TENDONS begin -->", "<!-- NMSK-TENDONS end -->"
MAN_RE = re.compile(r"^window\.__ANATOMY_MANIFEST__=(.*);$", re.M)
FILES_RE = re.compile(r"^window\.__ANATOMY_BIN_FILES__=(.*);$", re.M)
MAX_MEDIAN_MM = 4.5      # alignment accepted up to this median surface distance (our convention)
SAMPLES = 30000


def parse_fbx(path):
    d = Path(path).read_bytes()
    big = struct.unpack_from("<I", d, 23)[0] >= 7500

    def rec(p):
        if big:
            end, n, _ = struct.unpack_from("<QQQ", d, p); p += 24
        else:
            end, n, _ = struct.unpack_from("<III", d, p); p += 12
        nl = d[p]; p += 1
        name = d[p:p + nl].decode(); p += nl
        if end == 0:
            return None, p
        props = []
        for _i in range(n):
            t = chr(d[p]); p += 1
            if t in "YCIFDL":
                f = "<" + {"Y": "h", "C": "?", "I": "i", "F": "f", "D": "d", "L": "q"}[t]
                props.append(struct.unpack_from(f, d, p)[0]); p += struct.calcsize(f)
            elif t in "fdlib":
                _ln, enc, cl = struct.unpack_from("<III", d, p); p += 12
                raw = d[p:p + cl]; p += cl
                if enc:
                    raw = zlib.decompress(raw)
                props.append(np.frombuffer(raw, {"f": "<f4", "d": "<f8", "l": "<i8", "i": "<i4", "b": "?"}[t]))
            else:
                ln = struct.unpack_from("<I", d, p)[0]; p += 4
                v = d[p:p + ln]; p += ln
                props.append(v.decode("utf8", "replace") if t == "S" else v)
        kids = []
        while p < end:
            k, p = rec(p)
            if k is None:
                break
            kids.append(k)
        return (name, props, kids), end

    p, top = 27, {}
    while p < len(d) - 200:
        r, p = rec(p)
        if r is None:
            break
        top[r[0]] = r
    return top


def local_matrix(kids):
    v = {"Lcl Translation": (0, 0, 0), "Lcl Rotation": (0, 0, 0), "Lcl Scaling": (1, 1, 1), "PreRotation": (0, 0, 0),
         "GeometricTranslation": (0, 0, 0), "GeometricRotation": (0, 0, 0), "GeometricScaling": (1, 1, 1)}
    for n, _p, k in kids:
        if n == "Properties70":
            for _n, p, _k in k:
                if p[0] in v:
                    v[p[0]] = tuple(p[4:7])

    def rot(e):
        x, y, z = np.radians(e)
        Rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
        Ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
        Rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
        return Rz @ Ry @ Rx

    def mat(t, R, sc):
        m = np.eye(4); m[:3, :3] = R * np.array(sc); m[:3, 3] = t
        return m

    L = mat(v["Lcl Translation"], rot(v["PreRotation"]) @ rot(v["Lcl Rotation"]), v["Lcl Scaling"])
    G = mat(v["GeometricTranslation"], rot(v["GeometricRotation"]), v["GeometricScaling"])
    return L, G


def fbx_meshes(path):
    """name (side suffix kept) -> (vertices, triangles, tendon flag per triangle)"""
    top = parse_fbx(path)
    models, geos, mats, loc, parent = {}, {}, {}, {}, {}
    for n, p, k in top["Objects"][2]:
        nm = p[1].split("\x00")[0] if len(p) > 1 and isinstance(p[1], str) else ""
        if n == "Model":
            models[p[0]] = nm
            loc[p[0]] = local_matrix(k)
        elif n == "Geometry":
            geos[p[0]] = k
        elif n == "Material":
            mats[p[0]] = nm
    mg, mm = collections.defaultdict(list), collections.defaultdict(list)
    for _n, p, _k in top["Connections"][2]:
        src, dst = p[1], p[2]
        if src in models and dst in models:
            parent[src] = dst
        elif dst in models:
            if src in geos:
                mg[dst].append(src)
            elif src in mats:
                mm[dst].append(mats[src])
    out = {}
    for mid, nm in models.items():
        for gid in mg[mid]:
            g = {n: (p, kk) for n, p, kk in geos[gid]}
            if "LayerElementMaterial" not in g:
                continue
            V = np.array(g["Vertices"][0][0]).reshape(-1, 3)
            I = np.array(g["PolygonVertexIndex"][0][0])
            le = {n: p for n, p, _kk in g["LayerElementMaterial"][1]}
            M = np.array(le["Materials"][0])
            ends = np.where(I < 0)[0]
            if le["MappingInformationType"][0] == "AllSame":
                M = np.full(len(ends), M[0])
            J = np.where(I < 0, -I - 1, I)
            tris, flag, a = [], [], 0
            names = mm[mid]
            for f, b in enumerate(ends):
                t = M[f] < len(names) and names[M[f]] == "Tendon"
                for k in range(a + 1, b):
                    tris.append((J[a], J[k], J[k + 1])); flag.append(t)
                a = b + 1
            W = loc[mid][0] @ loc[mid][1]
            q = parent.get(mid)
            while q is not None:
                W = loc[q][0] @ W
                q = parent.get(q)
            V = V @ W[:3, :3].T + W[:3, 3]
            out[nm] = (V, np.array(tris), np.array(flag, bool))
    return out


def norm(s):
    s = re.sub(r"\.(l|r|ol|or|el|er)$", "", s.lower().strip())
    s = re.sub(r"\((?:left|right)\)", "", s)
    s = re.sub(r"\bmuscles?\b", "", s)
    return " ".join(s.split())


# page name -> regex over the normalised FBX names, where the two atlases word it differently
ALIAS = {
    "external oblique": r"external abdominal oblique", "internal oblique": r"internal abdominal oblique",
    "abductor digiti minimi (hand)": r"abductor digiti minimi of hand", "abductor digiti minimi (foot)": r"abductor digiti minimi of foot",
    "flexor digiti minimi brevis (hand)": r"flexor digiti minimi of hand", "flexor digiti minimi brevis (foot)": r"flexor digiti minimi of foot",
    "opponens digiti minimi": r"opponens digiti minimi of hand", "opponens digiti minimi (foot)": r"\(opponens digiti minimi of foot\)",
    "dorsal interossei (hand)": r"dorsal interossei s of hand|dorsal interossei of hand", "dorsal interossei (foot)": r"dorsal interossei of foot",
    "fibularis (peroneus) brevis": r"fibularis brevis", "fibularis (peroneus) longus": r"fibularis longus",
    "fibularis (peroneus) tertius": r"fibularis tertius", "iliocostalis": r"iliocostalis \w+", "longissimus": r"longissimus \w+",
    "multifidus": r"multifidus \w+", "spinalis": r"spinalis \w+", "interspinales": r"interspinales \w+",
    "levatores costarum": r"levatores \w+ costarum", "anterior scalene": r"scalenus anterior", "middle scalene": r"scalenus medius",
    "posterior scalene": r"scalenus posterior", "obliquus capitis inferior": r"obliquus inferior capitis",
    "obliquus capitis superior": r"obliquus superior capitis", "rectus capitis anterior": r"rectus anterior capitis",
    "rectus capitis lateralis": r"rectus lateralis capitis", "rectus capitis posterior major": r"rectus posterior major capitis",
    "rectus capitis posterior minor": r"rectus posterior minor capitis",
}


def fbx_parts(meshes, name):
    """the FBX objects that make up the page structure `name`: itself (+ its separate tendon object), else all its heads / parts"""
    want = norm(name)
    if want in ALIAS:
        rx = re.compile(r"^(?:" + ALIAS[want] + r")$")
        return [k for k in meshes if rx.search(norm(k))]
    hit = [k for k in meshes if norm(k) in (want, "tendon of " + want)]
    if not hit:
        rx = re.compile(r"(head|part|belly|portion) of (the )?" + re.escape(want) + r"$")
        hit = [k for k in meshes if rx.search(norm(k))]
    return hit


def sample(meshes, keys, side, rng):
    pts, lab = [], []
    sfx = [k for k in keys if side in ("l", "r") and k.lower().endswith((f".{side}", f".o{side}", f".e{side}"))]
    for k in sfx or keys:
        V, T, F = meshes[k]
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        if area.sum() <= 0:
            continue
        n = max(2000, SAMPLES // len(sfx or keys))
        i = rng.choice(len(T), n, p=area / area.sum())
        u, v = rng.random(n), rng.random(n)
        flip = u + v > 1
        u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
        pts.append(a[i] + (b - a)[i] * u[:, None] + (c - a)[i] * v[:, None]); lab.append(F[i])
    return (np.vstack(pts), np.concatenate(lab)) if pts else (None, None)


def align(S, P):
    """S: source samples, P: page vertices -> (S moved into the page frame, median distance page->source)"""
    from itertools import permutations, product
    from scipy.spatial import cKDTree
    lo, hi = P.min(0), P.max(0)
    sub = S[:: max(1, len(S) // 3000)]
    cand = []
    for perm in permutations(range(3)):
        for sg in product((1.0, -1.0), repeat=3):
            Q = sub[:, perm] * sg
            q0, q1 = Q.min(0), Q.max(0)
            sc = (hi - lo) / np.maximum(q1 - q0, 1e-9)
            if sc.max() / sc.min() > 2.0:
                continue
            R = (Q - q0) * sc + lo
            d1 = cKDTree(R).query(P)[0]
            d2 = cKDTree(P).query(R)[0]
            cand.append((float(np.median(d1) + np.median(d2)), perm, sg, sc, q0))
    cand.sort(key=lambda c: c[0])
    best = None
    for _e, perm, sg, sc, q0 in cand[:4]:
        X = (S[:, perm] * sg - q0) * sc + lo
        for it in range(25):
            tree = cKDTree(X)
            d, j = tree.query(P)
            keep = d <= np.percentile(d, 90)
            back = cKDTree(P).query(X[::6])[1]
            src = np.vstack([X[j[keep]], X[::6]])
            dst = np.vstack([P[keep], P[back]])
            H = np.c_[src, np.ones(len(src))]
            A = np.linalg.lstsq(H, dst, rcond=None)[0]
            X = np.c_[X, np.ones(len(X))] @ A
        med = float(np.median(cKDTree(X).query(P)[0]))
        if best is None or med < best[1]:
            best = (X, med)
        if med < 1.0:
            break
    return best if best else (None, 1e9)


def page(d: Path):
    s = (d / "index.html").read_text(encoding="utf-8")
    man = json.loads(MAN_RE.search(s).group(1))["meshes"]
    files = json.loads(FILES_RE.search(s).group(1))
    buf = b""
    for f in files:
        raw = (d / f["path"]).read_bytes()
        buf += base64.b64decode(raw.strip()) if f.get("enc") == "base64" else raw
    return man, buf


def build(fbx, dirs):
    from scipy.spatial import cKDTree
    meshes = fbx_meshes(fbx)
    out = {"schema": "nmsk.tendon_mask.v1", "round": "Q531",
           "doc": "Per page: id -> [vertex count, base64 bit per vertex (LSB first)] for muscle meshes; 1 = painted 'Tendon' "
                  "in Z-Anatomy's MuscularSystem100.fbx (commit 6c7f9016, CC BY-SA 4.0), carried by per-structure affine "
                  "alignment (scripts/anatomy/q531). rule-based transfer, not a measured junction.",
           "pages": {}, "report": {}}
    for key, d in dirs.items():
        man, buf = page(d)
        tab, rep = {}, {"painted": 0, "no_tendon_in_source": [], "no_source": [], "poor_fit": []}
        rng = np.random.default_rng(531)
        for m in man:
            if m["sys"] != "muscle":
                continue
            keys = fbx_parts(meshes, m["name"])
            if not keys:
                rep["no_source"].append(m["id"]); continue
            if not any(meshes[k][2].any() for k in keys):
                rep["no_tendon_in_source"].append(m["id"]); continue
            q = np.frombuffer(buf, "<u2", m["vc"] * 3, m["vo"]).reshape(-1, 3)
            P = np.array(m["min"]) + q / 65535.0 * np.array(m["span"])
            S, F = sample(meshes, keys, m.get("side"), rng)
            X, med = align(S, P)
            belly = [k for k in keys if not norm(k).startswith("tendon of ")]
            if med > MAX_MEDIAN_MM and belly and len(belly) < len(keys):      # a page mesh that is the belly alone
                S, F = sample(meshes, belly, m.get("side"), rng)
                X, med = align(S, P)
            if X is None or med > MAX_MEDIAN_MM:
                rep["poor_fit"].append([m["id"], round(med, 1)]); continue
            bits = F[cKDTree(X).query(P)[1]]
            if not bits.any():
                rep["no_tendon_in_source"].append(m["id"]); continue
            tab[m["id"]] = [int(m["vc"]), base64.b64encode(np.packbits(bits, bitorder="little").tobytes()).decode()]
            rep["painted"] += 1
        out["pages"][key], out["report"][key] = tab, rep
        print(key, "painted", rep["painted"], "no source", len(rep["no_source"]), "no tendon", len(rep["no_tendon_in_source"]),
              "poor fit", len(rep["poor_fit"]))
    DATA.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")


def notes():
    """{name without side: [kind, value, citation]} of the Q545 masks, for the card"""
    t = json.loads(RULES545.read_text(encoding="utf-8"))
    out = {}
    for kind, tab in (("rule", t["rules"]), ("whole", t["source_whole"])):
        for k, r in tab.items():
            refs = [t["refs"][x] for x in r["ref"]]
            cite = "; ".join(x["cite"] + (", doi " + x["doi"] if "doi" in x else "") + (" (abstract only)" if x["read"].startswith("abstract") else "") for x in refs)
            out[k] = [kind, r["value"], cite + (", p. " + r["page"] if "page" in r else "") + (". " + r["note"] if r.get("note") else "")]
    return out


def inject(d: Path):
    pages = json.loads(DATA.read_text(encoding="utf-8"))["pages"]
    q545, note = json.loads(DATA545.read_text(encoding="utf-8")), notes()
    rule = q545["pages"]
    n = 0
    for f in sorted(d.glob("*.html")):
        s = f.read_text(encoding="utf-8")
        if s.count(BEGIN) != 1 or s.count(END) != 1:
            continue
        m = MAN_RE.search(s)
        if not m:
            continue
        man = json.loads(m.group(1))
        ids = {x["id"]: x["vc"] for x in man["meshes"]}
        key = "base_f" if "base_female" in d.name else "base_m"
        all_ = {**rule[key], **pages[key], **q545["mirrored"][key]}
        tab = {i: v for i, v in all_.items() if ids.get(i) == v[0]}
        p = {b: note[b] for b in sorted({re.sub("_[lr]$", "", i) for i in rule[key] if i in tab})}
        block = f'{BEGIN}<script type="application/json" id="nmsk-tendons">{json.dumps({"v": 1, "m": tab, "p": p}, ensure_ascii=False, separators=(",", ":"))}</script>{END}'
        i, j = s.index(BEGIN), s.index(END) + len(END)
        f.write_text(s[:i] + block + s[j:], encoding="utf-8")
        print(f"tendons: {f.name}: {len(tab)} of {len(all_)} muscle meshes")
        n += 1
    if not n:
        raise SystemExit(f"no page with the NMSK-TENDONS markers and a manifest in {d}")


def main(argv):
    if argv[:1] == ["--build"]:
        build(argv[1], {a.split("=")[0]: Path(a.split("=", 1)[1]) for a in argv[2:]})
    elif argv[:1] == ["--inject"]:
        for a in argv[1:]:
            inject(Path(a))
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
