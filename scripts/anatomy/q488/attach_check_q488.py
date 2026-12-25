#!/usr/bin/env python3
"""Q488: does each named head reach the bone its origin site is on, and does its own head name fit better than its sibling's?
Distances (mm) from the head's vertices to the nearest vertex of the bone, on the page's own meshes, both sexes, both sides.

    attach_check_q488.py DIR     DIR holds viewer_zan_atlas + viewer_base_female; prints a table, exit 1 if a head is > 6 mm from its bone"""
import json, re, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q298"))
import pagedata as P  # noqa: E402
LIMIT = 6.0      # the contact limit of heads_q293.py
# (muscle, head) -> bone id patterns of the origin site (without the side)
B = {("biceps_femoris", "long_head"): "hip_bone", ("biceps_femoris", "short_head"): "femur",
     ("gastrocnemius", "medial_head"): "femur", ("gastrocnemius", "lateral_head"): "femur",
     ("biceps_brachii", "long_head"): "scapula", ("biceps_brachii", "short_head"): "scapula",
     ("pronator_teres", "humeral_head"): "humerus", ("pronator_teres", "ulnar_head"): "ulna",
     ("flexor_carpi_ulnaris", "humeral_head"): "humerus", ("flexor_carpi_ulnaris", "ulnar_head"): "ulna",
     ("extensor_carpi_ulnaris", "humeral_head"): "humerus", ("extensor_carpi_ulnaris", "ulnar_head"): "ulna",
     ("flexor_pollicis_brevis", "superficial_head"): "trapezium", ("flexor_pollicis_brevis", "deep_head"): "trapezoid|capitate",
     ("adductor_pollicis", "oblique_head"): "capitate|trapezoid", ("adductor_pollicis", "transverse_head"): "metacarpal_3|third_metacarpal|mc_?3",
     ("digastric", "anterior_belly"): "mandible", ("digastric", "posterior_belly"): "temporal",
     ("lateral_pterygoid", "superior_head"): "sphenoid", ("lateral_pterygoid", "inferior_head"): "sphenoid",
     ("adductor_hallucis", "oblique_head"): "metatarsal"}
# modelled differently in the source: the names fit the depth (superficial nearer the palm, below), but the deep head starts at the trapezium
KNOWN = {("flexor_pollicis_brevis", "deep_head")}
# topography the names state: (muscle, head a, head b, what): a is more <what> than b (vertex means; +Y up, +Z front, |x| = away from the midline)
W = {"medial": lambda p: -abs(p[0]), "lateral": lambda p: abs(p[0]), "superior": lambda p: p[1], "anterior": lambda p: p[2]}
TOPO = [("gastrocnemius", "medial_head", "lateral_head", "medial"), ("flexor_hallucis_brevis", "medial_head", "lateral_head", "medial"),
        ("trapezius", "descending_part", "transverse_part", "superior"), ("trapezius", "transverse_part", "ascending_part", "superior"),
        ("lateral_pterygoid", "superior_head", "inferior_head", "superior"), ("masseter", "superficial_part", "deep_part", "lateral"),
        ("flexor_pollicis_brevis", "superficial_head", "deep_head", "anterior"), ("pronator_teres", "humeral_head", "ulnar_head", "anterior"),
        ("digastric", "anterior_belly", "posterior_belly", "anterior"), ("cricothyroid", "straight_part", "oblique_part", "medial"),
        ("biceps_brachii", "long_head", "short_head", "lateral"), ("flexor_carpi_ulnaris", "humeral_head", "ulnar_head", "anterior"),
        ("biceps_femoris", "short_head", "long_head", "lateral"), ("orbicularis_oculi", "orbital_part", "palpebral_part", "lateral")]
# heads that are meshes of their own: (mesh a, mesh b, what)
TOPO_MESH = [("zan_clavicular_part_of_deltoid_muscle", "zan_acromial_part_of_deltoid_muscle", "anterior"), ("zan_acromial_part_of_deltoid_muscle", "zan_scapular_spinal_part_of_deltoid_muscle", "anterior"),
             ("zan_lateral_head_of_triceps_brachii", "zan_long_head_of_triceps_brachii", "lateral"), ("zan_clavicular_head_of_pectoralis_major_muscle", "zan_sternocostal_head_of_pectoralis_major_muscle", "superior"),
             ("zan_sternocostal_head_of_pectoralis_major_muscle", "zan_abdominal_part_of_pectoralis_major_muscle", "superior"),
             ("flexor_digitorum_superficialis", "zan_humero_ulnar_head_of_flexor_digitorum_superficialis", "lateral")]
D = json.loads((REPO / "data/anatomy/muscle_heads_q488.json").read_text())["muscles"]
bad = 0
for key in ("base_m", "base_f"):
    st = {s["id"]: s for s in P.structures(key, sys.argv[1])}
    G = {i: (v, f) for _, i, v, f in P.meshes(key, sys.argv[1]) if i in D or i[:-2] in {x for r in TOPO_MESH for x in r[:2]} or (st[i]["cat"].lower().startswith("bone") or "bone" in st[i]["cat"].lower())}
    bones = [i for i in G if 'bone' in st[i]['cat'].lower()]
    for (m, h), rx in B.items():
        for s in "rl":
            i = f"{m}_{s}"; v, f = G[i]
            ks = [b for b in bones if re.search(rx, b) and (b.endswith("_" + s) or not re.search("_[rl]$", b))]
            if not ks:
                print(key, i, h, "NO BONE for", rx); bad += 1; continue
            T = cKDTree(np.vstack([G[b][0] for b in ks])); d = {}
            for k, r in D[i]["heads"].items():
                a, c = r["run"]; d[k] = float(T.query(v[np.unique(f[a:a + c])])[0].min())
            ok = d[h] <= LIMIT; kn = not ok and (m, h) in KNOWN; bad += not ok and not kn
            print("OK " if ok else "KNOWN" if kn else "BAD", key, i, h, rx, "%.1f" % d[h], "| siblings", {k: round(x, 1) for k, x in d.items() if k != h})
    for m, a, b, w in TOPO:
        for s in "rl":
            i = f"{m}_{s}"; v, f = G[i]; H = D[i]["heads"]
            q = [W[w](v[np.unique(f[H[k]["run"][0]:sum(H[k]["run"])])].mean(0)) for k in (a, b)]
            ok = q[0] > q[1]; bad += not ok
            print("OK " if ok else "BAD", key, i, f"{a} more {w} than {b} by %.1f" % (q[0] - q[1]))
    for a, b, w in TOPO_MESH:
        for s in "rl":
            d = W[w](G[f"{a}_{s}"][0].mean(0)) - W[w](G[f"{b}_{s}"][0].mean(0)); bad += d <= 0
            print("OK " if d > 0 else "BAD", key, f"{a}_{s} more {w} than {b} by %.1f" % d)
print("ATTACH_CHECK", "OK" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
