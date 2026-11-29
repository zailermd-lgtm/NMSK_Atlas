# Q400 — under the skin: the test made exact, placement by anatomy, pose weights (Base · Male / Base · Female)

Owner, 2026-11-28: "Finish this already, precisely and well. You have a lot of references and sources." Base pages only; frozen
pages untouched; no template / viewer change. Work on private copies of `build/q309`; `build/` not written.

**Verdict: not `Q394_UNDER_SKIN_OK`.** Both pages still print `Q394_UNDER_SKIN_FAIL` (undocumented 0). What changed is large and
is listed below with its numbers; what is left is on the open list with a reason per entry. Nothing was hidden, the exclusion
list is unchanged.

Tools: `scripts/anatomy/q400/fix_q400.py` (structures), `rig_q400.py` (pose weights), `open_list_q400.py` (open list + census
summary); the test is in `scripts/anatomy/q394/under_skin_q394.py` (`Q400_TEST=0` gives the Q399 test back). Test
`tests/test_q400_under_skin.py`. Reports `data/derived/Q400_{census,fix,rig}_<page>.json`, open list
`data/derived/Q394_open_defects_<page>.json` (schema v4). Sources: `docs/SOURCES.md`, section "Q400".

## 1. The test was wrong in three places (measured), and is now validated against synthetic points

Ground truth used for every number here: skin faces that are **seen from outside** (below), their centroids pushed a known
distance along the outward normal; "+" must read outside, "−" must not.

1. **Sheet labels (outer / inner) were decided from the nearest bone.** Base·F: both philtrum skin pieces (56 faces each) had the
   two labels swapped — the nearest "bone" vertices there are the alar cartilages and the incisors. That alone produced
   "maxilla 8.4 mm outside (3 vertices)" and "orbicularis oris 3.6–3.8 mm": the maxilla lies 10–13 mm BEHIND the lip skin.
   **Q400 `visible_labels`**: a face side that is seen from infinity (a ray leaves it without crossing any skin or any excluded
   surface structure, in ≥ 6 of 96 directions) while its other side is seen from none is the outer surface; an unseen face
   labelled outer that lies within 6 mm under such a face is inner. Folds, webs and cavities keep their old label (no evidence).
   Auricle and lid pieces are not relabelled (as in Q399). Faces relabelled: Base·M 2132 of 104 970 (66 pieces), Base·F 2580 of
   222 474 (100 pieces).
2. **The clause "not deeper than the closest inner-sheet triangle" hid real outside points** (that triangle is often another
   part of the skin: far side of a digit / the auricle, arm against flank): 7 % of points 0.5 mm outside read "not outside"
   (Base·F). Dropped. In its place the ray-parity confirmation is joined by the **winding number** about the outer sheet
   (< 0.5 = outside; it changes smoothly at a seam or hole, where five axis rays can leak together — the Base·F midline).
   Whole-body rule, 2500 points per page: +0.5 mm read outside **94.6 % (M) / 96.5 % (F)** (Q353 rule with Q399 labels: 90.2 %,
   F), −0.5 mm read outside 0.6 % / 0.6 %.
