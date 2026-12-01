"""Q407 -- shared helpers of the scan-realism verifiers: seat a named view (views_q407.js: a structure of the page, the probe along /
across its own long axis, approached from outside) and measure thin layers on the frame's own rasters.

analyse(r) -> per sheet mesh (render 'sheet') crossed by the beam columns: its stated physical thickness t_mm (ultrasound_tissues.json
sheet_thickness), the thickness drawn into the label raster along the beam (near-square crossings), the full width at half maximum of
the echo peak there (linear intensity) and a grey-level width; skin / fat layers from the top; the FWHM of muscle | muscle sheath echoes."""
import base64
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
VIEWS_JS = (HERE / "views_q407.js").read_text()


def runs(col):
    """-> list of (value, start, end_exclusive) along a 1-D array"""
    out, s = [], 0
    for i in range(1, len(col) + 1):
        if i == len(col) or col[i] != col[s]:
            out.append((int(col[s]), s, i)); s = i
    return out


def fwhm(I, c, px, lo, hi):
    """full width at half maximum (mm) of the peak of I nearest index c inside [lo, hi)"""
    seg = I[lo:hi]
    if seg.size < 3: return None, None
    p = lo + int(np.argmax(seg)); pk = I[p]
    if pk <= 0: return None, None
    half = pk / 2; a = p
    while a > lo and I[a - 1] >= half: a -= 1
    b = p
    while b < hi - 1 and I[b + 1] >= half: b += 1
    # sub-pixel edges
    la = a - ((I[a] - half) / max(1e-30, I[a] - I[a - 1]) if a > 0 and I[a - 1] < half else 0)
    lb = b + ((I[b] - half) / max(1e-30, I[b] - I[b + 1]) if b + 1 < len(I) and I[b + 1] < half else 0)
    return (lb - la + 0) * px, p


def analyse(r):
    Wo, Ho, W, H = r["Wo"], r["Ho"], r["W"], r["H"]; pl = r["plan"]; px = pl["px"]
    db = np.frombuffer(base64.b64decode(r["db"]), dtype=np.float32).reshape(Ho, Wo)
    gray = np.frombuffer(base64.b64decode(r["gray"]), dtype=np.uint8).reshape(Ho, Wo)
    lab = np.frombuffer(base64.b64decode(r["lab"]), dtype=np.uint8).reshape(H, W)
    sid = np.frombuffer(base64.b64decode(r["sid"]), dtype=np.uint16).reshape(H, W)
    jx = np.clip(((pl["xo0"] + (np.arange(Wo) + 0.5) * px - pl["xr0"]) / px).astype(int), 0, W - 1)
    jy = np.clip(((pl["yo0"] + (np.arange(Ho) + 0.5) * px - pl["yr0"]) / px).astype(int), 0, H - 1)
    Lb, Sd = lab[np.ix_(jy, jx)], sid[np.ix_(jy, jx)]
    I = np.where(db > -150, 10.0 ** (db / 10.0), 0.0)
    keys = r["keys"]; ids = {int(k): v for k, v in r["ids"].items()}
    skin_id = keys.index("skin") if "skin" in keys else -1; fat_id = keys.index("fat") if "fat" in keys else -1
    res = {"px": px, "axFw": r["axFw"], "sheets": {}, "skin": [], "fat": [], "sheath": []}
    per = {}
    for x in range(int(Wo * 0.1), int(Wo * 0.9)):
        colS, colL, Ic, G = Sd[:, x], Lb[:, x], I[:, x], gray[:, x].astype(float)
        rs = runs(colS)
        for v, a, b in rs:
            if v < len(ids) + 100000 and v in ids and ids[v][1] == 1 and b - a >= 1 and a > 2 and b < Ho - 2:
                nm, t = ids[v][0], ids[v][2]
                lo, hi = max(0, a - int(1.5 / px)), min(Ho, b + int(1.5 / px))
                w, p = fwhm(Ic, (a + b) // 2, px, lo, hi)
                if w is None: continue
                # visual width: gray above the midpoint between the peak and the median grey 2-4 mm around it
                bg = np.median(np.r_[G[max(0, a - int(4 / px)):max(0, a - int(2 / px))], G[min(Ho, b + int(2 / px)):min(Ho, b + int(4 / px))]]) if Ho > b + 4 else G[lo]
                thr = (G[p] + bg) / 2; a2 = p
                while a2 > 0 and G[a2 - 1] >= thr: a2 -= 1
                b2 = p
                while b2 < Ho - 1 and G[b2 + 1] >= thr: b2 += 1
                d = per.setdefault(nm, {"t_mm": t, "drawn": [], "fwhm": [], "visual": [], "peak_db": [], "nruns": []})
                d["drawn"].append((b - a) * px); d["fwhm"].append(w); d["visual"].append((b2 - a2 + 1) * px); d["peak_db"].append(float(db[p, x]))
                d["nruns"].append(sum(1 for q in rs if q[0] == v))
        # skin and fat layers from the top
        lr = runs(colL)
        body = [q for q in lr if keys[q[0]] not in ("air",) if q[0] < len(keys)]
        if body:
            if body[0][0] == skin_id: res["skin"].append((body[0][2] - body[0][1]) * px)
            if len(body) > 1 and body[1][0] == fat_id: res["fat"].append((body[1][2] - body[1][1]) * px)
        # sheath (muscle|muscle structure change): FWHM of the peak there
        for i in range(1, len(rs)):
            v0, v1 = rs[i - 1][0], rs[i][0]; a = rs[i][1]
            if v0 in ids and v1 in ids and ids[v0][3] == "muscle" and ids[v1][3] == "muscle" and rs[i - 1][2] - rs[i - 1][1] > 4 and rs[i][2] - rs[i][1] > 4:
                w, p = fwhm(Ic, a, px, max(0, a - int(1 / px)), min(Ho, a + int(1 / px)))
                if w is not None: res["sheath"].append(w)
    for nm, d in per.items():
        n = len(d["drawn"])
        if n < 5: continue
        dr = np.array(d["drawn"]); ok = dr <= max(1.5 * d["t_mm"], d["t_mm"] + 2 * px)       # near-square crossings only
        if ok.sum() < 3: continue                                                       # crossed only obliquely: no square crossing to judge
        f = np.array(d["fwhm"])[ok]; vis = np.array(d["visual"])[ok]
        res["sheets"][nm] = {"t_mm": round(d["t_mm"], 2), "cols": int(ok.sum()), "drawn_med": round(float(np.median(dr[ok])), 2), "fwhm_med": round(float(np.median(f)), 2),
                             "fwhm_p90": round(float(np.percentile(f, 90)), 2), "visual_med": round(float(np.median(vis)), 2), "peak_db_med": round(float(np.median(np.array(d["peak_db"])[ok])), 1),
                             "double_frac": round(float(np.mean(np.array(d["nruns"]) > 1)), 2)}
    for k in ("skin", "fat", "sheath"):
        v = res[k]; res[k] = {"n": len(v), "med": round(float(np.median(v)), 2) if v else None}
    return res, gray, Wo, Ho


