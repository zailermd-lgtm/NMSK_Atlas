# Q402 — axillary helper segments in the pose rig (Base · Male / Base · Female)

Owner, 2026-11-29: "Decide and do what's needed. We must progress." Q401 open item 1: with one weight set per vertex the axilla
cannot be right in both abduction and flexion. Base pages only; frozen pages untouched; `build/` not written.

**Verdict: adopted, partial.** The rig has a new element — helper segments whose share of the arm's motion depends on the
PLANE of the motion — implemented in `viewer/pose/pose.js` (backward compatible, bit for bit on a rig without helpers) and in the
numpy port. Used for the Base·M skin (abduction weights of the Q401 rule, flexion weights of Q400) and for structures on both
pages (per-plane skin-follow). Abduction and arm-elbow fall clearly, flexion 120° only a little; **flexion 120° is not fixed**
(section 5). Both pages still `Q394_UNDER_SKIN_FAIL` (deep documented residuals), undocumented 0 after the open-list update.

## 1. Why a plain half-rotation helper is not enough (measured first)

The rig blends by dual quaternions. A helper that turns by a fixed fraction f of the humerus' rotation, weighted 1, moves a
vertex exactly as a blend (1 − f) trunk + f humerus does — so it adds nothing a weight cannot (the helper is defined as that
blend here, `dqMix`). What one weight set cannot do is follow the arm by a different share in abduction and in flexion. The
shoulder complex does move differently by plane (Ludewig 2009, PMID 19181982: glenohumeral plane of elevation 46° apart between
flexion and abduction; McClure 2001, PMID 11408911); the shares used here are fitted to the under-skin census (display rule).

## 2. The element (`rig.helpers`; `pose.js` fk / planeShare / dqMix; `scripts/anatomy/q241/fk.py` helper_M / plane_share)

- A helper is a segment appended after every existing one (no index moves; parent = the shoulder's parent, the scapula).
- Its motion: `dqMix(base, humerus, fs)`, base = `dqMix(trunk vertebra tref, scapula, rho)`.
- `fs = f_flex cos² + f_abd sin²` of the direction of the humerus' swing relative to the trunk (swing / twist about the arm's
  rest axis) between the flexion axis and the abduction axis; it rises from `f_flex` over the first 20° of swing, so the helper
  is continuous through the rest pose and, with the arm at rest (trunk / neck poses), equals the stored binding.
- Rest pose: identity (every input is). A rig without `helpers` runs the old code path (test: same matrices bit for bit as the
  previous `pose.js`, `tests/test_q402_helper.py`).
- Each helper follows the humerus fully in one plane and by a share r ∈ {0, .03, .06, .1, .15, .2 … .9} in the other.
  Helpers are made on demand (Base·M 300, Base·F 230); each vertex still has 3 influences. Slider update: `fk` 0.39 → 0.83 ms
  (node, 296 helpers); the browser's per-step time is in section 4.

## 3. Weights (`scripts/anatomy/q402/helper_rig_q402.py`, `follow_q402.py`, `build_q402.py`)

Two plain fields per vertex, each right in ONE plane — ABD and FLEX — are composed (`compose`): in flexion the vertex moves as FLEX,
in abduction with ABD's arm share; the rest of its weight stays on its own trunk / girdle segments; one helper replaces the
humerus influence. Where the composition would misplace more than half what it corrects, the vertex keeps FLEX.

- **Base·M skin:** ABD = the Q401 rule (`skin_rig_q401.py`, variant t3:g1), FLEX = the Q400 weights; parameters `PAGE_PARAMS`
  (flexion share exact). 16 skin pieces.
- **Base·F skin: unchanged.** Every composition of the Q401 F fields measured fails the fold guard (`skin_stretch_q401.py`):
  folded faces abd 90 ° 90–131 → 109–417, flexion 396–458 → 424–580 (plain a1 field without helpers: 131 → 70 in abduction but
  458 → 2492 in flexion). Causes found and removed one by one (share jumping with the level, greedy base choice, hard cut-off,
  forearm-bound vertices, 4th influence) — 131 → 121 at best, still over the guard. Left open (section 5).
- **Structures (both pages):** per-plane skin-follow (Q400's rule, now per plane): a structure still outside in an arm pose takes
  the skin's weights over it in the FLEXION field, the ABDUCTION field, or both (depth blend 3–10 / 6–20 / 10–30 mm, placed muscle
  ends protected over 20 mm, q384 tube guard, the 22 q384-monitored structures never re-weighted), kept only when no state of the
  regional census gets worse and the total falls. Kept: **M 43 of 86, F 52 of 103.**

## 4. Numbers (full verifier, 8 states, Q400 test; structures / vertices outside / deepest mm; before = the Q400 rig)

