# Q408 — posing: the Q404 open list (Base · Male / Base · Female)

Owner, 2026-11-30: "Improve everything that is needed, both in POSING and in the models themselves" (decisions delegated). Base
pages only; frozen pages untouched; `build/` not written. Worked on private copies of the Q404 pages (live Base·M v119 /
Base·F v116). Only the pose rigs change (`data/anatomy/pose_rig_base_{m,f}.json`); no geometry, no viewer code.

**Verdict: adopted, partial.**
- **Kept:** the skin tear stays closed. The shoulder corrective is re-solved fold-free wherever the exact cover test allows, and
  no Q394 entry gets worse on either page (M 362 → 362, F 407 → 407, undocumented 0).
- **Base·M:** fold guard OK in all 8 poses. Every shoulder pose is at or below its Q403 count (abd 90 79 → 76, abd 120
  119 → 111, flex 120 233 → 231, arm/elbow 52 → 49).
- **Base·F:** abd 90 is now OK (227 → 177; Q403 218). Two poses still FAIL:
  - flex 120: 487 → 486. The extra folds come from the Q404 seam binding (+17 without any corrective), and the one re-solve
    that would lower them makes single structures worse at that node.
  - hip 120 / abd 30: 533, unchanged. Damping between the hip nodes reached 518, but it cost cover at 6 of 7 nodes, so it is
    measured and not adopted.
- **Windows:** the visible windows in the axilla in flexion 120 do NOT change. They are folds of the plain skinning
  (back-facing faces of the lateral thorax), and every unfolding solve tried sank the skin over the tissue (measured,
  section 1).
- **Items 3-6:** worked or looked up, and none could be fixed honestly (section 5).

## 1. Shoulder corrective: fold-free re-solve per node (`scripts/anatomy/q408/fold_free_q408.py solve`)

Measured first (Base·F, the skin pieces near the shoulders, `flips` of `skin_stretch_q401`):

| | abd 90 | flex 120 |
|---|---|---|
| Q403 weights, no corrective | 131 | 458 |
| Q404 weights, no corrective | 140 | 475 |
| Q403 weights + Q403 corrective | 207 | 471 |
| Q404 weights + Q403 corrective | 216 | 482 |

The Q404 seam binding adds +9 / +17 folded faces: the arm skin now bridges the closed tear. The corrective adds +76 / +7. On
Base·M the Q404 numbers equal Q403's.

**Rule.** At each of the 48 nodes, both arms are posed there with the page's weights. Take the faces that the node's offsets
newly fold, and grow the zone by 2 rings over the welded skin (coincident seam vertices are one node, so a seam cannot open).
Inside the zone, the corrected displacement is re-solved as a harmonic field from the zone border. This is Laplacian editing
(Sorkine et al. 2004) with zero target, in the edge-weight-1/length Laplacian of the Q404 seam solve. Two constraints apply:
- **Keep the cover (active set).** No vertex may sink more than 0.3 mm below the corrected surface along its outward normal. A
  violating vertex is pinned at the corrected pose and the zone is solved again. Vertices may slide along the surface.
- **Exact node test.** The Q394 / Q403 node test is run with the offsets as they were and as re-solved. A structure vertex
  that the re-solve leaves outside (or deeper) pins the skin within 25 mm, and the node is solved again (3 rounds). The node is
  kept only if the test is within the Q394 open-list tolerance FOR EVERY STRUCTURE: at most max(2, 2 %) more vertices outside
  and at most 0.25 mm deeper (`--cover-tol q394s`). Otherwise the node keeps its Q403 offsets.

Nodes changed: Base·F 18 of 48, Base·M 27 of 48. The criterion was tightened in two steps:
- Strict (any vertex newly outside): too tight. It refused the abd 90 node over one vertex at the same depth.
- The same tolerance on the node's totals only (`q394`): F flex 120 reached 483 (guard OK). But it left 5 census entries
  worse on each page; for example M sh_flex fat_subcut_thorax 1.4 → 3.8 mm and F fat_subcut_thorax 22 → 29 vertices.
- So the per-structure rule was adopted. It refuses the F flex 120 node.

Storage, interpolation and seam averaging are Q403's.

**Tried and not used** (measured at the abd 90 / flex 120 nodes, Base·F):
- Position solve with the rotated rest Laplacian coordinates: unfolds 227 → 39, but the skin sinks, 23 → 4666 vertices outside
  (39 mm).
- Harmonic fill without the cover constraints: 227 → 140, but 187 → 3510 vertices outside at flex 120.
- Screened variants: same picture.
- Signed-distance cover proxy: useless, because folded triangles flip their normals.
- Unfolding the plain-skinning folds as well (`--unfold`): no gain under the keep-out constraint.

