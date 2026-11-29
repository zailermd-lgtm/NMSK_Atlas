# Q401 — the SKIN's shoulder / axilla pose weights (Base · Male / Base · Female)

Owner, 2026-11-29: "OK. Proceed." (continuation of "everything that belongs under the skin must be under the skin"). Base
pages only; frozen pages untouched; no template / viewer change; `build/` not written.

**Verdict: no rig change.** The diagnosis below shows the shoulder skin IS bound unlike the tissue under it, and a sourced rule
(skin follows the bone / muscle directly under it) clears most of what leaves the skin in **abduction** — but every form of it
that was measured makes **shoulder flexion 120°** worse, on both pages, by more than the round's guard allows (no state worse
than Q400 by > 2 vertices / 5 % or > 0.25 mm unless documented). The best variant (Base·M) would have lowered the residuals
499 → 484 while making 45 (state, structure) entries worse, several by 5–11 mm. Not published. Both pages still print
`Q394_UNDER_SKIN_FAIL` (undocumented 0) with the Q400 numbers. The cause, measured, is in section 3; the remedy needs a rig
element, not other weights (section 5).

Tools (`scripts/anatomy/q401/`): `diag_q401.py` (diagnosis), `skin_rig_q401.py` (the rule; writes a rig), `skin_stretch_q401.py`
(skin tear / fold guard). Data: `data/derived/Q401_diag_<page>.json`, `data/derived/Q401_skin_variants.json` (every variant,
per state). Sources: `docs/SOURCES.md`, section "Q401".

## 1. Diagnosis (Q400 pages, Q400 rig, Q400 test)

For every structure outside in `sh_abd`, `sh_flex`, `arm_elbow`, `trunk`: the skin over each outside vertex at rest (closest
inner-sheet point), the travel of that skin point vs the vertex, and the bone-group weights of each (`diag_q401.py`).

| page / state | where | skin weights over it | weights of the structure | relative travel |
|---|---|---|---|---|
| M sh_flex | basilic / brachial vessels, coracobrachialis, clavipectoral fascia, arm fat under the anterior-arm / deltoid skin | humerus 0.69–0.81, trunk 0.12–0.43 | humerus 0.92–0.99 | 16–40 mm (97 mm basilic R) |
| M sh_abd | scapular (spinal) part of deltoid, 8 mm out | humerus 0.48, scapula 0.43 (deltoid region skin) | humerus 0.95 | 6 mm |
| M sh_abd | latissimus dorsi L, 14.6 mm | trunk 0.75 (lateral thorax) | humerus 0.34, trunk 0.63 | 75 mm |
| F sh_abd | teres major L / R 29 mm, latissimus R 32 mm | scapula 0.85–0.87 / trunk 0.66 (lateral thorax) | humerus 0.67–0.69 / 0.16 | 47–99 mm |
| F sh_flex | latissimus R 39 mm, teres major R 29 mm, coracobrachialis, brachial a. | humerus 0.35–0.84 | humerus 0.66–0.98 | 27–107 mm |

There is no axillary skin piece: the axilla is covered by the lateral-thorax piece (trunk-bound, 0.82–0.85) and the arm pieces
(humerus 0.88–0.92), welded along their border (9 coincident vertices per side, Base·M). So **the skin is the wrong one** in the
sense the brief asks: over the deltoid, the arm and the posterior axillary fold it follows other bones than the tissue under it.

Screenshots (live pages = `regen/q400`, `$S/q401/shots/before/`): Base·M flexion 120° — the axillary skin collapses into the body
on both sides and the axillary contents show; Base·F abduction 90° — latissimus / teres major (red) through the lateral thorax.

## 2. The rule tried (`skin_rig_q401.py`)

Anatomy: the skin is carried by the superficial fascia over the deep fascia of the muscle under it; in motion capture the
skin / soft-tissue artefact over the shoulder is mostly a rigid motion of the skin with the tissue under it (Blache 2017), up to
8.7 cm over the scapula (Duprey 2017), and acromion skin markers fail above 90° elevation (Brochard 2011); the floor of the axilla
is the axillary fascia, continuous medially with the serratus fascia and laterally with the fascia of the arm, and tents in
abduction (Mannan, PDF p. 131); the folds are pectoralis major (front) and latissimus + teres major (back) (p. 140).

