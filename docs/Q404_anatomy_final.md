# Q404 — finishing the anatomy at rest and in motion (Base · Male / Base · Female)

Owner, 2026-11-30: "I want to finish the project already. Work in parallel on finishing the anatomy including in motion …"
(decisions delegated). Base pages only; frozen pages untouched; `build/` not written. Worked on private copies of the Q403 pages
(live Base·M v118 / Base·F v115).

**Verdict: adopted, partial.** The Base·F axilla tear is closed — it was a binding error, not a skin shape — and every skin seam of
both bodies now poses as one sheet. Elbow, knee and hip get pose-space correctives, which cover what came out through the skin there.
Both pages still print `Q394_UNDER_SKIN_FAIL` (residuals deeper than 0.5 mm remain, all on the open list, undocumented 0).
Residuals: **Base·M 402 → 362, Base·F 471 → 407**; the q384 browser verifier drops from 11 to 8 '!!' lines on Base·F. Biggest changes: knee/hip state M 1926 → 505 and F 2096 → 574 vertices;
elbow state M 898 → 566 and F 1010 → 469; F shoulder flexion 120° deepest 25.4 → 14.2 mm. The numbered open list is in section 6.

## 1. The Base·F axilla tear and every skin seam (`scripts/anatomy/q404/seam_weights_q404.py`)

**Cause (measured).** The skin is ~250 region meshes whose border vertices coincide exactly (Q334). The pose rig gave every piece
its own weights, and at 1153 (F) / 1145 (M) of the 6493 / 4668 seam groups the coincident vertices had different weights. In a pose
they went to different places, so the seam opened. On Base·F, at lateral thorax | posterior arm, four vertex pairs per side were
bound to T6 / T7 on the thorax piece and to the humerus on the arm piece, and they parted by 150–260 mm in abduction / flexion.
That was the "skin tear in the axilla". The pushing corrective of Q403 could not close it. The same mismatch, smaller, is behind
the seams on the toes / finger bases, wrist and ankle.

**Rule** (a display rule; the technique is weight smoothing for skinning, Baran & Popović 2007 and Jacobson et al. 2011, in
`docs/SOURCES.md`):
1. Every seam group gets ONE weight vector: the mean of its members. Each piece carries its own change (mean − own) into its
   interior with a fade, `R = 8 + 40 × |ΔW|` mm, interpolated from its seam vertices; seams that already agreed are anchors with no
   change.
2. Where a seam TORE (members differ by L1/2 > 0.3), the weights of every skin vertex within `rz` mm are solved again as a harmonic
   field over the welded skin: all pieces, coincident vertices as one node, edge weight 1 / length, and the vertices just outside
   the zone fixed.
3. Clip at 0, renormalise, then the viewer's 3-influence quantisation. Every member of a group has the same vector, so all members
   pose to one point.

Per page (measured):
- **Base·F:** `--rz 40 --fix lateral_region_of_thorax`. The thorax keeps its weights and the arm adapts. A symmetric solve put
  humerus weight into the thorax and folded it: lateral-thorax folded faces in flexion went 111 → 197.
- **Base·M:** `--rz 60 --skip "epigastric|umbilical|hypogastric|occipital|posterior_region_of_neck"`. Re-binding those seams
  uncovered tissue in the trunk state (fat_subcut_abdomen 51 → 542 vertices) and in neck extension (occipital nerves 0 → 251). The
  skipped seams stay as they were.

Variants tried for F, as folded faces of the shoulder pieces in abd 90 / flex 120:

| variant | abd 90 | flex 120 | note |
|---|---|---|---|
| Q403 | 207 | 471 | |
| mean + fade only | 408 | 700 | |
| r1 80 / 140 | worse | worse | |
| harmonic rz 30 / 60 / 90 / 130 | 163 / 136 / 198 / 141 | 547 / 541 / 1406 / 627 | |
| rz 60 with the thorax fixed | 223 | 464 | |
| **rz 40 with the thorax fixed (chosen)** | 216 | 487 (guard pose) | |

Seam gaps (`skin_stretch_q401.py`): **F abd 90 200.8 → 0.73, abd 120 262.1 → 0.14, arm/elbow 184.5 → 0.14 mm**. The flex 120 gap
of 1.41 mm is at the face and was there before. On M the seam gaps are unchanged (≤ 1.42 mm, in skipped / face seams).
Screenshots, Base·F flexion 120 axilla R: the large window onto the axillary muscles (Q403) is closed (`$S/q404/shots/before`
vs `$S/q404/shots/e1`, `q404_F*_flex120_skin_axillaR.png`).