**Seam weights tried.** Re-solving the F seam binding within 50 mm instead of 40 (`seam_weights_q404.py --rz 50 --fix
lateral_region_of_thorax`, 16 s) puts flex 120 at 464, below Q403's 475. But it uncovers soft_unlabelled_upper_arm L/R in
abduction 120 (0 → 39 / 35 vertices, 4 mm) and arm_elbow 469 → 494. Not used: residuals must not get worse. rz 45 is no
better (flex 485). Base·F keeps the Q404 binding.

## 2. Hip corrective between its nodes (`fold_free_q408.py grid` / `keep-cover`)

Hip 120 / abd 30 lies inside the cell flexion 90-132 × abduction rest-39. The `grid` command samples poses between the nodes:
cell fractions 1/3, 1/2, 2/3 and the edges, 54 samples. At each sample it solves the interpolated offsets as in section 1 and
spreads the change over the cell's corners by w_n / Σw². It then fold-damps (Q404's `fold_damp`) at the nodes and at the
samples; a sample's damping factors scale its corner nodes.

Result (Base·F, from the Q404 damped nodes):
- Folds: hip 120 / abd 30 533 → 518.
- Cover: the exact cover test was worse at 6 of the 7 hip nodes, for example (90, rest) 264 → 425 vertices outside; the
  hip/knee census went 574 → 749.