| page / state | Q400 | Q402 |
|---|---|---|
| M rest | 34 / 474 / 3.9 | 34 / 474 / 3.9 |
| M sh_abd (abd 120) | 60 / 2067 / 16.3 | 57 / 1599 / 12.7 |
| M sh_flex (flex 120) | 109 / 7241 / 27.6 | 106 / 6985 / 27.6 |
| M arm_elbow | 77 / 1673 / 9.0 | 70 / 1316 / 9.0 |
| M hipknee / neck ×2 | 77 / 1930; 44 / 786; 38 / 603 | 77 / 1929; 44 / 786; 38 / 603 |
| M trunk | 60 / 899 / 17.1 | 58 / 870 / 17.1 |
| **M residuals** | **499** | **484** (22 entries worse, 78 better) |
| F rest | 44 / 450 / 6.7 | 44 / 450 / 6.7 |
| F sh_abd | 87 / 2070 / 32.2 | 80 / 1690 / 30.8 (latissimus R 32.2 → 22.8) |
| F sh_flex | 119 / 6209 / 39.3 | 116 / 6021 / 32.4 |
| F arm_elbow | 91 / 1949 / 27.1 | 81 / 1577 / 27.0 |
| F hipknee / neck ×2 | 83 / 2185; 70 / 871; 56 / 650 | 82 / 2179; 71 / 855; 56 / 556 |
| F trunk | 70 / 1132 / 6.8 | 66 / 1082 / 6.8 |
| **F residuals** | **620** | **596** (3 worse, 61 better) |

Worse entries (all on the open list with the reason): M — thoracodorsal n. R flexion 4.2 → 5.5 mm, brachial artery L 22.2 → 23.7,
brachial veins R 22.1 → 23.4, fat_subcut_thorax abduction 10.4 → 12.8 (fewer vertices 328 → 238), others ≤ 1.5 mm; F — superficial
investing cervical fascia R neck extension 1.1 → 2.7 mm, supraclavicular n. L neck flexion 0 → 0.48 mm.

Guards: skin tear / fold (`skin_stretch_q401.py`) Base·M OK (abd 120 p99.9 stretch 30.6 → 19.6, folds 69 → 71, flexion 172 → 168);
Base·F skin unchanged. Attachments (`attach_q384.py`, 21 poses): lost 0 / 0 on both pages. q384 browser verifier: the same 11 '!!'
part-B lines with identical numbers on both pages; the browser reads no non-finite posed vertex. Q402_HELPER test: JS = python
fk < 1e-8, skinning < 0.05 mm.

## 5. Open list (numbered, with reasons)

1. **Shoulder flexion 120° stays bad** (M 106 / F 116 structures, to 27.6 / 32.4 mm; screenshots: the axillary skin still
   collapses on the concave side). The helper gives each plane its own binding, but no binding found is right in flexion: the
   stored (Q400) weights and the Q401 rule both leave tissue out at 120°. A flexion-specific remedy needs a different deformation
   (pose-space corrective offsets of the axillary skin, or volume preservation), not another weight field.
2. **Base·F skin not re-weighted:** every per-plane composition of the Q401 F fields fails the fold guard (section 3). Next: a
   smoother F abduction field (the Q401 rule with smoothing over the welded skin at F's mesh density) before composing.
3. M 22 / F 3 (state, structure) entries worse than with the Q400 rig by at most +2.3 mm (M fat_subcut_thorax in abduction; F
   cervical fascia R +1.6 mm); each is on the open list with its reason.
4. Q401 item 3 not worked this round (F fat_subcut_thorax 6.7 mm at rest, toe dorsal digital veins ≤ 3.9 mm, M alar cartilage
   ≤ 0.9 mm): rest-geometry items, not rig; the round's time went to the rig element.
5. `tests/test_q241_rig.py::test_structure_coverage_and_weight_blob[base_*]` was already failing before Q402 (rig size M 1139 /
   F 1290 KB > 1000); now 1182 / 1356 KB. Not changed.

## Reproduce

    export Q402_RIG0=<Q400 rig>   # git show d7f9513:data/anatomy/pose_rig_base_m.json > /tmp/q400_m.json
    python3 scripts/anatomy/q401/skin_rig_q401.py --page-dir build/q309/viewer_zan_atlas --out g1_m.json     # Base·M ABD field
    python3 scripts/anatomy/q402/follow_q402.py PAGE g1_m.json fol_m_0.pkl "" "" 0/2   (and 1/2; Base·F: "-" for the field)
    python3 scripts/anatomy/q402/build_q402.py PAGE g1_m.json fol_m_0.pkl,fol_m_1.pkl data/anatomy/pose_rig_base_m.json
    python3 scripts/anatomy/q402/open_list_q402.py --before V_Q400.json --after V_Q402.json --page viewer_zan_atlas