## 2. Rest-pose leftovers (`scripts/anatomy/q404/fix_q404.py --push --no-digit`)

`fix_q400.py`'s candidates, guards and eight-state acceptance are unchanged. The only addition is Q403's `push`, opened to tubes and
soft tissue: only the vertices the test calls outside move in along the outer-skin normal, to 0.2 / 0.4 / 0.8 mm under it, and their
neighbours follow at 0.3 mm per mm. "Q404:" badges go on the cards of the structures it changed.

**Written:**
- **M (8):** fat_deep_foot_l/r, fat_deep_pelvis, fat_subcut_pelvis, dorsal digital arteries / veins of foot L, plantar digital veins
  L/R.
- **F (9):** fat_deep_foot_r, fat_subcut_abdomen, fat_subcut_pelvis, crural fascia L, dorsal digital veins of hand L/R, plantar
  digital veins L/R, proper plantar digital arteries R.

**Refused by the guards (open):**
- M testicular veins: 11–14 % of faces turned.
- M dorsal digital branches of the superficial fibular n. R: no gain.
- M transverse cervical nn., dorsal fascia of hand L, soft_unlabelled_neck: volume / bone.
- F supratrochlear nodes, lesser occipital n. R: volume > 7 %.
- F soft_unlabelled_thigh_l (vulvar).

Rest (structures / vertices / deepest): **M 34 / 471 / 3.9 → 33 / 414 / 3.9, F 41 / 366 / 3.2 → 37 / 279 / 3.2.**

## 3. Pose-space correctives for elbow, knee and hip (`scripts/anatomy/q404/psd_q404.py`)

Q403's sample rule ("keep the cover": skin out over what is outside, then structures in), storage and seam averaging are reused
for more joints. Technique: Lewis, Cordner & Fong 2000; the grids and rules are this project's convention.

- **Elbow, knee:** one coordinate (flexion). Nodes at rest, 45, 90, 120 and the upper limit, linear between them. Stored in
  `rig.correctives_1d` (single row, `gy = [0]`). `pose.js` corAxis and `fk.py` cor_axis treat a one-value axis as constant;
  `fk.py cor_list` and `pose.js` read both lists (synced into both templates). `rig.correctives` keeps only two-dof joints, so its
  test contract is unchanged.
- **Hip:** flexion {rest, 45, 90, 132} × abduction {rest, 39}. There is no adduction row: both legs adducted alike would cross each
  other, which is a sampling artefact. Extension and adduction clamp to the rest row / column.
- **Region:** within 130 / 170 / 230 mm of the joint centre on that side. **Chain filter:** only tissue bound (weight ≥ 0.5) to
  the joint's parent segment or to its child segment and that segment's descendants. At rest the hands hang beside the thighs
  inside the hip's region, and without the filter the F elbow region took flank skin: 15 439 → 4211 entries after filtering.
- **Fold damp (per node):** the skin is posed at the node without and with the offsets. Around every newly folded face the offsets
  are scaled down along a 30 mm ramp: ×0.5 for 4 rounds, then ×0 for up to 8 rounds. All 38 node files converge to 0 newly folded
  faces. Without the damp, the new correctives added folded faces: M knee/hip +10, F elbow +21, F knee/hip +19.
- The shoulder corrective is **Q403's, unchanged**. The same damp applied to it lowered Base·M folds below Q402 (flex 120: 233 →
  189). But the screenshots showed MORE tissue through the axillary openings, and the census went to 410 residuals instead of 362.
  So it was not used.
- **Sizes:** M rig +242 KB (elbow 82, knee 57, hip 309 KB raw). F +477 KB. F page with the rig: **15,406,210 bytes** (limit
  15.6 MB).

## 4. Numbers

Q394 verifier, eight states; structures / vertices outside / deepest mm. Before = the Q403 pages.

| state | Base·M Q403 | Base·M Q404 | Base·F Q403 | Base·F Q404 |
|---|---|---|---|---|
| rest | 34 / 471 / 3.9 | 33 / 414 / 3.9 | 41 / 366 / 3.2 | 37 / 279 / 3.2 |
| sh_abd | 36 / 481 / 5.0 | 35 / 424 / 5.0 | 42 / 169 / 7.7 | 36 / 78 / 7.7 |
| sh_flex | 53 / 606 / 7.1 | 52 / 549 / 7.1 | 55 / 360 / 25.4 | 52 / 304 / 14.2 |
| arm_elbow | 60 / 898 / 9.0 | 43 / 566 / 6.2 | 69 / 1010 / 11.3 | 51 / 469 / 10.4 |
| hipknee | 77 / 1926 / 14.2 | 60 / 505 / 8.4 | 79 / 2096 / 14.4 | 56 / 574 / 7.0 |
| neck_flex_rot | 45 / 783 / 4.9 | 44 / 726 / 4.9 | 68 / 772 / 5.5 | 64 / 685 / 5.5 |
| neck_ext_lat | 39 / 600 / 4.9 | 38 / 543 / 4.9 | 53 / 473 / 4.0 | 49 / 386 / 4.0 |
| trunk | 58 / 866 / 17.1 | 57 / 809 / 17.1 | 64 / 983 / 6.5 | 62 / 909 / 6.5 |
| **residuals** | **402** | **362** (5 worse) | **471** | **407** (20 worse) |