3. **Per-digit test.** Q399's eight rays read 32–90 % of points outside a toe as outside. Q400 `DigitsW`: (a) the boundary
   between two digits is where the distances to their bone surfaces are equal (midway between the axes the hallux's whole
   lateral skin fell to the second toe); (b) winding number about every skin face of the digit (+ the nail plates) < 0.5 for the
   digit and its neighbour; (c) ≥ 4 of the 8 rays agree; (d) the point is not more than 1 mm inside the digit skin's own
   outermost radius in its (2 mm, 15°) cell — on Base·M 50–70 % of the toe vertices that (b)+(c) called outside lay > 2 mm
   inside it (the toe skins' faces cannot all be oriented). Result (`sanity` in the census json):

   | page | fingers +0.5 / −0.5 mm | toes +0.5 / −0.5 mm | toes, worst digit +0.5 / −0.5 |
   |---|---|---|---|
   | Base·M | 97.4 % / 0.1 % | 92.6 % / 5.7 % | 88.7 % / 9.0 % |
   | Base·F | 96.7 % / 0.1 % | 91.6 % / 6.5 % | 87.5 % / 13.4 % |

   So the toe test now sees > 90 % of what is outside (Q399: 55–64 %) and still calls ~6 % of points under the toe skin outside:
   **a toe residual can be over-reported; the old "single vertices 10 mm outside a toe" were this artefact** (deepest toe
   residual now 3.9 mm M / 2.9 mm F).

Because the test changed, the Q399 pages were re-measured with it: the "before" columns below. They are NOT the Q399 doc's
numbers (rest: M 65 / 690 / 10.6, F 71 / 607 / 8.4 under the Q399 test) — the exact test finds more.

## 2. What was done

**Structures (`fix_q400.py`; rule-based, each card badged "Q400:" with move, volume / area change, faces turned, source).**
Candidates per structure, judged in all eight states with the page's rig; a candidate is kept only when no state is worse
(> 2 or 5 % more vertices, or > 0.25 mm deeper; a state whose count falls to ≤ 60 % may be ≤ 1.5 mm deeper — flagged):
- `digit_M` — in a finger / toe, in the digit's cylindrical frame the structure's layer between phalanx and skin is scaled
  **radially only** to end M mm under the skin: every vertex keeps its side of the digit and its place along it. Anatomy:
  the digital vessels and nerves run in the superficial fascia along the sides of the digit (Mannan, PDF pp. 181, 186, 297).
  Measured first: the toe vertices that were outside sat at the SIDES of the toes (45–135° from dorsal) — the right place —
  0.4–1.3 mm (p90 1.4–5.7) outside a toe skin of 6–7 mm radius; the phalanges themselves are inside. So nothing was moved
  round the digit and no toe skin was offset.
- `gclamp` — thin tubes: the stretch outside goes inward as whole cross-sections, fading along the mesh (not through space).
- `compress` — a monotone map of depth (d′ = m + w·exp(−(m + w − d)/w)): the layer just under the skin is compressed at its
  own place; order in depth kept.
- `refit` — Q398's depth remap under the new test.

| page | structures changed | by rule | largest move | largest volume change (closed) / area (open) |
|---|---|---|---|---|
| Base·M | 67 | compress 34, gclamp 23, digit 19, refit 2 | 19.0 mm (fat shell) | 28.6 % (fat shell; cap 30) / 7.5 % |
| Base·F | 108 | gclamp 52, compress 40, digit 29, refit 4 | 19.3 mm (fat shell) | 20.7 % / 7.9 % |

Guards: Q398's (move ≤ 12 mm, shells 25; no vertex newly in bone; volume / area ≤ 2 %, shells 30) with three recorded
relaxations: ≤ 3 turned faces on a non-shell structure; digit candidates ≤ 6 % turned faces and ≤ 10 % area (the digital tubes
are coarse 4–6-sided prisms ~1 mm across); shells ≤ 1 % turned faces. Faces turned in total: M 166, F 284 (per structure in
`Q400_fix_<page>.json`).

**Pose rig (`rig_q400.py`; `data/anatomy/pose_rig_base_{m,f}.json`).**
- Cause found, Base·M lateral pectoral n. L (70.6 mm in abduction): bound scapula 0.55 / clavicle 0.41 / humerus 0.04, **no
  thoracic weight** (R: T7–T9 0.70, scapula 0.21, clavicle 0.10; Base·F both sides thoracic ≈ 0.6) — it swung out with the
  scapula. The nerve runs on the thoracic wall to the deep surface of pectoralis major (Mannan, PDF pp. 121–122). It takes the
  mirrored weights of the right nerve (mirror distance median 0.00, max 1.92 mm): abduction 328 vertices / 70.6 mm → 49 / 6.0
  (the right nerve has 46 / 6.5), flexion 347 / 28.0 → 24 / 3.7.
- Skin-follow weights (Q398's rule, now any system but bone / cartilage) for structures ≥ 5 mm further outside in a pose than at
  rest, each kept only if no state is worse, the q384 tube measures hold (kink, cross-section; length for vessels / nerves) and no
  placed muscle end leaves its bone (ends protected over 20 mm). Kept: **M 71 of 96 tried** (45 muscles, 8 fat, 7 fascia, 5
  vessels, 4 viscera, 2 nerves), **F 48 of 86** (29 muscles, 8 fat, 6 fascia, 3 vessels, 2 nerves). Attachments (attach_q384, 21
  poses): lost 0 before / 0 after on both pages (worst drift M 0.48, F 0.30 mm, unchanged). The 22 structures the browser pose
  verifier measures are never re-weighted.
- Base·F latissimus dorsi L: 45.3 → 30.8 mm in abduction (kept, 3–10 mm variant); R unchanged 32.2 (every variant refused).
  The cause is not a wrong binding: the humeral tendon vertices cross the axilla while the axillary skin folds in — open.

## 3. Numbers (structures / vertices outside / deepest mm; Q400 test; `Q400_census_<page>.json`)

Base · Male — (state, structure) residuals 833 → **499**; ≥ 0.5 mm 596 → **358**:

| state | Q399 page | after Q400 | ≥ 0.5 mm | worse than before |
|---|---|---|---|---|
| rest | 75 / 840 / 18.7 | 34 / 474 / 3.9 | 46 → 20 | 0 |
| sh_abd | 101 / 3796 / 70.6 | 60 / 2067 / 16.3 | 75 → 45 | 0 |
| sh_flex | 147 / 9239 / 29.6 | 109 / 7241 / 27.6 | 118 → 92 | 4 |
| arm_elbow | 124 / 3723 / 18.7 | 77 / 1673 / 9.0 | 91 → 53 | 1 |
| hipknee | 122 / 3800 / 18.7 | 77 / 1930 / 14.2 | 95 → 62 | 0 |
| neck_flex_rot | 85 / 1271 / 18.7 | 44 / 786 / 4.9 | 54 → 25 | 0 |
| neck_ext_lat | 79 / 1088 / 18.7 | 38 / 603 / 4.9 | 50 → 22 | 0 |
| trunk | 100 / 1913 / 18.9 | 60 / 899 / 17.1 | 67 → 39 | 1 |

Base · Female — residuals 1150 → **620**; ≥ 0.5 mm 857 → **418**:
(Table = state before the last fat pass. Final published Base·F, verified on the regenerated page: **634** residuals, ≥ 0.5 mm **422**, undocumented 0; 43 entries are worse than the Q399 page by ≤ 1.2 mm, each listed with its reason in the open list; `Q400_census_viewer_base_female.json` holds the final numbers.)

| state | Q399 page | after Q400 | ≥ 0.5 mm | worse than before |
|---|---|---|---|---|
| rest | 114 / 1145 / 17.0 | 44 / 450 / 6.7 | 78 → 22 | 1 |
| sh_abd | 156 / 3625 / 84.3 | 87 / 2070 / 32.2 | 120 → 63 | 4 |
| sh_flex | 181 / 7564 / 84.3 | 119 / 6209 / 39.3 | 144 → 93 | 4 |
| arm_elbow | 159 / 4161 / 84.3 | 91 / 1949 / 27.1 | 120 → 60 | 3 |
| hipknee | 145 / 4535 / 18.0 | 83 / 2185 / 14.4 | 109 → 62 | 4 |
| neck_flex_rot | 137 / 1578 / 17.0 | 70 / 871 / 6.7 | 97 → 41 | 2 |
| neck_ext_lat | 120 / 1485 / 17.0 | 56 / 650 / 7.5 | 88 → 33 | 2 |
| trunk | 138 / 2113 / 84.3 | 70 / 1132 / 6.8 | 101 → 44 | 2 |

**Worse than before (all flagged on the open list):** M 6 entries — latissimus dorsi R, abdominal part of pectoralis major L,
scapular part of deltoid L / R in shoulder flexion (+2 vertices each, depth equal or less), fat_subcut_abdomen arm_elbow
(+0.006 mm, 3 fewer vertices), palmar aponeurosis R trunk (+0.09 mm, one vertex). F 22 entries — fat_deep_pelvis (1 → 2
vertices, depth 1.2 → 0.35 mm, in seven states), facial v. R / inferior alveolar a. R (one vertex, +0.05–0.18 mm, < 0.5 mm),
clavipectoral fascia R and brachial fascia L (+1 vertex), soft_unlabelled_pelvis hipknee (+2), fat_subcut_neck (+1),
palmar aponeurosis R trunk (0.39 → 1.08 mm, one vertex), and the two thigh compartments in hips/knees 90° (vertices 224 → 67 and
42 → 24, deepest 5.4 → 6.6 and 6.3 → 6.8 mm: the accepted trade for clearing them at rest, 81 / 12.3 and 28 / 12.7 → 0 / 1).

## 4. The brief's items

1. **Toes / fingers.** Test made exact and validated (section 1). Placement by anatomy (radial, sides kept). At rest the
   deepest toe entry is 3.9 mm (M dorsal digital veins L, 17 vertices) / 2.9 mm (F dorsal digital veins R, 7); the plantar digital
   nerves are in (M medial plantar branches L: 2 vertices 0.05 mm). Left: dorsal digital veins / arteries and deep foot fat on
   both pages — their candidates fail the bone guard or leave vertices in the cells where the toe skin lies on the phalanx; plus
   the test's ~6 % over-report. No toe skin offset was made (the bones are inside; an offset would only serve the tubes).
2. **Base·F face.** Maxilla and orbicularis oris: test artefact (section 1), not a thin lip and not a bone spike — the model's
   mid-philtrum soft tissue is 10.4–12.9 mm (F) / 10.8–12.8 mm (M); published pooled tables put it at the order of 11–12 mm
   (Stephan & Simpson 2008, PMID 18783476 — the value is in the paper's table, not in the abstract: to be confirmed against the
   paper). Nothing was thickened or despiked. Orbicularis oris L / R, mental and labial vessels, depressors: 0 at rest. Left on
   the face: major alar cartilage R 0.88 mm (M, 1 vertex), L / R 0.67 mm (F, 7 vertices each) — cartilage is not moved and the
   nasal skin was not offset (no sourced nose-wing thickness was found); septal cartilage: not outside under the exact test.
   M middle phalanx of toe 3 R: not outside under the exact test.
3. **Thin tubes.** F great saphenous v. L / R 1.4 / 1.0 → 0 at rest, ulnar n. L / R 1.0 / 1.1 → 0, triceps long head L 1.0 → 0
   (all `gclamp`, calibre unchanged; 0–2 faces turned each). No tube was thinned: the ulnar calibre source (Fisse 2021) was not
   needed, and the one abstract found for the saphenous vein at the ankle prints figures that are not credible (see SOURCES).
   Left ≥ 0.5 mm at rest: M 20 / F 22 structures (toes, testicular veins 1.1 mm — refit fails the flip guard —, fat compartments
   1–1.7 mm, F fat_subcut_thorax 6.7 mm: its candidate clears rest but puts vertices 27 mm out in the arm/elbow state — refused).
4. **Poses.** Section 2. M lateral pectoral n. L fixed (cause: binding). F latissimus L reduced, R not.
5. **F fat_deep_abdomen / genitofemoral / M soft_unlabelled_abdomen.** Genitofemoral n. L / R: not outside in any state under
   the exact test (the instability was the global parity relabelling; labels now come from visibility + a local cover test).
   fat_deep_abdomen: rest 28 / 1.3 mm, trunk 13 / 2.5 mm — unchanged, its candidates make 3 states worse; M
   soft_unlabelled_abdomen unchanged (pose only, 7.6 mm in abduction; skin-follow refused).
6. **Goal.** Not reached. Biggest open block: shoulder flexion 120° (M 109 / F 119 structures, to 27.6 / 39.3 mm) — the upper-arm
   contents (basilic / brachial vessels, coracobrachialis, arm fat, teres major, latissimus) against the axillary / arm skin.
   Half of it is structures the browser verifier measures (not re-weighted) and half are refused skin-follow weights; it needs
   work on the SKIN's shoulder weights, which this round did not touch.

## Guards
- Nerve verifier q388 on the patched pages: Base·M 8 FAIL checks, Base·F 5 — the same checks as after Q399.
- Browser pose verifier q384 on pages regenerated to `/dev/shm/q400` with the new rigs: Base·M and Base·F each the same 11 '!!'
  lines as after Q399 (same checks, same numbers). Run before the last three Base·F fat-shell moves (head fat, a thigh
  compartment, pelvis fat) — structures neither verifier measures.
- Tests: `tests/test_q394_under_skin.py`, `test_q398_refit.py`, `test_q399_census.py`, `test_q400_under_skin.py`. The Q400 test
  caught a real defect during the round (the depth map was decreasing instead of increasing) before any geometry was written.
- Exclusion list unchanged; vertex / triangle counts and order unchanged; no template change.

## Limits (honest)
- The Q400 numbers are not comparable with the Q394 / Q398 / Q399 tables: the test is stricter. Under it the Q399 pages have
  833 (M) / 1150 (F) residuals, not 813 / 916.
- The whole-body rule still misses ~4–5 % of points 0.5 mm outside (auricle, perineal patches); the toe test over-reports ~6 %.
- Three guard relaxations (section 2) were needed for thin tubes, digital tubes and fat shells; each is recorded per structure.
- Card notes of structures changed in more than one pass carry one "Q400:" note per pass; the "before" counts in a note are the
  test as it stood when that pass ran.
- The patched page html still embeds the old pose rig; the rig is injected at regeneration from `data/anatomy/`.
- The last census of Base·F was completed by re-measuring the three structures changed after it (same code, same page).