Rule: a skin vertex takes the weights of the nearest bone / muscle layer under it (24 nearest donor vertices, exp(−(d − d_min)/6 mm);
muscle weights from the rig BEFORE the skin-follow rounds Q398 / Q400, i.e. the muscles' own binding), blended in round each
shoulder centre (full within 140 mm, none beyond 230 mm; ×1.6 below the shoulder, ×1.3–1.8 towards the midline), six Laplacian
steps over the welded skin surface (coincident border vertices are one node, so no seam opens); the subcutaneous fat in the
region (fat_subcut_*, soft_unlabelled_upper_arm_*) takes the depth blend of skin and muscle. The rule reproduces itself byte for
byte (`skin_rig_q401.py` = the evaluated variant t3:g1).

## 3. Numbers (regional census: tested structures within 320 mm of a shoulder; structures / vertices outside / deepest mm)

Base · Male (`Q401_skin_variants.json`):

| variant | sh_abd | sh_flex | arm_elbow | trunk | neck flex-rot | neck ext-lat |
|---|---|---|---|---|---|---|
| Q400 (published) | 30 / 1615 / 16.3 | 81 / 6792 / 27.6 | 43 / 1172 / 9.0 | 30 / 348 / 17.1 | 16 / 336 / 4.9 | 10 / 153 / 4.9 |
| muscle / bone only, round region | 22 / 1165 / 10.6 | 73 / 7997 / 27.0 | 41 / 1166 / 9.1 | 33 / 382 | 19 / 383 | 12 / 135 |
| + fat layer (all fat, lymph) | 24 / 841 / 9.9 | 74 / 8017 / 27.0 | 43 / 1014 | 30 / 318 | 19 / 385 | 11 / 133 |
| **t3:g1** (ellipsoid region, subcut fat only) | 25 / 1076 / 12.2 | 71 / 6768 / 27.4 | 42 / 1142 / 9.0 | 32 / 386 | 15 / 360 | 10 / 145 |
| deltoid skin only | 28 / 1325 / 16.0 | 79 / 7479 / 30.2 | 43 / 1151 | 31 / 374 | 16 / 336 | 10 / 155 |
| lateral thorax only | 26 / 1831 / 12.4 | 77 / 7898 / 29.3 | 41 / 1194 | 31 / 380 | 16 / 336 | 10 / 155 |
| arm skin only | 29 / 1603 / 11.9 | 84 / 8779 / 29.9 | 41 / 1209 | 30 / 378 | 16 / 336 | 10 / 155 |
| g1 + census-guided take-back (1 step) | 29 / 1841 / 16.0 | 85 / 8604 / 31.8 | 43 / 1219 | 31 / 376 | 16 / 336 | 10 / 155 |

t3:g1 on the whole page, 8 states (`verify_under_skin_q394.py --rig`): residuals **499 → 484** (≥ 0.5 mm 358 → 341); sh_abd
60 / 2067 / 16.3 → 55 / 1528 / 12.2; sh_flex 109 / 7241 → 99 / 7217; arm_elbow 77 / 1673 → 76 / 1643; trunk 60 / 899 → 62 / 937;
rest / hips unchanged. Cleared: scapular deltoid in abduction (105 + 102 vertices → 0), clavicular deltoid L in flexion (86 → 0),
teres major / latissimus / triceps long head halved in flexion. **Made worse: 45 entries**, among them sh_flex
soft_unlabelled_thorax 15.3 → 26.7 mm, lateral axillary nodes L / R 0 → 10.8 / 11.8 mm, deltoid fascia R 7.5 → 13.9, fat_subcut_thorax
11.7 → 21.1, scapular deltoid L / R 2.6 → 7.7 (all listed in `Q401_skin_variants.json`). Skin guard (`skin_stretch_q401.py`): OK —
largest edge stretch at flexion 120° 60.6 → 51.2, 99.9th percentile 24.9 → 15.7, folded faces 207 → 176, seam gaps unchanged.

Base · Female (regional; F's skin lies up to 34 mm above the nearest muscle — breast, flank):

| variant | sh_abd | sh_flex | arm_elbow | trunk |
|---|---|---|---|---|
| Q400 (published) | 55 / 1909 / 32.2 | 88 / 6049 / 39.3 | 61 / 1789 / 27.1 | 36 / 898 / 6.8 |
| muscle / bone only, round region | 34 / 1260 / 24.2 | 95 / 9720 / 42.2 | 54 / 1726 / 17.8 | 42 / 1574 / 8.6 |
| ellipsoid + subcut fat, skin > 15 mm above muscle kept | 37 / 1102 / 32.0 | 89 / 7487 / 40.0 | 57 / 1749 / 28.1 | 38 / 905 / 7.0 |
| same, half strength | 41 / 1467 / 46.1 | 86 / 7426 / 39.3 | 57 / 1812 / 28.1 | 36 / 906 / 6.9 |
| deltoid skin only | 47 / 1446 / 31.9 | 92 / 7391 / 39.6 | 58 / 1825 / 28.1 | 37 / 909 / 6.7 |
| lateral thorax only | 43 / 1802 / 32.0 | 85 / 7162 / 39.3 | 58 / 1849 / 28.1 | 36 / 908 / 7.0 |

In abduction the rule clears latissimus L / R (30.8 / 32.2 → 1.3 / 4.7 mm), teres major (29 → 0), scapular deltoid (12.5 → 0.8–1.4);
in flexion every variant adds 1100–3700 vertices: with the deltoid skin following the deltoid, the front of the shoulder
(cephalic v. 9 → 17 mm, clavicular deltoid and its fascia, coracobrachialis, biceps, arm fat) leaves in flexion.

## 4. Why one weight set cannot do both (measured)

- Partial regions are worse in flexion than the whole rule (deltoid only 7479, thorax only 7898, arm only 8779 vs whole 6768
  vs Q400 6792 vertices, Base·M): wherever the new field meets the old one the two sheets of tissue move apart.
- A census-guided take-back (skin nodes over a structure that came out more are returned to the old weights within 30 mm)
  made it worse at the first step (sh_flex 6774 → 8604): patchy weights are worse than either field.
- What comes out in flexion with the rule is what lies between the axillary skin and the chest wall (axillary nodes, the
  thoracic soft tissue, fat_subcut_thorax) — the skin that now follows latissimus / teres / pectoralis leaves them; what comes
  out with the old weights is what lies between the arm skin and the humerus. The blend (dual quaternion, one weight set per
  vertex) interpolates one rotation between trunk and humerus; at 120° the concave side of the axilla collapses towards the joint
  in either binding (screenshot `q401_Mg1_flex120_skin_front.png` = `q401_Mbefore_flex120_skin_front.png` at the axilla).

## 5. Open list (numbered, with reasons)

1. Shoulder flexion 120° (Q400: M 109 / F 119 structures to 27.6 / 39.3 mm) — unchanged. Needs a rig element that a per-vertex
   weight cannot give: e.g. an axillary helper segment driven at a fraction of the shoulder angle, or pose-space correctives for
   the axillary skin. That is a change in `viewer/pose` (fk + blend) and the rig format; not done (no template / viewer change
   in this round).
2. Shoulder abduction (M 60 / F 87 structures; F latissimus R 32 mm, teres major 29 mm) — the rule clears it (above) but only
   together with item 1; adopt when item 1 exists, re-measured from scratch.
3. F fat_subcut_thorax 6.7 mm at rest, toe dorsal digital veins ≤ 3.9 mm, alar cartilage ≤ 0.9 mm — not changed. The nose:
   the model's soft-tissue cover over the major alar cartilage is median 0.5–1.6 mm (p5 negative) where CT / ultrasound put the
   lower-third nasal skin at 3.2–3.7 mm (Alharethy 2018) and the tip at 3.7–4.0 mm (Mohebbi 2021): a sourced thickening would move
   the nasal skin out by 2–3 mm over the whole ala (a change of the face's shape) — left for a decision.
4. The Q400 structure skin-follow pass at ≥ 2 mm (dropped in Q400; `rig_q400.py --min-mm 2`) was started on both pages and
   stopped unfinished: ~2 h per worker on Base·M (51 + 50 structures), several hours on Base·F (latissimus / teres / fascia take
   ~5 min each). Partial log: Base·M 9 structures kept of the first 30 tried (none written). Next: run it with 4 workers per page.

## Guards
- No rig, page or geometry change: q384 / q388 / attachments are unchanged by construction (not re-run on an unchanged page).
- `skin_stretch_q401.py` on the evaluated Base·M rig: Q401_SKIN_STRETCH_OK (numbers above).
- Exclusion list unchanged; the test unchanged.
