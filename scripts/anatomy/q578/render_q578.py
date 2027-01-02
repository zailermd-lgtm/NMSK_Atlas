#!/usr/bin/env python3
"""Q578: a small z-buffer picture of a posed page, as structure numbers per pixel: what does the reader see in front?

Used to measure how much of a deep layer shows through the layer over it (`shows`), which counts of vertices do not tell: a crease can hide many
crossings and a slit of a few triangles can be plain to see. Parallel view, pixel PX mm; skin, fat, vessels and nerves are left out, as in the pictures."""
from __future__ import annotations

import numpy as np

PX = 1.5           # mm
NEAR_MM = 60.0     # the cover must lie within this depth behind the deep layer that is seen before it (not the cover of the far side)


def view(az, el=0.0):
    """unit vectors right, up, towards the eye; az 0 = from the front (+z), 90 = from the body's left (+x), el = from above"""
    a, e = np.radians(az), np.radians(el); eye = np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)]); right = np.array([np.cos(a), 0.0, -np.sin(a)]); return right, np.cross(eye, right), eye


def draw(parts, V, box, px=PX):
    """parts: [(number, posed vertices, faces)]; box: centre (3), half width mm -> (number per pixel or -1, depth)"""
    R, U, E = V; c, h = np.asarray(box[0], float), box[1]; n = int(2 * h / px); ids = np.full(n * n, -1); dep = np.full(n * n, -np.inf)
    for num, v, f in parts:
        q = v - c; p = np.c_[(q @ R + h) / px, (q @ U + h) / px, q @ E]; t = p[f]; lo, hi = t[..., :2].min(1), t[..., :2].max(1)
        k = (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < n) & (lo[:, 1] < n); t = t[k]
        if not len(t):
            continue
        a = np.floor(t[..., :2].min(1)).astype(int); s = np.ceil(t[..., :2].max(1)).astype(int) - a + 1; area = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])
        for w in np.unique(s.max(1)):
            z = np.where((s.max(1) == w) & (np.abs(area) > 1e-9))[0]
            for z in np.array_split(z, max(1, len(z) * w * w // 4000000 + 1)):
                if not len(z):
                    continue
                gx, gy = np.meshgrid(np.arange(w), np.arange(w)); x = a[z, 0][:, None] + gx.ravel(); y = a[z, 1][:, None] + gy.ravel(); cx, cy = x + .5, y + .5; T = t[z]
                b1 = ((cx - T[:, None, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1])[:, None] - (T[:, 2, 0] - T[:, 0, 0])[:, None] * (cy - T[:, None, 0, 1])) / area[z][:, None]
                b2 = ((T[:, 1, 0] - T[:, 0, 0])[:, None] * (cy - T[:, None, 0, 1]) - (cx - T[:, None, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1])[:, None]) / area[z][:, None]
                d = T[:, None, 0, 2] + b1 * (T[:, 1, 2] - T[:, 0, 2])[:, None] + b2 * (T[:, 2, 2] - T[:, 0, 2])[:, None]; ok = (b1 >= 0) & (b2 >= 0) & (b1 + b2 <= 1) & (x >= 0) & (y >= 0) & (x < n) & (y < n)
                i, d = (y * n + x)[ok], d[ok]; o = np.argsort(d); i, d = i[o], d[o]; g = d > dep[i]; i, d = i[g], d[g]; dep[i] = d; ids[i] = num
    return ids.reshape(n, n)[::-1], dep.reshape(n, n)[::-1]


def parts(pg, M, want):
    return [(x["idx"], pg.posed(x["idx"], M), pg.F[x["idx"]]) for x in pg.S if want(x)]


def shows(pg, P, V, box, deep, cover, px=PX):
    """mm2 of picture where a structure of `deep` is in front and a `cover` lies close behind it -> (area, {id: area}, mask, numbers)"""
    nm = {x["idx"]: x["id"] for x in pg.S}; ids, dep = draw(P, V, box, px); _, dc = draw([p for p in P if nm[p[0]] in cover], V, box, px); num = [i for i, s in nm.items() if s in deep]
    m = np.isin(ids, num) & (dc > dep - NEAR_MM); return float(m.sum() * px * px), {nm[i]: float(((ids == i) & m).sum() * px * px) for i in num if ((ids == i) & m).any()}, m, ids