Entries worse than on the Q403 page (> 2 % / 2 vertices more, or > 0.25 mm deeper; all on the open list with the reason):
- **M:** median cubital v. R in arm/elbow 0 → 0.4 mm, 1 vertex. Knee/hip: external oblique L 0.4 mm (1 v); palmar digital arteries
  L 0.3 mm; superficial epigastric v. L 2.1 → 2.5 mm (fewer vertices); soft_unlabelled_pelvis 2.0 → 2.7 mm (18 → 6 vertices).
- **F:**
  - Flexion 120: latissimus L 0 → 4.5 mm (2 v); biceps L 0.7 mm (8 v); basilic v. L 1.0 mm; investing abdominal fascia L 2.6 mm
    (1 v); MABC L 0.2 → 1.4 mm (1 v); brachial fascia L 0.8 → 0.9 mm. On the left arm, the arm skin that now bridges the closed
    tear lies closer over these.
  - Abduction 120: latissimus R 0 → 2.5 mm (1 v).
  - Knee/hip: fat_subcut_pelvis 359 → 58 vertices but 3.9 → 6.3 mm deep; soft_unlabelled_pelvis 37 → 23 vertices, 3.9 → 7.0 mm;
    fascia lata L 1.3 → 3.9 mm (13 → 1 v); hand fat / palmar aponeurosis ≤ 1.4 mm. The hand rests on the thigh, and the thigh
    skin moves under it.
  - Others ≤ 0.3 mm.

## 5. Guards

- **Fold / tear** (`skin_stretch_q401.py` four arm poses + `scripts/anatomy/q404/skin_stretch_q404.py`: elbows 120, knees 120,
  hips + knees 90, hips 120 / abd 30; before = the Q403 rig):
  - **Base·M OK in all eight**. Folded faces: abd 90 79 → 79, abd 120 119 → 119, flex 120 233 → 233, arm/elbow 52 → 51,
    elbow 17 → 16, knee 11 → 13, knee/hip 192 → 171, hip 120/abd 30 268 → 248.
  - **Base·F FAIL in three**:
    - abd 90: 218 → 227 folded faces (+9, the limit is +5).
    - flex 120: 475 → 487 (+12, the limit is +9).
    - hip 120/abd 30: 514 → 533 (+19). This pose lies between the hip grid's nodes, where the per-node damp does not reach.
    - The other poses are OK: abd 120 242 → 243, arm/elbow 85 → 86, elbow 21 → 19, knee 12 → 12, knee/hip 421 → 420.
  - The F arm-pose folds come from closing the tear: the arm skin now bridges 200–260 mm that were open. Judged as the trade.
- **Attachments** (`attach_q384.py`, 21 poses, posed with the correctives): lost 0 / 0 on both pages.
- **Nerves** (`verify_nerve_course_q388.py` on the Q404 geometry): Base·M 8 / Base·F 5 FAIL checks, the same checks as Q403.
- **Correctives on the page** (`scripts/anatomy/q404/verify_corrective_q404.py` = the Q403 verifier plus the knee/hip state and
  the elbows at 120). `Q403_CORRECTIVE_OK` on both pages: page = numpy port within 0.0001 mm in all five states, rest 16 / 16
  bit-identical, 0 non-finite vertices. The Q403 check "exactly one corrective per shoulder" now reads "the two shoulder
  correctives are present".
- **q384 browser pose verifier:** **Base·M 11 → 11**, the same FAIL lines as Q403 with identical numbers. **Base·F 11 → 8**: the
  three skin-gap lines (shoulder L 260 mm, shoulder R and elbow R 184 mm) are gone. The 8 left are the kinks and the sciatic
  length, with numbers identical to Q403.
- **Tests:** test_q241_*, test_q39*, test_q40*: 130 pass. The pre-existing rig-size test still fails: weight blob M 1182 → 1195,
  F 1356 → 1381 KB > 1000.