- `keep-cover` (keep a node's new offsets only where its cover test is within tolerance) keeps only node (132, 39). That gives
  526, which is still a FAIL (limit 524). Through the shared control vertices of the packing, it also makes hip/knee
  fat_subcut_pelvis 0.35 mm deeper.
- A sample solve without damping improves the cover at all 7 nodes, but the folds rise (537 / 430).
- **Not adopted: the Base·F hip corrective stays Q404's.**

**Cover lost by damping (Q404 item 4): not recovered.**
- The fold-free solve does not lower the hip / knee folds.
- Damping only the tangential part of the offsets (`fold_free_q408.py damp-t`) leaves the folds, because they come from the
  normal push. Damping the rest then costs the cover: M knee 120 3 → 72 vertices.
- The undamped hip nodes with the sample solve and damp (g1) gave hip/knee 432 folds.

Base·M hip: not changed (its guard passes, 268 → 248).

## 3. Guards (final rigs)

- **Fold / tear** (`skin_stretch_q404.py`, before = the Q403 rig; folded faces):

  | pose | Base·M Q403 → Q404 → Q408 | Base·F Q403 → Q404 → Q408 |
  |---|---|---|
  | abd 90 | 79 → 79 → 76 | 218 → 227 → 177 |
  | abd 120 | 119 → 119 → 111 | 242 → 243 → 244 |
  | flex 120 | 233 → 233 → 231 | 475 → 487 → 486 (FAIL) |
  | arm / elbow | 52 → 51 → 49 | 85 → 86 → 85 |
  | elbow 120 | 17 → 16 → 16 | 21 → 19 → 19 |
  | knee 120 | 11 → 13 → 13 | 12 → 12 → 12 |
  | hip/knee | 192 → 171 → 171 | 421 → 420 → 420 |
  | hip 120 / abd 30 | 268 → 248 → 248 | 514 → 533 → 533 (FAIL) |

  - Seam gaps unchanged: F ≤ 0.73 mm, plus 1.41 mm at the face (pre-existing); M ≤ 1.42 mm, in the skipped / face seams.
  - Verdicts: `Q401_SKIN_STRETCH_OK` Base·M; Base·F FAIL in flex 120 and hip 120 / abd 30 (Q404: 3 poses).
- **Attachments** (`attach_q384.py`, 21 poses): lost 0 / 0.
- **Correctives on the page** (`verify_corrective_q404.py --rig`, on page copies with the rig injected): `Q403_CORRECTIVE_OK`
  on both pages.
- **Nerves** (`verify_nerve_course_q388.py`): 13 FAIL checks (M 8 / F 5), as Q404. No geometry changed.
- **q384 browser pose verifier** (final page copies): Base·M 11, Base·F 8 '!!' lines, identical to Q404's. A first M run also
  failed one phone-panel layout line, but the pose block is byte-identical to Q404's and the line passed on the rerun.
- **Tests:** test_q241*, test_q39*, test_q40*: 134 pass. The 2 failures are the pre-existing rig-size test (weight blob
  1195 / 1381 KB, unchanged).
- **Page size:** Base·F 15,519,414 bytes (≤ 15.6 MB; Q404 15,407,778); Base·M 9,851,364.

## 4. Q394 census (structures / vertices / deepest mm; before = the Q404 pages)

| state | M Q404 | M Q408 | F Q404 | F Q408 |
|---|---|---|---|---|
| rest | 33/414/3.9 | 33/414/3.9 | 37/279/3.2 | 37/279/3.2 |
| sh_abd | 35/424/5.0 | 35/422/5.0 | 36/78/7.7 | 36/78/7.7 |
| sh_flex | 52/549/7.1 | 52/545/7.0 | 52/304/14.2 | 52/303/14.2 |
| arm_elbow | 43/566/6.2 | 43/566/6.2 | 51/469/10.4 | 51/470/10.4 |
| hipknee | 60/505/8.4 | 60/505/8.4 | 56/574/7.0 | 56/574/7.0 |
| neck_flex_rot / neck_ext_lat / trunk | 44/726/4.9, 38/543/4.9, 57/809/17.1 | same | 64/685/5.5, 49/386/4.0, 62/909/6.5 | same |
| **residuals** | **362** | **362** (0 worse) | **407** | **407** (0 worse) |

`scripts/anatomy/q408/open_list_q408.py` rebuilt both open lists: undocumented 0, entries worse than on the Q404 page 0.

## 5. Items 3-6

- **Obturator nerve** (q388 FAIL). Mannan PDF p. 227: the anterior branch lies behind pectineus and adductor longus, in front
  of adductor brevis. On Base·F the centre lies 2-8 mm inside pectineus / adductor longus at y −40…−128. Adductor brevis lies
  2-7 mm behind it, and the meshes overlap with no gap. Below y −140 the nerve is in adductor longus / sartorius. A re-route
  needs the three muscles to yield (as Q392 did for biceps). `scripts/anatomy/q408/obturator_q408.py` does that from the
  relation (Q392's Viterbi chain plus muscle yields). The Base·F dry run passed its guards on the upper stretch (move ≤ 6.5 mm),
  but the yields cost the muscles volume: adductor longus 120 → 109 cm3 (−10 %), adductor brevis 49 → 43 (−12 %), pectineus
  −6 %. The lower stretch (y < −140, in adductor longus / sartorius) has no sourced course, so the q388 check would still
  fail. **Not written.**
- **Plexus roots** (q388 FAIL). The failing levels (y 559-586) lie 13-28 mm from scalenus anterior and 0.4-10 mm from
  scalenus medius. This is the plexus lateral to the groove: the trunks in the subclavian triangle, on scalenus medius behind
  the subclavian artery (Mannan PDF pp. 103, 137). The scalenes' closest gap is only 1.2-8 mm. Not re-routed.
- **Sciatic at the lesser trochanter** 25.9-26.9 mm against Leite 2022, 11 ± 7 mm, so the limit of 25 is mean + 2 SD.
  Q388 found no free space. Not changed.
- **Q384 motion limits.** No human elongation limit for hip 90 / knee 90 is printed in any abstract found (PubMed; see
  docs/SOURCES.md Q408). The cadaver literature says nerves accommodate by stretching AND gliding; the model's tubes cannot
  glide. Thresholds not changed; nothing applied.
- **Q379 chest items.** No sourced rule. The sternal crease is the Z source's own sternal furrow. The lower-edge band is the
  Q360 fit ripple. The inner axilla sheet, the deltoid corner pair and the right axillary fold are re-fits without a source.
  Listed, not re-fitted.
- **Rest leftovers.** New candidate `hpush` (`scripts/anatomy/q408/fix_q408.py`: harmonic neighbour field instead of the
  0.3 mm/mm cone), dry runs only:
  - M testicular veins: faces turned 8-13 % (Q404 push 11-14 %), still over the guard.
  - M toe veins L: 12 → 11 vertices, depth unchanged at 3.9 mm. M superficial fibular digital R: 15 → 14.
  - F supratrochlear nodes: bone guard. F lesser occipital n.: volume 18-21 %.
  - F toe veins / soft_unlabelled_thigh_l: no candidate passes.
  - Nothing written.

## Reproduce

    S=<scratch>; P=<copy of the Q404 page>; RIG=<the Q404 rig of that page>
    # shoulder (from the Q403 node files), 2 workers per page (~3-6 min per node):
    python3 scripts/anatomy/q408/fold_free_q408.py solve --joint shoulder --page-dir $P/<dir> --rig $RIG --nodes-dir NODES_Q403 \
        --out SH --rings 2 --delta disp --keep-out 0.3 --keep-mode normal --iters 10 --cover-exact 25 --cover-tol q394s --part i/2
    python3 scripts/anatomy/q404/psd_q404.py build --joint shoulder,elbow,knee,hip --page-dir $P/<dir> --rig $RIG \
        --nodes-dir SH,DAMPED_elbow,DAMPED_knee,DAMPED_hip --out data/anatomy/pose_rig_<key>.json
    python3 scripts/anatomy/q408/open_list_q408.py --before V_Q404.json --after V_Q408.json --page <dir>
    # measured, not adopted: fold_free_q408.py grid / keep-cover (hip between nodes), damp-t, obturator_q408.py, fix_q408.py (hpush)
