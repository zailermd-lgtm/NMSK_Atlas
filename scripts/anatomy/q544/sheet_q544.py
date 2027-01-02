#!/usr/bin/env python3
"""Q544 picture sheets before / after, drawn straight from the page geometry (no browser): neck from the front and the side with the scalenes see-through,
lumbar spine from the front with psoas see-through, right and left.

    python3 scripts/anatomy/q544/sheet_q544.py --before <root> --after <root> --out DIR"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brachial_q544 as BR  # noqa: E402
import lib544 as X  # noqa: E402

BONE, ART = (222, 214, 196), (200, 40, 40)
PIECE = {"C4": (120, 120, 120), "C4-C5": (150, 150, 150), "C5": (20, 110, 220), "C6": (0, 160, 190), "C7": (20, 150, 60), "C8": (130, 60, 190), "T1": (210, 60, 170)}
TRUNK = (215, 165, 0)
LUMB = {"lumbar_root_L1": (20, 110, 220), "lumbar_root_L2": (0, 160, 190), "lumbar_root_L3": (220, 30, 30), "lumbar_root_L4": (130, 60, 190), "iliohypogastric_n": (20, 150, 60),
        "ilioinguinal_n": (110, 190, 60), "genitofemoral_n": (215, 165, 0), "femoral_n": (240, 120, 20), "obturator_n": (160, 110, 60)}


def draw(solid, glass, lo, hi, view, px=6):
    """orthographic ray casting; solid = [(V, F, colour)], glass = [(V, F, colour, alpha)]"""
    ax, sgn = (2, 1) if view == "front" else (0, view); u = 0 if ax == 2 else 2
    w, h = int((hi[u] - lo[u]) * px), int((hi[1] - lo[1]) * px); a, b = np.meshgrid((np.arange(w) + 0.5) / px, (np.arange(h) + 0.5) / px)
    O = np.zeros((w * h, 3)); O[:, u] = lo[u] + a.ravel(); O[:, 1] = hi[1] - b.ravel(); O[:, ax] = sgn * 400.0; d = np.zeros(3); d[ax] = -sgn; DD = np.tile(d, (len(O), 1))

    def cast(items):
        vs, fs, n, own = [], [], 0, []
        for i, it in enumerate(items):
            V = np.asarray(it[0], float); vs.append(V); fs.append(it[1] + n); n += len(V); own.append(np.full(len(it[1]), i))
        M = trimesh.Trimesh(np.vstack(vs), np.vstack(fs), process=False); loc, r, t = M.ray.intersects_location(O, DD, multiple_hits=False)
        z = np.full(len(O), -1e9); z[r] = sgn * loc[:, ax]; col = np.full((len(O), 3), 255.0); N = np.abs(M.face_normals[t][:, ax]); col[r] = np.array([it[2] for it in items], float)[np.concatenate(own)[t]] * (0.45 + 0.55 * N)[:, None]
        al = np.zeros(len(O)); al[r] = [items[j][3] if len(items[j]) > 3 else 1.0 for j in np.concatenate(own)[t]]; return z, col, al
    z, col, _ = cast(solid)
    for g in glass:
        zg, cg, al = cast([g]); f = (al * (zg > z))[:, None]; col = f * cg + (1 - f) * col
    im = Image.fromarray(np.clip(col.reshape(h, w, 3), 0, 255).astype(np.uint8)); return im.transpose(Image.FLIP_LEFT_RIGHT) if (ax == 2 or sgn < 0) else im   # +x is the body's right: seen from the front it lies on the viewer's left


def neck(D, s, view, box):
    R = D[f"zan_roots_of_brachial_plexus_{s}"]; V = R["V"]; F = R["F"]; sol = []
    for n, ix in BR.name_pieces(R, s).items():
        sol.append((V, F[np.isin(F[:, 0], ix)], PIECE[n]))
    sol += [(D[f"brachial_trunk_{t}_{s}"]["V"], D[f"brachial_trunk_{t}_{s}"]["F"], TRUNK) for t in BR.TRUNKS]
    sol += [(D[k]["V"], D[k]["F"], BONE) for k in ["zan_vertebra_c%d" % i for i in range(3, 8)] + ["zan_vertebra_t1", f"zan_first_rib_{s}"]]
    art = f"zan_{'right' if s == 'r' else 'left'}_subclavian_artery"; sol += [(D[k]["V"], D[k]["F"], ART) for k in (art, f"zan_vertebral_artery_{s}")]
    gl = [(D[f"scalenus_medius_{s}"]["V"], D[f"scalenus_medius_{s}"]["F"], (90, 130, 210), 0.35), (D[f"scalenus_anterior_{s}"]["V"], D[f"scalenus_anterior_{s}"]["F"], (225, 90, 70), 0.35)]
    return draw(sol, gl, *box, "front" if view == "front" else (1 if s == "r" else -1))


def lumbar(D, s, box):
    sol = [(D[f"{k}_{s}"]["V"], D[f"{k}_{s}"]["F"], c) for k, c in LUMB.items()] + [(D["zan_vertebra_l%d" % i]["V"], D["zan_vertebra_l%d" % i]["F"], BONE) for i in range(1, 6)]
    return draw(sol, [(D[f"zan_psoas_major_{s}"]["V"], D[f"zan_psoas_major_{s}"]["F"], (225, 90, 70), 0.35)], *box, "front", 5)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for page, name in (("viewer_zan_atlas", "male"), ("viewer_base_female", "female")):
        D = [X.L.LazyPage(Path(r) / page) for r in (a.before, a.after)]; rows = []
        V = np.vstack([D[0][f"zan_roots_of_brachial_plexus_{s}"]["V"] for s in "rl"]); y0, y1 = V[:, 1].min() - 18, V[:, 1].max() + 5
        for s in "rl":
            x = (4, 78) if s == "r" else (-78, -4)
            for view in ("front", "side"):
                rows.append((f"{name}, {'right' if s == 'r' else 'left'} neck, {view}", [neck(d, s, view, ((x[0], y0, -42), (x[1], y1, 32))) for d in D]))
        sheet(rows, out / f"sheet_neck_{name}.png", "red glass: scalenus anterior   blue glass: scalenus medius   blue C5, cyan C6, green C7, violet C8, pink T1, grey C4, yellow trunks, red arteries")
        rows = [(f"{name}, {'right' if s == 'r' else 'left'} lumbar plexus, front", [lumbar(d, s, ((0, 110, 0), (95, 275, 0)) if s == "r" else ((-95, 110, 0), (0, 275, 0))) for d in D]) for s in "rl"]
        sheet(rows, out / f"sheet_lumbar_{name}.png", "red glass: psoas major   blue L1, cyan L2, red L3, violet L4, green iliohypogastric, light green ilioinguinal, yellow genitofemoral, orange femoral, brown obturator")


def sheet(rows, path, key):
    w, h = rows[0][1][0].size; n = len(rows) // 2; W = Image.new("RGB", (4 * w + 50, n * (h + 26) + 26), "white"); d = ImageDraw.Draw(W); d.text((8, 6), key, fill="black")
    for i, (t, ims) in enumerate(rows):
        r, c = divmod(i, 2)
        for j, im in enumerate(ims):
            x, y = 10 + (2 * c + j) * (w + 10), 26 + r * (h + 26); d.text((x, y + 5), f"{t}: {'after' if j else 'before'}", fill="black"); W.paste(im, (x, y + 22))
    W.save(path); print("Q544_SHEET", path, W.size)


if __name__ == "__main__":
    main()