## 6. Open list (numbered, with reasons)

1. **F axilla folds, +9 / +12 folded faces in abd 90 / flex 120 over Q403** (fold guard FAIL). These come from closing the
   tear. Visible as jagged skin in the axillae of both bodies (the Q403 folds plus these). Damping the shoulder corrective
   reduced the folds but opened the windows wider (section 3), so it was not used. Next step: a fold-free solve of the shoulder
   corrective per node (a Laplacian / as-rigid-as-possible solve with the cover constraints), not a kernel splat.
2. **Windows in the axilla in flexion 120** (both bodies, smaller on F after the tear closed): muscle shows through openings that the
   parity / winding census does not count. Same cause as item 1.
3. **F hip 120 / abd 30: +19 folded faces** between the hip grid's nodes. The per-node damp does not cover poses between nodes.
   Next step: damp at the cell centres too.
4. **Damping costs cover.** Knee/hip and elbow states with damped correctives: M 505 / 566 vertices, against 182 / 412 undamped. F
   pelvic fat: fewer vertices out but deeper (6.3 / 7.0 mm).
5. **q384 kinks, unchanged** (11 lines, Base·M identical): biceps +139…156°, cephalic +47…53°, brachial a. +38…40° at elbow 120°;
   sciatic length +15…16 %; Base·M femoral a. / v. −12 / −13 %. No sourced rule was found that this round could apply without
   loosening a threshold. The elbow corrective moves only what is outside the skin, not the tube centrelines.
6. **Nerves, unchanged** (q388 M 8 / F 5): obturator in muscle; lower plexus roots; sciatic at the lesser trochanter 25.9–26.9 mm
   (limit 25; Q388 found no free space); median nerve inside biceps (M). These need a sourced re-route, not done this round.
7. **Rest leftovers the guards refused** (section 2). Also M toe veins L still 3.9 mm (17 v), M sup. fibular digital R 2.4 mm, and
   M testicular veins 1.1 mm (127 / 131 v).
8. **Q379 chest items, not worked:** sternal crease, lower-edge band, inner axilla sheet, deltoid corner pair, right axillary fold.
   These are a geometry re-fit of the Base·F chest skin.
9. **Seams left as they were on Base·M** (epigastric | umbilical, occipital | posterior neck): binding them as one sheet uncovered
   tissue in the trunk and neck states. They still part by ≤ 1.4 mm in poses.
10. **Q394_UNDER_SKIN_OK is not reached:** M 362 / F 407 residuals, about 200 of them ≥ 0.5 mm. The deepest are trunk-flexion
    rectus abdominis M 17.1 mm and F shoulder flexion teres major 14.2 mm. All are on the open-defect lists with reasons.
11. Kidneys and small bowel (no usable real source, owner's call); the rig-size test (pre-existing).

## Reproduce

    S=<scratch>; P=<page copy of the Q403 page>
    python3 scripts/anatomy/q404/seam_weights_q404.py --page-dir $P/viewer_base_female --rig RIG_Q403_F --out W_F --rz 40 --fix lateral_region_of_thorax
    python3 scripts/anatomy/q404/seam_weights_q404.py --page-dir $P/viewer_zan_atlas --rig RIG_Q403_M --out W_M --rz 60 --skip "epigastric|umbilical|hypogastric|occipital|posterior_region_of_neck"
    python3 scripts/anatomy/q404/fix_q404.py --page-dir $P/<dir> --cur-census V_Q403.json --rig RIG_Q403 --only <ids> --push --no-digit --write
    python3 scripts/anatomy/q404/psd_q404.py nodes --joint elbow|knee|hip --page-dir $P/<dir> --rig W --out NODES_<joint>
    python3 scripts/anatomy/q404/psd_q404.py damp  --joint <joint> --page-dir $P/<dir> --rig W --nodes-dir NODES_<joint> --out DAMPED_<joint>
    python3 scripts/anatomy/q404/psd_q404.py build --joint elbow,knee,hip --page-dir $P/<dir> --rig W --nodes-dir DAMPED_elbow,DAMPED_knee,DAMPED_hip --out data/anatomy/pose_rig_<key>.json
    python3 scripts/anatomy/q404/open_list_q404.py --before V_Q403.json --after V_Q404.json --page <dir>
    python3 scripts/anatomy/q404/skin_stretch_q404.py --page-dir $P/<dir> --before RIG_Q403 --after data/anatomy/pose_rig_<key>.json
    python3 scripts/anatomy/q404/verify_corrective_q404.py --page-dir <regenerated page>
