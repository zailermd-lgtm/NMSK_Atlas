# Q403 — under the skin: rest-pose leftovers, then pose-space correctives for the axilla (Base · Male / Base · Female)

Owner, 2026-11-30: "Forward." (continuation of "everything that belongs under the skin must be under the skin"; decisions
delegated). Base pages only; frozen pages untouched; `build/` not written. Work on private copies of the Q402 pages.

**Verdict: adopted, partial.** Both pages still print `Q394_UNDER_SKIN_FAIL`, undocumented 0 (residuals deeper than 0.5 mm remain,
all on the open list: M 402, F 471). The arm poses fall strongly: shoulder flexion 120° **Base·M 106 structures / 6985 vertices / 27.6 mm → 53 / 608 / 7.1;
Base·F 118 / 6105 / 32.4 → 55 / 360 / 25.4**; abduction 120° M 57 / 1599 / 12.7 → 36 / 480 / 5.0, F 83 / 1695 / 30.8 → 42 / 169 / 7.7.
The price is measured and not hidden: the fold guard (`skin_stretch_q401.py`) **fails** — the corrective adds folded skin faces
(section 4) — and the Base·F rig grows by 4.2 MB.

## 1. Part 1 — rest-pose leftovers (`scripts/anatomy/q403/fix_q403.py`, the Q400 rules and acceptance)

`fix_q403.py` runs `scripts/anatomy/q400/fix_q400.py` (candidates digit_M / gclamp / compress / refit, its guards, the eight-state
acceptance) with a "Q403:" badge and three switches: `--no-digit` (try the tube rule when the digit rule did not help),
`--allow-cartilage` (the listed alar cartilages may move: the page files them under system `bone`; candidate `push`: only the
vertices the test calls outside move inward along the outer-skin normal to 0.2 / 0.4 mm under it, neighbours fading 0.3 mm/mm;
the nasal skin and the face surface are not touched — the delegated decision "move the cartilage, do not thicken the skin"; the
bone guard ignores the moved cartilage itself, a 1 mm shell moved inward lies in its own old volume), `--defer-arm` (the three
arm states are judged after part 2; used for F fat_subcut_thorax only, whose Q400 candidate was refused for the arm / elbow state).

| page | structure | rule | rest before → after (vertices / deepest mm) |
|---|---|---|---|
| M | dorsal digital veins of foot R | gclamp 0.15 | 5 / 3.3 → 1 / 0.6 |
| M | major alar cartilage R | push 0.4 | 1 / 0.88 → 2 / 0.19 |
| F | fat_subcut_thorax | compress 2t (--defer-arm) | 54 / 6.7 → 0 |
| F | dorsal digital veins of foot R / arteries R | digit 1.3 | 7 / 2.9 → 4 / 1.6; 5 / 2.6 → 2 / 0.3 |
| F | dorsal digital veins of foot L | gclamp 0.3 | 13 / 1.6 → 3 / 0.4 |
| F | major alar cartilage L / R | push 0.2 | 7 / 0.67 → 0 each |

Not changed (every candidate refused, reasons in `runs/fix*`): M dorsal digital veins L (flips / area > guard), M dorsal digital
branches of the superficial fibular n. R (bone guard / flips). Rig weights: the moved structures' weights are decoded from their
own (moved) control vertices as before; attachments (`attach_q384.py`, 21 poses) lost 0 / 0 on both pages.

## 2. Part 2 — the corrective (`viewer/pose/pose.js` corWeights / corEntry / corApply; `scripts/anatomy/q241/fk.py` cor_*)

Pose-space deformation (Lewis, Cordner & Fong, SIGGRAPH 2000): a displacement defined at sample poses in the REST frame,
interpolated over the pose space, added to the rest vertex before skinning. Here (`rig.correctives`, one per shoulder):

- **Pose space**: the shoulder's flexion and abduction values (the slider's dofs) on a 7 × 7 grid (flexion −60, rest, 45, 90, 120,
  150, 179; abduction −30, rest, 45, 90, 120, 150, 180); bilinear between nodes; axial rotation is not a coordinate. The rest node
  carries nothing, so the rest pose — and every pose with the shoulders at rest (trunk, neck, hips) — is exactly as before
  (verified on the page: 16 / 16 structures bit-identical at rest).
- **Sample rule "keep the cover"** (`scripts/anatomy/q403/psd_q403.py`, at each of the 48 nodes, both arms posed there with the
  Q402 rig): (1) three rounds: every tested-structure vertex within 260 mm of the shoulder (and ≤ 35 mm under the skin at rest) that
  the Q394 / Q400 test calls outside asks the skin over it to move OUT along the outer-sheet normal by excess + 1.5 mm; a skin
  vertex takes the largest request within max(25, 4 × request) mm (kernel (1 − r²/R²)²); the request field is smoothed over the
  skin's REST neighbourhood (Gaussian 10 mm, 4 passes — rest neighbours, so arm and chest skin are not mixed across the axilla);
  (2) two rounds: what is still outside moves IN along the normal by excess + 0.5 mm, its neighbours following 0.3 mm/mm; bone and
  cartilage never. Offsets are turned into each vertex's rest frame (inverse of its own dual-quaternion rotation at that node).
