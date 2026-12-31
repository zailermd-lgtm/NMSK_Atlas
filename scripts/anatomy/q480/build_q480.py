#!/usr/bin/env python3
"""Q480: muscles with TWO nerves drawn in the colours of both; myotome = roots only; the plexus level (root / trunk / division / cord / nerve).

Owner, 2026-12-23 (translated): "In peripheral innervation some muscles are supplied by 2 nerves, in fixed parts or as very common variants.
This has to be represented in colours. Myotome: necessarily by root. Plexus varies [add an option to divide by cord, trunk and so on], and
then we arrive at peripheral innervation."

Writes (committed; the sidecar builder scripts/anatomy/q322/build_sidecar_q322.py only merges them, nothing is computed at page build):
  data/anatomy/innervation_q480.json          who supplies which part, the drawing rule, its error, the source; node colours per plexus level
  data/derived/Q480_splits_<base_m|base_f>.json   where the parts lie on this page's meshes: long axis per muscle, component labels, border curves
The nerves and roots come from the committed records (innervation_q322 / q450). What is OURS, and badged so on the page: where the border
between two parts runs on a mesh, the equal root bands and the stripes. Percentages appear only with a source that states them.

  python3 scripts/anatomy/q480/build_q480.py <dir of the Base M page> <dir of the Base F page>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts" / "anatomy" / "q322"))
import build_sidecar_q322 as S      # noqa: E402
import place_iz_q322 as P           # noqa: E402

OUT = REPO / "data" / "anatomy" / "innervation_q480.json"
GEO = REPO / "data" / "derived" / "Q480_splits_{page}.json"
N_ST = 32                            # stations of a border curve along the long axis

SOURCES = {
    "repo": {"label": "This repository's muscle record"},
    "xie2013": {"label": "Xie et al. 2012 (PLoS One 7:e51538)", "doi": "10.1371/journal.pone.0051538", "pmid": "23251569"},
    "belbl2023": {"label": "Belbl et al. 2023", "doi": "10.1016/j.aanat.2023.152065", "pmid": "36754240"},
    "takizawa2014": {"label": "Takizawa et al. 2014", "doi": "10.1002/ca.22274", "pmid": "23813615"},
    "barber2002": {"label": "Barber et al. 2002", "doi": "10.1067/mob.2002.124844", "pmid": "12114890"},
    "grigorescu2008": {"label": "Grigorescu et al. 2008", "doi": "10.1007/s00192-007-0395-8", "pmid": "17565421"},
    "wallner2008": {"label": "Wallner et al. 2008 (fetuses)", "doi": "10.1016/j.eururo.2007.11.015", "pmid": "18036724"},
    "aszmann2000": {"label": "Aszmann et al. 2000", "doi": "10.1053/jhsu.2000.17818", "pmid": "11040310"},          # Q541: abstract read
    "porzionato2012": {"label": "Porzionato et al. 2012 (review)", "doi": "10.1002/ca.21301", "pmid": "22125052"},   # Q541: abstract read
    "mahakkanukrauh2002": {"label": "Mahakkanukrauh & Somsarp 2002", "doi": "10.1002/ca.10014", "pmid": "11948956"},
}
# nerves that share a trunk colour in the legend but are two different nerves of one muscle: a colour of their own
SUB = {
    "lateral_pectoral_n": {"label": "Lateral pectoral n.", "trunk": "pectoral", "colour": "#e36fa6"},
    "medial_pectoral_n": {"label": "Medial pectoral n.", "trunk": "pectoral", "colour": "#8e2f66"},
    "upper_subscapular_n": {"label": "Upper subscapular n.", "trunk": "subscapular", "colour": "#b5651d"},
    "lower_subscapular_n": {"label": "Lower subscapular n.", "trunk": "subscapular", "colour": "#e8b36a"},
}
NODE = {      # the brachial nodes above the nerves were all one grey
    "brachial_trunk_superior": "#e4572e", "brachial_trunk_middle": "#e9b44c", "brachial_trunk_inferior": "#3a7ca5",
    "brachial_div_superior_ant": "#ef6f4a", "brachial_div_middle_ant": "#f2c14e", "brachial_div_inferior_ant": "#b23a6e",
    "brachial_div_superior_post": "#1d7874", "brachial_div_middle_post": "#4aa3df", "brachial_div_inferior_post": "#3d4f9f",
    "brachial_cord_lateral": "#e07a1f", "brachial_cord_posterior": "#2e8b57", "brachial_cord_medial": "#6a4fc4",
    "lumbosacral_trunk": "#9c6644",     # Q517: the sacral plexus' trunk (L4-L5)
}
GROUPS = {    # what a muscle takes at a level its plexus does not have
    "cervical": {"label": "Cervical plexus (no trunks / cords)", "he": "מקלעת הצוואר (ללא גזעים / מיתרים)", "colour": "#8a7fc7"},
    "lumbar": {"label": "Lumbar plexus (no trunks / cords)", "he": "המקלעת המותנית (ללא גזעים / מיתרים)", "colour": "#b08968"},
    "sacral": {"label": "Sacral plexus (no cords; its one trunk is the lumbosacral trunk)", "he": "המקלעת העצית (ללא מיתרים; הגזע היחיד: הגזע המותני-עצי)", "colour": "#7f5539"},
    "brachial": {"label": "Brachial plexus: leaves before this level", "he": "מקלעת הזרוע: יוצא לפני רמה זו", "colour": "#64748b"},
    "ls_ant": {"label": "Lumbosacral, anterior divisions", "he": "מותני-עצי, חלוקות קדמיות", "colour": "#d1495b"},
    "ls_post": {"label": "Lumbosacral, posterior divisions", "he": "מותני-עצי, חלוקות אחוריות", "colour": "#00798c"},
}
BORDER = "The border on the mesh is our rule, not a dissected line: "


def nv(key, node, label, **k):       # key = a trunk key of the legend, or a SUB nerve; node(s) = where it enters the plexus tree
    return {"key": key, "node": node, "label": label, **k}


UL, MED = nv("ulnar", "ulnar_n", "Ulnar n."), nv("median", "median_n", "Median n.")
LPN, MPN = nv("lateral_pectoral_n", "lateral_pectoral_n", "Lateral pectoral n."), nv("medial_pectoral_n", "medial_pectoral_n", "Medial pectoral n.")
LAN = nv("sacral_direct", "nerve_to_levator_ani", "Nerve to levator ani (S3-S5)")
PUDC = {**nv("pudendal", "pudendal_n", "Pudendal n. (contested)"), "text": "a supply from below: none in 12 cadavers (Barber 2002), the main supply in 13 of 17 (Grigorescu 2008), a part of it in 10 of 18 fetal half-pelves (Wallner 2008)",
        "src": ["barber2002", "grigorescu2008", "wallner2008"]}
CLAV, STERN, ABD = ("zan_clavicular_head_of_pectoralis_major_muscle", "zan_sternocostal_head_of_pectoralis_major_muscle", "zan_abdominal_part_of_pectoralis_major_muscle")
# kind: fixed = parts drawn as solid regions; shared = two nerves, no fixed part (equal stripes); variant / sensory = thin stripes over the usual nerve
MUSCLES = {
    "flexor_digitorum_profundus": {"split": "half", "parts": [
        {"id": "medial", "label": "Medial half (ring, little finger)", "nerves": [UL]},
        {"id": "lateral", "label": "Lateral half (index, middle finger)", "nerves": [nv("median", "anterior_interosseous_n", "Anterior interosseous n. (median)")]}],
        "rule": "belly = equal halves of the cross-section, medial / lateral; hand = between the 2nd and 3rd tendon from the thumb side.",
        "err": "in the belly the true border can lie a finger's belly (about a quarter of the width) to either side; the tendons are unambiguous.", "src": ["repo"]},
    "flexor_pollicis_brevis": {"split": "comp", "order": "z", "parts": [
        {"id": "deep", "label": "Deep head", "nerves": [nv("ulnar", "ulnar_n", "Ulnar n., deep branch")]},
        {"id": "superficial", "label": "Superficial head", "nerves": [nv("median", "median_n", "Median n., recurrent branch")],
         "variant": {**nv("ulnar", "ulnar_n", "Ulnar n. as well"), "pct": 30, "text": "superficial head with a double (median + ulnar) supply, about 30 %", "src": ["repo"]}}],
        "rule": "the mesh has two separate heads; the more palmar one is taken as the superficial head.",
        "err": "which piece is which head is read from its depth only, the source mesh does not name them.", "src": ["repo", "xie2013"]},
    "lumbricals_hand": {"split": "comp", "order": "lateral", "parts": [
        {"id": "l1", "label": "1st lumbrical", "nerves": [MED]}, {"id": "l2", "label": "2nd lumbrical", "nerves": [MED]},
        {"id": "l3", "label": "3rd lumbrical", "nerves": [UL], "variant": {**nv("median", "median_n", "Median n."), "pct": 12, "text": "3rd lumbrical with a variable supply, 12 %", "src": ["belbl2023"]}},
        {"id": "l4", "label": "4th lumbrical", "nerves": [UL]}],
        "rule": "the mesh has four separate bellies, counted from the thumb side.", "err": "none expected (separate pieces).", "src": ["repo"]},
    "adductor_magnus": {"split": "am", "parts": [
        {"id": "hamstring", "label": "Hamstring part", "nerves": [nv("sciatic", "tibial_n", "Sciatic n., tibial division")], "roots": ["L4"]},
        {"id": "adductor", "label": "Adductor part", "nerves": [nv("obturator", "obturator_n", "Obturator n., posterior branch")], "roots": ["L2", "L3", "L4"]}],
        "rule": "a line from the lateral side of the ischial tuberosity to the top of the adductor hiatus; the cord to the adductor tubercle is all hamstring part.",
        "err": "about 2 cm in the upper half; the border zone itself often has both nerves (95.2 % of 21 limbs, Takizawa 2014).", "src": ["repo", "takizawa2014"]},
    "biceps_femoris": {"split": "comp", "order": "big", "parts": [
        {"id": "long", "label": "Long head", "nerves": [nv("sciatic", "tibial_n", "Sciatic n., tibial division")]},
        {"id": "short", "label": "Short head", "nerves": [nv("fibular", "common_fibular_n", "Sciatic n., common fibular division")]}],
        "rule": "the mesh has two separate heads; the larger, more proximal one is the long head.", "err": "none expected (separate pieces).", "src": ["repo"]},
    "digastric": {"split": "comp", "order": "z", "parts": [
        {"id": "posterior", "label": "Posterior belly", "nerves": [nv("facial", None, "Facial n., digastric branch")], "roots": ["CN VII"]},
        {"id": "anterior", "label": "Anterior belly", "nerves": [nv("trigeminal", None, "Trigeminal n. (V3), mylohyoid branch")], "roots": ["CN V3"]}],
        "rule": "the mesh has two separate bellies, front and back.", "err": "none expected (separate pieces).", "src": ["repo"]},
    "pectoralis_major": {"split": "mesh", "parts": [
        {"id": "clavicular", "label": "Clavicular head", "structures": [CLAV], "nerves": [LPN], "roots": ["C5", "C6"]},
        {"id": "sternocostal", "label": "Sternocostal head", "structures": [STERN], "nerves": [LPN, MPN], "roots": ["C7", "C8", "T1"]},
        {"id": "abdominal", "label": "Abdominal part", "structures": [ABD], "nerves": [MPN], "roots": ["C8", "T1"]}],
        "rule": "the three parts are separate meshes; the sternocostal head has both nerves, so it is striped. Roots per part: clavicular C5-C6, sternocostal C7-T1 (Moore, recalled / unverified); the abdominal part takes its nerve's roots (medial pectoral n., C8-T1). Q521: the abdominal part was T1 only.", "err": "the stripes show only that both nerves supply it, not where.", "src": ["repo"]},
    "subscapularis": {"split": "sup", "parts": [
        {"id": "superior", "label": "Superior part", "nerves": [nv("upper_subscapular_n", "upper_subscapular_n", "Upper subscapular n.")]},
        {"id": "inferior", "label": "Inferior part", "nerves": [nv("lower_subscapular_n", "lower_subscapular_n", "Lower subscapular n.")]}],
        "rule": "equal halves of the surface area, upper / lower.", "err": "the share of each nerve is not in the source; the border may lie anywhere in the middle third.", "src": ["repo"]},
    "internal_oblique": {"split": "low", "frac": 1 / 7, "parts": [
        {"id": "main", "label": "Main part", "nerves": [nv("intercostal", "outside:thoracic", "Thoracoabdominal + subcostal nn. (T7-T12)")], "roots": ["T7", "T8", "T9", "T10", "T11", "T12"]},
        {"id": "inferior", "label": "Lowest fibres", "nerves": [nv("ilio", "iliohypogastric_n", "Iliohypogastric n. (L1)"), nv("ilio", "ilioinguinal_n", "Ilioinguinal n. (L1)")], "roots": ["L1"]}],   # Q521: both drawn (the Ilioinguinal chip marked it, the colour did not show it)
        "rule": "the lowest seventh of the height (one of its seven segments, T7-L1).", "err": "about one segment.", "src": ["repo"]},
    "transversus_abdominis": {"split": "low", "frac": 1 / 7, "parts": [          # Q521: as internal oblique (its L1 fibres had no nerve before)
        {"id": "main", "label": "Main part", "nerves": [nv("intercostal", "outside:thoracic", "Thoracoabdominal + subcostal nn. (T7-T12)")], "roots": ["T7", "T8", "T9", "T10", "T11", "T12"]},
        {"id": "inferior", "label": "Lowest fibres", "nerves": [nv("ilio", "iliohypogastric_n", "Iliohypogastric n. (L1)"), nv("ilio", "ilioinguinal_n", "Ilioinguinal n. (L1)")], "roots": ["L1"]}],   # Q521: both drawn (the Ilioinguinal chip marked it, the colour did not show it)
        "rule": "the lowest seventh of the height (one of its seven segments, T7-L1).", "err": "about one segment.", "src": ["repo"]},
    "levator_scapulae": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("dorsal_scapular", "dorsal_scapular_n", "Dorsal scapular n. (C5)"), nv("cervical", "@cervical", "Cervical plexus, direct branches (C3-C4)")]}],
        "rule": "two nerves, no fixed part in the source: equal stripes.", "err": "the stripes show only that both nerves supply it, not where.", "src": ["repo"]},
    # Q521: the scalenes / longus colli take the upper levels from the cervical plexus and the lower ones from the brachial-plexus roots; the
    # colour showed only the second (the 'to scalenes and prevertebrals' chip marked them, the colour did not show it)
    **{k: {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("cervical", "cervical_plexus_to_scalenes_and_prevertebrals", "Cervical plexus, direct branches (C3-C4)"),
                                                                     nv("cervical", "brachial_roots_to_scalenes_and_longus_colli", "Brachial-plexus roots, direct branches (C5-C8)")]}],
           "rule": "two nerves, no fixed part in the source: equal stripes.", "err": "the stripes show only that both nerves supply it, not where.", "src": ["repo"]}
       for k in ("scalenus_anterior", "scalenus_medius", "longus_colli")},
    # Q539: was equal stripes of both nerves on the whole muscle (and on the tendinous arch). The nerve to levator ani supplies every part; a pudendal share is contested
    "levator_ani": {"split": "mesh", "parts": [
        {"id": "iliococcygeus", "label": "Iliococcygeus", "structures": ["zan_iliococcygeus_muscle"], "nerves": [LAN]},
        {"id": "pubococcygeus", "label": "Pubococcygeus", "structures": ["zan_pubococcygeus_muscle"], "nerves": [LAN], "variant": PUDC},
        {"id": "puboanalis", "label": "Puboanal part", "structures": ["zan_pubo_analis_muscle"], "nerves": [LAN], "variant": PUDC}],
        "rule": "nerve to levator ani = the solid colour; the contested pudendal supply = thin stripes on pubococcygeus and on the puboanal part (read with pubococcygeus: our reading). Iliococcygeus has no stripes: its main supply was direct S3 / S4 branches in 11 of 17 cadavers (Grigorescu 2008).",
        "err": "the stripes show only that some dissections found a pudendal supply, not where or how much.", "src": ["barber2002", "grigorescu2008", "wallner2008"]},
    "quadratus_lumborum": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("intercostal", "outside:thoracic", "Subcostal n. (T12)"), nv("lumbar", "@lumbar", "Lumbar plexus, direct branches (L1-L3)")]}],
        "rule": "two nerves, no fixed part in the source: equal stripes.", "err": "the stripes show only that both nerves supply it, not where.", "src": ["repo"]},
    "trapezius": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("accessory", None, "Accessory n. (CN XI), motor")],
        "sensory": {**nv("cervical", None, "Cervical plexus C3-C4"), "text": "proprioceptive fibres only, not motor", "src": ["repo"]}}],
        "rule": "motor nerve = the solid colour; the proprioceptive supply = thin stripes.", "err": "the stripes show only that the second supply exists, not where.", "src": ["repo"]},
    "sternocleidomastoid": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("accessory", None, "Accessory n. (CN XI), motor")],
        "sensory": {**nv("cervical", None, "Cervical plexus C2-C3"), "text": "proprioceptive fibres only, not motor", "src": ["repo"]}}],
        "rule": "motor nerve = the solid colour; the proprioceptive supply = thin stripes.", "err": "the stripes show only that the second supply exists, not where.", "src": ["repo"]},
    "teres_major": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("lower_subscapular_n", "lower_subscapular_n", "Lower subscapular n.")]}], "single": True},
    "lumbricals_foot": {"parts": [{"id": "l1", "label": "1st lumbrical", "nerves": [nv("tibial", "medial_plantar_n", "Medial plantar n. (tibial)")]}], "single": True,
        "rule": "this page's mesh is the 1st lumbrical only (it ends at the second toe), so it takes the medial plantar n.; the 2nd-4th (lateral plantar n.) are not modelled.",
        "err": "read from the mesh's position; the source mesh does not number it.", "src": ["repo"]},
    "semitendinosus": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("sciatic", "tibial_n", "Sciatic n., tibial division")]}], "single": True},
    "semimembranosus": {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [nv("sciatic", "tibial_n", "Sciatic n., tibial division")]}], "single": True},
}
VAR = "the usual nerve = the solid colour; the variant = thin stripes over the whole muscle."
VERR = "the stripes show only that the variant exists, not where in the muscle."
for _k, _main, _v in (
    ("abductor_pollicis_brevis", MED, {**UL, "pct": 80, "text": "a branch of the ulnar n. to the deep head in 32 of 40 hands (80 %)", "src": ["xie2013"]}),
    ("opponens_pollicis", MED, {**UL, "pct": 82.5, "text": "an ulnar branch into the distal third in 33 of 40 hands (82.5 %)", "src": ["xie2013"]}),
    ("brachialis", nv("musculocutaneous", "musculocutaneous_n", "Musculocutaneous n."),
     {**nv("radial", "radial_n", "Radial n."), "pct": 81.6, "text": "a radial branch, mostly to the inferolateral part, in 81.6 % (76 cadavers)", "src": ["mahakkanukrauh2002"]}),
    # Q541: was two equal nerves with roots C8-T1; the usual supply is the medial pectoral n. (C8-T1), the C7 share through the loop is contested
    ("pectoralis_minor", MPN, {**LPN, "pct": None, "text": "C7 fibres of the lateral (middle) pectoral n. through the loop between the two pectoral nerves (ansa pectoralis), in every one of 29 plexuses (Aszmann 2000); a review gives the medial pectoral n. alone (Porzionato 2012): contested", "src": ["aszmann2000", "porzionato2012"]}),
    ("pectineus", nv("femoral", "femoral_n", "Femoral n."),
     {**nv("obturator", "obturator_n", "Obturator / accessory obturator n."), "pct": None, "text": "variant reported (no percentage in our source)", "src": ["repo"]}),
):
    MUSCLES[_k] = {"parts": [{"id": "all", "label": "Whole muscle", "nerves": [_main], "variant": _v}], "rule": VAR, "err": VERR, "src": ["repo"]}

LIMB = {"upper_limb", "lower_limb", "sole"}


# ---------- geometry ----------
def weld(V, F):
    u, inv = np.unique(np.round(V, 1), axis=0, return_inverse=True)
    inv = inv.ravel()
    n, lab = P.components(u, inv[F])
    return n, lab[inv]


def long_axis(V, group):
    """Unit vector running cranial -> caudal: proximal -> distal (principal axis) for a limb muscle, straight down for a trunk / head muscle."""
    if group not in LIMB:
        return np.array([0.0, -1.0, 0.0])
    C = V - V.mean(0)
    a = np.linalg.svd(C, full_matrices=False)[2][0]
    if abs(a[1]) >= 0.3:
        return a * (-1 if a[1] > 0 else 1)
    return a * (1 if a[2] > 0 else -1)            # the sole (and nearly level bellies): heel -> toes


def section(V, F, a, T, at):
    """Chord length of the cross-section at `at` along the axis `a`, on a grid over the transverse direction T."""
    h, x, y = V @ a - at, V @ T, V @ np.cross(a, T)
    segs = []
    for t in F:
        c = [(i, j) for i, j in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])) if (h[i] > 0) != (h[j] > 0)]
        if len(c) == 2:
            p = []
            for i, j in c:
                f = h[i] / (h[i] - h[j]); p.append((x[i] + f * (x[j] - x[i]), y[i] + f * (y[j] - y[i])))
            segs.append(p)
    if len(segs) < 3:
        return None
    A = np.array(segs)
    g = np.linspace(A[:, :, 0].min(), A[:, :, 0].max(), 161); g = (g[1:] + g[:-1]) / 2
    ch = np.zeros(len(g))
    for i, q in enumerate(g):
        m = (A[:, 0, 0] > q) != (A[:, 1, 0] > q)
        B = A[m]
        if len(B) >= 2:
            f = (q - B[:, 0, 0]) / (B[:, 1, 0] - B[:, 0, 0]); ys = np.sort(B[:, 0, 1] + f * (B[:, 1, 1] - B[:, 0, 1]))
            ch[i] = (ys[1::2] - ys[:len(ys) // 2 * 2:2]).sum()
    return g, ch


def gaps(g, ch):
    """Empty stretches between the pieces of a section, as (start, end), narrow noise ignored."""
    out, i = [], 0
    while i < len(g):
        if ch[i] <= 0:
            j = i
            while j + 1 < len(g) and ch[j + 1] <= 0:
                j += 1
            if i > 0 and j < len(g) - 1 and g[j] - g[i] > 0.8:
                out.append((g[i], g[j]))
            i = j
        i += 1
    return out


def smooth(c):
    return np.convolve(np.pad(c, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")


def curve(kind, V, F, a, lo, hi, sgn, body, side):
    """Border offsets along T at N_ST stations; part 0 lies at the lower offsets."""
    st = np.linspace(0, 1, N_ST)
    if kind == "half":
        T = np.array([sgn, 0, 0.0]); T = T - (T @ a) * a; T /= np.linalg.norm(T)         # medial -> lateral
        c, four = np.full(N_ST, np.nan), False
        for i, u in enumerate(st):
            s = section(V, F, a, T, lo + (hi - lo) * min(0.985, max(0.015, u)))
            if s is None:
                continue
            g, ch = s; k = np.cumsum(ch); mid = g[np.searchsorted(k, k[-1] / 2)]; G = gaps(g, ch)
            if len(G) == 3:                                                               # four tendons: between the 2nd and the 3rd
                c[i] = (G[1][0] + G[1][1]) / 2; four = True
            elif not four:                                                                # past the shortest tendon's end the last border holds
                c[i] = mid
        ok = ~np.isnan(c); c = smooth(np.interp(st, st[ok], c[ok]))
        return T, c
    if kind == "am":
        T = np.array([sgn, 0, 0.6]); T = T - (T @ a) * a; T /= np.linalg.norm(T)          # postero-medial -> antero-lateral
        X = np.array([sgn, 0, 0.0]); X = X - (X @ a) * a; X /= np.linalg.norm(X)
        c = np.full(N_ST, np.nan)
        for i, u in enumerate(st):
            if u < 0.4 or (i and np.isnan(c[i - 1]) and not np.isnan(c[:i]).all()):          # the hiatus only: one unbroken run of open sections
                continue
            s = section(V, F, a, X, lo + (hi - lo) * min(0.985, u)); G = gaps(*s) if s else []
            if G:
                m = max(G, key=lambda q: q[1] - q[0]); d = (m[0] + m[1]) / 2               # the hiatus, measured medial -> lateral, on T at the tendon's depth
                near = np.abs(V @ a - (lo + (hi - lo) * u)) < 12
                z = (V[near & (V @ X < d)] @ T).max(); z2 = (V[near & (V @ X > d)] @ T).min()
                c[i] = (z + z2) / 2
        k = np.flatnonzero(~np.isnan(c)); first, last = k[0], k[-1]
        c[last + 1] = c[last]; c[last + 2:] = (V[V @ a > lo + (hi - lo) * st[last]] @ T).max() + 5                    # below the lateral part: the cord only
        it = np.asarray(body.lm("ischial_tuberosity", side)); u0 = max(0.0, (it @ a - lo) / (hi - lo))
        top = it @ T + 10.0                                                               # the lateral side of the tuberosity, 1 cm from its landmark
        c[:first] = np.interp(st[:first], [u0, st[first]], [top, c[first]])
        return T, c
    if kind in ("sup", "low"):
        raise ValueError(kind)


def level(kind, V, F, frac):
    """A straight horizontal border: part 0 above, part 1 below."""
    y = V[:, 1]
    if kind == "low":
        return y.min() + (y.max() - y.min()) * frac
    t = V[F]; ar = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1); m = t.mean(1)[:, 1]
    o = np.argsort(m); k = np.cumsum(ar[o]); return float(m[o][np.searchsorted(k, k[-1] / 2)])


def splits(page, d, data):
    W = P.G.load_zan(Path(d) / "index.html")
    P.LMS.clear(); P.LMS.update(json.loads(S.DATA.read_text(encoding="utf-8"))["landmarks"])
    body = P.Body(W)
    res = {}
    for k, m in data["muscles"].items():
        ids = [i for i in m["structures"] if i in W]
        spec = MUSCLES.get(k)
        nr = max([len(m["roots"]["adopted"])] + [len(p.get("roots", [])) for p in (spec or {}).get("parts", [])])
        if nr < 2 and (not spec or spec.get("single")):
            continue
        for sd in ("r", "l", None):
            S_ = [i for i in ids if (i[-2:] if i[-2:] in ("_l", "_r") else None) == ("_" + sd if sd else None)]
            if not S_:
                continue
            allV = np.concatenate([W[i]["v"] for i in S_]); a = long_axis(allV, m["group"])
            for i in S_:
                V, F = W[i]["v"], W[i]["f"]
                q = (V if (spec or {}).get("split") == "mesh" else allV) @ a; lo, hi = float(q.min()), float(q.max())
                e = {"a": [round(float(x), 4) for x in a], "lo": round(lo, 1), "hi": round(hi, 1)}
                kind = (spec or {}).get("split")
                if kind == "comp":
                    n, lab = weld(V, F)
                    big = [c for c in range(n) if (lab == c).sum() > 40]
                    assert len(big) == len(spec["parts"]), (k, i, len(big))
                    mean = {c: V[lab == c].mean(0) for c in big}
                    keyf = {"z": lambda c: mean[c][2], "lateral": lambda c: -abs(mean[c][0]), "big": lambda c: -(lab == c).sum()}[spec["order"]]
                    rank = {c: j for j, c in enumerate(sorted(big, key=keyf))}
                    for c in range(n):
                        if c not in rank:                        # a stray scrap belongs to the nearest piece
                            rank[c] = rank[min(big, key=lambda b: np.linalg.norm(V[lab == b] - V[lab == c].mean(0), axis=1).min())]
                    e["lab"] = "".join(str(rank[c]) for c in lab)
                elif kind in ("half", "am"):
                    sgn = 1.0 if V[:, 0].mean() > 0 else -1.0
                    T, c = curve(kind, V, F, a, lo, hi, sgn, body, sd)
                    u = np.clip((V @ a - lo) / (hi - lo), 0, 1); off = V @ T - np.interp(u, np.linspace(0, 1, N_ST), c)
                    e["T"] = [round(float(x), 4) for x in T]; e["c"] = [round(float(x), 1) for x in c]; e["w"] = round(float(np.abs(off).max()), 1)
                    e["share"] = round(float((off < 0).mean()), 3)
                elif kind in ("sup", "low"):
                    y = level(kind, V, F, spec.get("frac")); e["T"] = [0, -1, 0]; e["c"] = [round(-y, 1)] * 2
                    e["w"] = round(float(np.abs(V[:, 1] - y).max()), 1); e["share"] = round(float((V[:, 1] > y).mean()), 3)
                elif kind == "mesh":
                    b = i[:-2]; e["part"] = next(j for j, p in enumerate(spec["parts"]) if b in p["structures"])
                res[i] = e
    return {"schema": "nmsk.innervation.splits.v1", "round": "Q480", "page": page, "structures": res}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__); return 2
    rec = {"schema": "nmsk.innervation.levels.v1", "round": "Q480",
           "convention": "Which nerve or root supplies a muscle is from the cited records. Where the border between two parts runs on this mesh, the equal root bands and the stripes are our drawing rules, not measured territories.",
           "band_rule": "Roots: equal bands along the muscle, the more cranial root at the proximal (upper) end; every adopted root has one band. Nerves are never shown at this level.",
           "border": BORDER, "sources": SOURCES, "sub_nerves": SUB, "node_colours": NODE, "groups": GROUPS, "muscles": MUSCLES}
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for page, d in zip(S.PAGES, sys.argv[1:]):
        data = S.build(page)
        two = [k for k, m in data["muscles"].items() if len(m["trunks"]) > 1]
        miss = [k for k in two if k not in MUSCLES]
        assert not miss, f"two-trunk muscles without a rule: {miss}"
        g = splits(page, d, data)
        Path(str(GEO).format(page=page)).write_text(json.dumps(g, separators=(",", ":")) + "\n", encoding="utf-8")
        print(page, len(g["structures"]), "structures;", {i: e["share"] for i, e in g["structures"].items() if "share" in e and i.endswith("_r")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