- **Seams**: skin vertices of different pieces that coincide at rest get the same offset and the same side (a midline seam pair
  sits a hair either side of x = 0) — without this a seam opened 1.05 mm in the arm / elbow state.
- **Storage** (`pack`): per entry, controls = one vertex per 10 mm voxel plus every vertex the controls would miss by > 1 mm plus
  every seam vertex; a vertex = its three nearest controls, inverse-square weighted; int16 at 0.1 mm. Approximation against the dense
  offsets (Base·F): p95 0.2 mm, p99 0.5 mm, max 2.4 mm. Size: Base·M 1.06 MB, Base·F 4.27 MB (base64, in the page's rig block).
- **Viewer**: entries are skinned from `rest + corrective` only when a corrective weight changed or a palette segment moved;
  a rig without `correctives` runs the old path (tests/test_q402_helper.py unchanged and passing). Slider step: section 4.

Tried and not used (measured at flexion 120°, Base·M, folded faces 203 without corrective): no smoothing 263–272; position
relaxation of the skin 300–2352 (the skin is a two-sheet slab; averaging positions mixes the sheets); normal-alignment weighting
218–275 but up to 212 vertices left outside; a fold-repair pass 222–258 (did not converge). Chosen: smoothing as above (≈ 234).

## 3. Numbers (Q394 verifier, 8 states; structures / vertices outside / deepest mm; before = the Q402 pages)

| state | Base·M Q402 | Base·M Q403 | Base·F Q402 | Base·F Q403 |
|---|---|---|---|---|
| rest | 34 / 474 / 3.9 | 34 / 471 / 3.9 | 47 / 456 / 6.7 | 41 / 366 / 3.2 |
| sh_abd (abd 120) | 57 / 1599 / 12.7 | 36 / 480 / 5.0 | 83 / 1695 / 30.8 | 42 / 169 / 7.7 |
| sh_flex (flex 120) | 106 / 6985 / 27.6 | 53 / 608 / 7.1 | 118 / 6105 / 32.4 | 55 / 360 / 25.4 |
| arm_elbow | 70 / 1316 / 9.0 | 60 / 898 / 9.0 | 82 / 1586 / 27.0 | 69 / 1010 / 11.3 |
| hipknee | 77 / 1929 / 14.2 | 77 / 1926 / 14.2 | 82 / 2146 / 14.4 | 79 / 2097 / 14.4 |
| neck_flex_rot | 44 / 786 / 4.9 | 45 / 783 / 4.9 | 73 / 871 / 6.7 | 68 / 773 / 5.5 |
| neck_ext_lat | 38 / 603 / 4.9 | 39 / 600 / 4.9 | 58 / 561 / 6.7 | 53 / 474 / 4.0 |
| trunk | 58 / 870 / 17.1 | 58 / 866 / 17.1 | 68 / 1091 / 6.8 | 64 / 982 / 6.5 |
| **residuals** | **484** | **402** (2 worse, 128 better) | **611** | **471** (9 worse, 210 better) |

Worse than the Q402 page (> 2 % / 2 vertices more or > 0.25 mm deeper; all on the open list with the reason): M — scapula R in
flexion 5.9 → 7.1 mm (bone; the skin over the acromion is pushed, not the bone moved), lateral axillary nodes L 0 → 0.17 mm. F —
fat_subcut_head in flexion 0.4 → 7.7 mm (21 vertices at the ear: the raised arm's skin passes the ear), fat_subcut_thorax in
flexion 548 → 17 vertices but 22.1 → 25.4 mm deep (the part-1 compression), brachial fascia L abduction 0.5 → 1.7 mm (1 vertex),
facial n. R flexion 0 → 0.3 mm, supraclavicular n. L neck 0.2 → 0.5 mm, hips/knees: fat_deep_pelvis 0.35 → 1.0, soft_unlabelled_pelvis
2.3 → 3.9, fat_subcut_thigh L / R +20 vertices at the same depth (states without shoulder motion: from part 1's re-decoded weights,
not the corrective).

## 4. Guards

- **Fold / tear (`skin_stretch_q401.py`, now posing with the correctives): FAIL on both pages.** Folded faces abd 90 / abd 120 /
  flex 120 / arm-elbow: Base·M 69 / 107 / 203 / 41 → 79 / 119 / 233 / 45; Base·F 131 / 180 / 458 / 66 → 218 / 242 / 475 / 82.
  Seam gaps: Base·M unchanged (largest 1.03 / 1.42 / 1.41 / 0.05 mm); Base·F pre-existing tears 172 / 227 / 245 / 168 mm grow to
  201 / 262 / 254 / 184 mm (the Base·F skin pieces already part there — Q402 open item 2). Stretch maxima unchanged (±0.3).
  Judged as the trade of this round: the covered tissue (6985 → 608 / 6105 → 360 vertices out in flexion) against +10…+87 folded
  faces among ~15 k / ~37 k faces of the corrected pieces. Open item 2.
- Attachments (`attach_q384.py`, 21 poses): lost 0 / 0 on both pages (worst drift M 0.48 → 3.22 mm, F 0.30 → 1.31 mm, limit 5).
- `verify_corrective_q403.py` (new): page = numpy port within 0.0001 mm in flexion / abduction / arm-elbow, rest bit-identical,
  no non-finite vertex — `Q403_CORRECTIVE_OK` on both pages.
- q388 nerve verifier: Base·M 8 / Base·F 5 FAIL checks (same as Q402). q384 browser pose verifier (final run): both pages
  `VERIFY_POSE_Q384_FAIL ... 11 failed`, the same 11 checks as Q402; Base·M identical numbers; Base·F three of them are the
  pre-existing skin tears and are larger (shoulder L 227 → 260 mm, shoulder / elbow R 168 → 184 mm). (An earlier run under heavy
  CPU load crashed in its touch part on the Q402 page as well.)
- Slider step (right shoulder flexion dragged 60 → 120°, 16 steps, `stats().ms`, headless in a loaded container): Base·M median
  23.6 → 28.4 ms, Base·F 24.5 → 39.2 ms (the first step, which decodes the weights, 610 / 553 → 223 / 262 ms).
- Tests: test_q241_*, test_q39*, test_q40*, test_q402_helper, test_q403_corrective: all pass except the pre-existing rig-size test
  (`test_q241_rig.py::test_structure_coverage_and_weight_blob`, weight blob M 1182 / F 1356 KB > 1000; unchanged — the corrective
  blob is separate).

## 5. Open list (numbered)

1. **Base·F flexion 120° still 25.4 mm deep** (fat_subcut_thorax, 17 vertices, posterior arm) and abduction 7.7 mm: the F skin
   tears apart in the axilla (seam gaps 170–250 mm before any corrective), so pushing the skin out cannot close the hole; the F
   skin binding itself needs re-weighting (Q402 open item 2, still open).
2. **Folds**: the corrective adds folded faces (section 4) and the fold guard fails. Remedies tried (section 2) did not converge;
   next: a corrective solved per node as a smooth fold-free displacement (e.g. a Laplacian / as-rigid-as-possible solve on the skin
   sheet with the cover constraints), not a kernel splat.
3. **Visible windows that the test does not count**: screenshots show muscle through openings between the arm skin and the
   lateral thorax in flexion (Base·M posterior axilla, Base·F lateral thorax). The parity / winding test reads that tissue as
   under the skin (the surface is almost closed round it); it is a skin-opening defect, not a structure outside.
4. Interpolation: the corrective is exact at the 48 sample poses; between them (e.g. arm-elbow, flexion 30 / abduction 90) it is
   bilinear, and arm_elbow falls less (M 1316 → 898, F 1586 → 1010 vertices).
5. Rest leftovers not fixed: M dorsal digital veins L 3.9 mm, M dorsal digital branches of the superficial fibular n. R 2.4 mm,
   testicular veins 1.1 mm, F soft_unlabelled_thigh 3.2 mm (vulvar skin), toe vessels ≤ 1.6 mm; M alar cartilage R 0.19 mm (2 v).
6. Page size: the Base·F corrective block is 4.27 MB (base64); control-vertex storage cut it from 6.1 MB at ≤ 1 mm error; more
   needs a smoother field (item 2).

## Reproduce

    S=<scratch>; P=<private page copy with the part-1 geometry>
    python3 scripts/anatomy/q403/fix_q403.py --page-dir $P --cur-census V_Q402.json --only <ids> [--no-digit|--allow-cartilage|--defer-arm] --write
    python3 scripts/anatomy/q403/psd_q403.py nodes --page-dir $P --rig RIG_Q402.json --out NODES [--part i/n]   # 48 nodes, 2-10 min each
    python3 scripts/anatomy/q403/psd_q403.py build --page-dir $P --rig RIG_Q402.json --nodes-dir NODES --out data/anatomy/pose_rig_<key>.json
    python3 scripts/anatomy/q403/open_list_q403.py --before V_Q402.json --after V_Q403.json --page <page>
    python3 scripts/anatomy/q403/verify_corrective_q403.py --page-dir <regenerated page>
