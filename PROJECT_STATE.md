# Project state — resume point

Read this first in a fresh session instead of the conversation. Keep it short (target < 200 lines):
it holds only what is true NOW. When a round closes, move its detail to `docs/PROJECT_HISTORY.md`
(the dated archive, Q1–Q320) and leave one line here. Last updated: 2026-11-22 ~04:10 UTC (after the Q381/Q382/Q383/Q385 publish).

## 1. Standing rules (owner)
- Real sources only; never present fabricated or sculpted geometry as real. Anything fitted from the
  literature is badged rule-based, with its volume recorded and its citations on its card.
- Reply to the owner in Hebrew. Follow `CLAUDE.md` (targeted reads, delegate verbose work, terse).
- Branch `claude/3d-human-anatomy-atlas-e0kbxe` only; no pull request unless asked. Commit by explicit
  filename (a broad `git add` has twice swept agents' drafts in).
- No model identifier in any repo file except `docs/MODEL_GUIDANCE.md`.
- Nothing in `build/` is deleted without the owner's approval, per deletion.
- Public templates never contain: ultrasound, hounsfield, t1_se, imaging_tissues, tissue table,
  nmskultrasound, acoustic, mrayl, b-mode (tests q226/q228). Private logic lives in `clinical/*.js`.
- Model choice per task: `docs/MODEL_GUIDANCE.md`; log every stretch with `scripts/model_log.py`.

## 2. Scope now (owner, 2026-11-13)
Only **Base · Male** and **Base · Female** move. Combined and Imaging-based are FROZEN "without
changing anything": Combined·M v88, Combined·F v101, Imaging·M v166, Imaging·F v156 — never
republish. `regen_template_only.py all` builds only `base_m base_f`; frozen pages need `--allow-frozen`.
## 3. Pages
| page | build dir | engine | artifact | live version |
|---|---|---|---|---|
| Base · Male | `build/q309/viewer_zan_atlas` | Z | HdYCRuvGP8ESbggoRWCNBF | v122 (Q410–Q431; older: … Q384 pose smoothing + E1–E5, Q386 windows, Q381 plan, Q382 layout, Q383 scan image, Q385 Clear, origin/insertion wording) |
| Base · Female | `build/q309/viewer_base_female` | **Z** (not the own engine) | TiXsQe3eS5ehzN64Aozyth | v119 (same rounds) |
| Combined · M / F (frozen) | viewer_zan_vhm / viewer_zan_female | Z | FeFFPVVTEnPkDm2r7TyDFz / 1GEpFSCZexGZ1GnM1pXxuP | v88 / v101 |
| Imaging · M / F (frozen) | viewer_m_hr / viewer_f_hr | own | RRkf5ELjmk6E8iHdgfbTtq / 1nFD1WUQ7jyovz9vx9pn77 | v166 / v156 |
Hub: LyQVpCZcYWXQT5Ek8M984T. All artifact URLs are `https://claude.ai/artifact/<id>`.
## 4. How things are done
- **Single source → sync:** edit `viewer/<module>/*` (or `clinical/*.js`), run its `scripts/sync_*.py`
  (`--check` to verify); never edit a synced block in a template by hand. Engine-only code goes in both
  templates (`viewer/zan_atlas.template.html` Z, `viewer/atlas_viewer.template.html` own). Concurrent
  agents run syncs as `flock /tmp/nmsk_sync.lock python3 scripts/sync_X.py`.
- **build/ is gitignored and vanishes on a container rebuild.** Restore a page from its artifact:
  `Artifact read paths=[...] out_dir=build/q309/<dir>` then `python3 scripts/restore_built_page.py
  build/q309/<dir>`. Python deps may be missing too: `python3 -m pip install trimesh` (etc.).
- **Regen (once per batch):** `python3 scripts/regen_template_only.py all --src build/q309 --out
  /dev/shm/<tag> --ref build/q309 --expect-changed index.html,nmsk-ultrasound-inline,nmsk-ultrasound-tissues,nmsk-imaging-inline,nmsk-q309-layers,nmsk-pose-rig,nmsk-abbrev,clinical_ultrasound_tissues.json,clinical_ultrasound_tool.js,clinical_imaging_tool.js,parts_data.json,symmetry_q237.json,plexus_groups.json`
  → must end `REGEN_TEMPLATE_ONLY_OK`.
- **Verify** on `/dev/shm/<tag>/<dir>` (background, grep verdict lines only):
  `scripts/anatomy/q318/verify_toprow_q318.py`, `q319/verify_{spine_pose,search,nerves}_q319.py`;
  toolbar buttons are parked — press them with DOM `el.click()`.
- **Publish:** stage only changed files (cmp against `build/q309/<dir>`) in the scratchpad, publish
  `index.html` + `files` map to the artifact `url`. `Artifact list scope:files` gives paths; never read
  a whole page to republish.

## 5. Module map (where to look)
`viewer/selection` marking/show-only/fade/colour · `viewer/q301` toolbar groups (adoptAll, adoptSel,
focus) · `viewer/pose` pose rig, rings, spine levels, `__poseLive`/`__poseRev` · `viewer/q294/measure.js`
dist/angles/Cobb/circ/area/surf/vol/pix · `viewer/q303` nerve casing · `viewer/cut_cap` cut + band ·
`viewer/quickcard` click card (Q321, in progress) · `clinical/ultrasound_tool.js`, `imaging_tool.js`
(private; inlined at regen) · `scripts/anatomy/q236/abbrev.py` abbreviations · `scripts/model_log.py`.

## 6. Decisions on record
- 2026-11-13 freeze (§2). Base priority over reconstructed models; reconstructions revisited later.
- Measure: volume only for a closed manifold mesh; expected value only from a verified/derived/checked
  reference entry, else "No sourced value".
- Scan tool follows Pose (rest reproduces byte-identically); CT/MR stay on rest geometry.
- 2026-11-14, owner delegated these three to me:
  1. **Contraction bulging: not now.** No measured contraction shapes exist for these bodies; a bulge
     would be sculpted geometry. Revisit only as a badged rule-based model (volume conserved from
     published muscle architecture), and only after the Base work below.
  2. **The four give-up muscles per Base page: keep** as they are (repair attempts harmed neighbours).
  3. **Abbreviation clash (hand vs foot / forearm vs leg names → "X-L.2"): fix** — a ".2" must mean a
     second piece of one structure, never a different structure in another region.

## 7. On the live Base pages (rounds Q321–Q346; detail in docs/PROJECT_HISTORY.md)
Name card on every click (docked top-left, draggable, ⋮ menu; Related structures ▾ with adjacent / related /
functional group / muscle parts / myofascial lines / innervation families) · Muscle innervation mode (60
muscles, IZ bands 178/188) · Insertions view (origins/insertions by tissue class; 140/222 muscles placed) ·
injection clip on the posed body, overlays and saved readouts follow the pose · true (non-mirrored) view
with R/L marker · seamless skin (Base·F trunk line remains) · hand rig re-weighted, palmar arch above the
flexor tendons · Base·F: chest wall fix, perineal skin, motor points · phone one-row toolbar.

## 8. Open (Base pages) — see also "Other open" in §9
- Pre-existing test failures, not caused by recent work: `test_q255_us_rotation_thickness`,
  `test_q272_modes` ×2, `test_q298::test_relations_exist…`, `test_cut_mode_q197::test_slice_thickness_in_both_engines`,
  `test_q309::test_the_measured_counts…` (build/q309 has 436 muscular, pin says 434), `test_symmetry::test_every_reference…`.
- Own-engine pose hooks (`viewer/pose/glue_own.js`) untested in a browser — only frozen pages use them.

## 9. Next action
(Rewritten 2026-11-18 ~07:10 UTC. Detail of rounds Q353–Q365: docs/PROJECT_HISTORY.md, last section.)

**Live (until 2026-12-08):** Base·M **v111**, Base·F **v108** (Q379 chest borders + walls, `regen/q397`: index.html + geo_02/03; originals in `build/q309/viewer_base_female/*.q379` and `$S/q379/orig`; verified q393 ui, layers, cover, pose cd/rph, q309, ui, cards, camera, plan, undo, q347 (FHL start-scan flake passed on rerun); open: sternal crease, lower-edge band, inner axilla sheet, deltoid corner pair need a re-fit; 5 vertices of latissimus dorsi/triceps outside skin pre-existing) ; before that M v111 / F v107 = `regen/q396` (Q387 camera orbit + Q393 UI round; index.html + clinical imaging/needle/ultrasound js; verified: camera M/F both sizes, Q393 UI M/F both sizes, q344, q386, q382 layout, cover, layers, tint, clear, q347, plan, cards, undo, q380, pose cd; known: Q393 verifier check 'saved needle point drawn while panel open' failed on 4 of 7 desktop runs and passed on others (click placement timing in the verifier; probe flow works); q382 layout flaky; sync_symview_q237 --check anchor stale since Q390 (page already patched, pre-existing)); v110/v106 = `regen/q395` (Q392 second nerve round: index.html + geo_00/01 changed; verified nerves q319, pose cd/e/rph, q347, cover, layers, q309, cards, ui, undo, plan, resize, layout OK; pose part b has the known limits: femoral a/v −12/−13 %, sciatic +15 % length, biceps/cephalic/brachial at elbow; obturator, roots, sciatic LT, median M inside biceps remain in `verify_nerve_course_q388` 8 FAIL M / 5 F); v109/v105 = `regen/q394` (Q389 cover + Q391 layers on top of v108; only index.html changed; published 2026-11-23; verified: cover/layers/q309/tint/clear/pose cd+rph/ui/undo/q380/plan/q381/q347/cards/resize OK; q382 layout verifier flaky on timing: chip-timer and chooser race, same race reproduces on v108); v108/v104 = `regen/q392` (Q388 sciatic reroute + Q390 tint; files: index.html, geo_00/02, parts_data, symmetry); v107/v103 = Q384 + Q386 (`regen/q389`); before that v106/v102 (1795348134-6f38 / 1795348137-0d76) = `regen/q386` + only `clinical_needle_tool.js`
of `regen/q387` (owner 2026-11-22: "origin = proximal attachment, insertion = distal attachment" — the tip options and the
"no data" line say so; the placed data follow that convention: no limb muscle has its origin distal to its insertion;
trunk / scapular ones are origin = axial end). v105/v101 was `regen/q386` (regen of
build/q309 at commit d941be4; sent `pub18/<dir>`: index.html + clinical_needle_tool.js, clinical_ultrasound_tool.js,
clinical_ultrasound_tissues.json). Verdicts, all run by the main thread: `v386/` (26 runs, all OK: q385 ×4, q344 ui
both pages both sizes + clinical ui, q382 layout F 390, q380, q329, q367, q347, q325, q368 both pages, q343 M, q321
both) on q386; `v385/` on `regen/q385` (differs from q386 only in the Clear button's phone placement): q383 image
M/F, drag, menu, q317, q381 ×2, q382 layout ×4; `v382/`: q381 all 8 runs. Known and unchanged: q291 @390 "mode
entered by a tap on its tile" fails on the live v104 page too (stale verifier; q383 menu / q344 clinical enter the
mode on a phone); Base·F q334 keeps its 4 FAILs. Load-sensitive (pass on a rerun): q382 "storage disabled: a box
still drags", q382 phone double-tap on Base·F (verifier repeats it once), q344 "Labels (compact)" 390.
Before a publish with supporting files, `Artifact list scope=files` on the page (the tool refuses otherwise).
Earlier sets: v104/v100 on `regen/q380` (docs/PROJECT_HISTORY.md, "2026-11-19"), v102/v98 on `q376`.
On the live pages since v95/v90: Q354 cards, Q355 UI, Q353 `chest_tuck,head`, Q357 in-bone conform, Q358
perineal skin, Q364 eye colours + rigid Base·F globes, Q365 head nerves, Q360 seamless Base·F chest skin,
Q367 plan-first injection mode, Q368 name-card colour swatch + ADD menu, Q362 "Rectum and anal canal" label,
Q372 skin wall pass, Q377 Base·F head skin de-spike, Q378 + Q380 undo steps.

**How work runs now (learnt the hard way):**
- Judge geometry/skin only on a REGENERATED page. Regen to DISK: `--allow-disk --out <scratchpad>/regen/<tag>`
  (/dev/shm is wiped by container restarts — three this week); `--expect-changed` also needs
  `nmsk-colours,nmsk-calibre` and all geo files of both pages.
- One browser lock (`flock /tmp/nmsk_browser.lock`), 4 CPUs: keep my own queue short (≈10 runs), agents
  batch their runs; a second lock was refused by the permission system — do not work around it.
- Checkpoint agents' files as "work in progress" commits, but NOT data/ files while an agent's regen runs
  (regen aborts on "tracked data/ files changed"). Agents kill their own jobs by PID only.
- Load-sensitive verifier checks pass on a quiet rerun: q344 "Labels (compact)" 390, q347 "FHL scan start".

**Running / queued (owner's requests of 2026-11-17 are marked ★):**
- ★ **UI map: complete** (scratchpad `uimap/inventory.json`, 3115 items, 260 stages; source `scripts/uimap/`).
  Dashboard: https://claude.ai/artifact/ACxx8vDbimhPWdgDJ98gT8. The owner's decisions are db documents in
  collections `decisions` and `groups` — none saved on 2026-11-18; **read them with ArtifactData before any UI
  rework** (this session is not woken when he saves). The map predates Q381–Q385.
- **Closed and live, detail in docs/PROJECT_HISTORY.md ("2026-11-18", "2026-11-19"):** Q362, Q366, Q372 + Q375
  (skin weld, source `scripts/anatomy/q334/seams_weld_q334.js`), Q377, Q378, Q380. Left from them: dorsal
  toe-base line (faint), faint Base·F philtrum / lower-lip lines, chest WITH walls not re-applied, axillary step R.
- Owner's requests of 2026-11-19 (Q381 planning, Q382 layout, Q383 scan image, Q385 Clear) are live since v105/v101; detail in docs/PROJECT_HISTORY.md ("2026-11-19 requests, archived 2026-11-23").
- **Q384 pose — PUBLISHED v107/v103 (2026-11-23):** detail, known limits and pipeline in docs/PROJECT_HISTORY.md ("Moved from PROJECT_STATE 2026-11-30"); verifier `scripts/anatomy/q384/verify_pose_q384.py` (same 11 '!!' lines is the guard).
- ★ **Owner 2026-11-22/23 requests (all built and published: Q388+Q390 in v108/v104, Q389+Q391 in v109/v105; Q392 nerve patch applied and live v110/v106; originals in `$S/q392n/orig/`; next = Q387 camera, Q379):**
  **Q388** sciatic/all-nerve audit (docs/Q388_nerve_course_audit.md) — sciatic reroute APPLIED to `build/q309` (originals in `$S/q388n/orig/`, hashes
  in `$S/q388n/patched/SOURCE_SHA256.txt`) and live in v108; other wrong nerves NOT fixed (median/ulnar/MABC inside biceps, musculocutaneous,
  plexus roots, obturator, LFCN, Base·F axillary) = next nerve round. **Q390** tint on click (merged, live v108). **Q391** muscle layers by 30
  textbook regions (cited, conventions badged) + gentle muscle-by-muscle hide (`viewer/q309/mushide.js`) merged, committed 7d57848, live v109/v105. **Q389** optional underwear display cover (`viewer/cover`, regen block `nmsk-cover`, off by default, badged "display covering, not
  anatomy"; picks pass through; limits: anatomy shows at groin in big hip poses, crude pouch, not verified with measure/scan/planning modes)
  merged 27d247b, not yet published. **Q387** unlimited camera rotation not started (camera assumed, unconfirmed). Q379 done (v108).
  Owner chose the recommended order: publish Q384+Q386 (done) → sciatic (done) → Q389/Q391 → other nerves.
- ★ **Owner 2026-11-23 (late): Q387 camera (unlimited orbit, ROM untouched) and Q393 UI round (Labels entry in the bar, Settings tree + Settings search, imaging/scan/needle panels in titled one-at-a-time sections with short text, centre needle marks fixed (CT/MRI auto-cut and saved needle points), figure keeps >= 60 % of the width) PUBLISHED v111/v107.** Limits: CT/MRI or scan split screen keeps the image panel at 50 % width; phone bar still over the top of the figure; centre mark cause is the agent's best explanation, owner's own session not seen. Q379 waits.
- ★ **Owner 2026-11-25 (top priority): everything that belongs under the skin must be under it.** Q394 + Q398 + Q399 + Q400 + Q402 + **Q403 published (Base·M v118, Base·F v115), still PARTIAL (`Q394_UNDER_SKIN_FAIL`, undocumented 0; see the Q400-Q403 bullets below)**. Q399 found the census was blind on single-sheet/thin skin (toes, mental region) and completed it (+ per-digit test); most 'Q398 regressions' were test artefacts. Re-judged in 8 states: Q398 skin offsets undone where they made things worse (M toes L/hands/mouth/urogenital; F mouth, arm, elbows, buccal, thorax R, submandibular R), per-digit toe/finger offsets kept (≤ 4 mm total), structures refit (M 54 / F 84). Verifier `Q394_UNDER_SKIN_FAIL`, undocumented 0 (M 813 / F 916 residuals); at rest M 65 / F 71 structures out (deepest 10.6 / 8.4 mm; toe digital nerves/vessels single vertices), worse-than-Q394 entries M 139→19, F 87→4. Open: toe digital nerves/vessels 2-6 mm, F maxilla 8.4 (bone spike, 3 vertices), F orbicularis oris 3.6, thin tubes on bone (great saphenous v. 1.4, ulnar n. 1.0), fingers ≤ 1.7, M alar cartilage 1.31, F fat_deep_abdomen trunk 7.4, pose-only M lateral pectoral n. L 70.6 / F latissimus L 45.3 (no rig change). Also fixed in `clinical/needle_tool.js`: 'Start scan here' ray aimed at an exact skin vertex could miss at rest (q347 FHL 361 mm) — now aims a hair beside it. Guards: q388 M 8/F 5 same, q384 same 11 '!!'. Detail `docs/Q399_under_skin.md`.
  - **Q400 PUBLISHED 2026-11-29 (Base·M v116, Base·F v113; regen `$S/regen/q400`, verifier re-run on the regenerated pages):** still `Q394_UNDER_SKIN_FAIL`, undocumented 0. Test made exact and validated on synthetic points (labels by visibility from outside — F 'maxilla 8.4 mm' was a swapped philtrum label; winding number; per-digit test 92-97 % sensitivity, toes ~6 % over-report); under it the Q399 pages have M 833 / F 1150 residuals -> after Q400 **M 499 / F 634** (F rebuilt after the last fat pass: 422 >= 0.5 mm, 43 entries worse than Q399 by <= 1.2 mm, all documented; undocumented 0 on both) (>= 0.5 mm 596 -> 358, 857 -> 418); rest M 75/840/18.7 -> 34/474/3.9, F 114/1145/17.0 -> 44/450/6.7. Structures placed by rule M 67 / F 108 (digits radial-only, sides kept); rig: M lateral pectoral n. L was bound to scapula/clavicle only -> mirrored (70.6 -> 6.0 mm), skin-follow weights M 71 / F 48 structures (attachments 0 lost). Open: shoulder flexion 120° (M 109 / F 119 structures to 27.6 / 39.3 mm; needs the SKIN's shoulder weights), toe dorsal digital veins <= 3.9 mm, F fat_subcut_thorax 6.7, F latissimus R 32 mm abduction, alar cartilage <= 0.9. Guards q388 8/5 same, q384 same 11, q347/q389/q344/q395/q367/q358/q336 OK, q393 only the known needle-point flake (F fails more under CPU load). Detail `docs/Q400_under_skin.md`.
  - **Q401 (2026-11-29): no change** — a skin re-weighting rule fixes abduction but worsens flexion (one weight set per vertex cannot serve both); led to Q402/Q403. `docs/Q401_skin_shoulder.md`.
  - **Q402 PUBLISHED 2026-11-30 (Base·M v117, Base·F v114; regen `$S/regen/q402`, only the page html changed: rig blob + pose.js):** axillary HELPER
    segments (`rig.helpers`, pose.js fk/planeShare/dqMix = q241/fk.py; old rigs bit for bit unchanged) + per-plane structure skin-follow (M 43, F 52).
    Still `Q394_UNDER_SKIN_FAIL`, undocumented 0: **M 499→484, F 634→611** (F 3 entries worse <= 1.6 mm, documented); abd M 2067→1599 v, F max 32.2→30.8 mm;
    **flexion 120° barely moves** (M 109→106, F max 39.3→32.4) — needs pose-space correctives, not weights. F skin unchanged (every variant folds).
    Guards same: q384 11 '!!', q388 8/5, attach 0/0, q389/q344/q393/q395/q367/q347/q358/q336 OK. Open: flexion 120° / abduction (F latissimus R 22.8 mm), F fat_subcut_thorax 6.7,
    toe dorsal veins <= 3.9, M alar cartilage <= 0.9, rig-size test (pre-existing). Detail `docs/Q402_axillary_helper.md`.
  - **Q403 PUBLISHED 2026-11-30 (Base·M v118, Base·F v115; regen `$S/regen/q403`, verifier re-run on the regen):** rest leftovers by rule (F fat_subcut_thorax 6.7→0, alar
    cartilages inward, toe veins; M toe veins L 3.9 / sup. fibular digital R 2.4 left) + **pose-space corrective** for the axilla (`rig.correctives`, 7×7 flexion×abduction grid,
    `viewer/pose/pose.js` corWeights/corApply = q241/fk.py cor_*; rigs without it unchanged). Still `Q394_UNDER_SKIN_FAIL`, undocumented 0: **M 484→402, F 611→493**;
    flexion 120° M 106→53 structures (max 7.1 mm), F 118→55 (max 25.4 mm: F skin itself opens). Accepted trade: skin-fold guard `skin_stretch_q401` now FAILS (M flex120 folded
    faces 203→233, F 458→475, F seam tear lengths up ≤ 15 %). Guards: q384 same 11 '!!' (phone-panel line flaky), q388 8/5, attach 0/0, others OK. Page F 15.1 MB (limit 16).
    Open: F flexion 25.4 mm / axilla skin tear, folds, muscle visible through skin openings, slider step M 28 / F 39 ms, rig-size test. Detail `docs/Q403_axilla_corrective.md`.
  - **Q404 + Q405 published earlier (M v119 / F v116):** seam weights (F axilla tear 200→0.7 mm), elbow/knee/hip correctives; Q405 imaging styles. Accepted trade: F fold guard +9/+12/+19 faces.
  - **LIVE 2026-12-27 15:46 UTC: Base·M v139 (1798386400-0f2d), Base·F v136 (1798386404-47af)**, HEAD = Q494 commit 570d0ff8 + docs, build `$S/regen/r27` = v138/v135 (Q483 info boxes, Q484, Q488 named heads `viewer/heads/*`, Q489) + interface sprint (owner 12-27, desktop+phone): **Q490** shell (Undo after Reset keeps the cut; phone: Undo pinned, 'hidden/Show all' strip under measure bar, 4 selection actions first sticky row, 44 px; `scripts/anatomy/q490/verify_shell_q490.py`), **Q491** scan tool (recursion fix: only a continuous CINE freezes; phone 'simulated' line above swap button/thumbnail = `markY`; fs bar 44 px; busy line; q479 parts 8, 9), **Q492** desktop (tour card off open boxes, `?` key sheet, `/` Search; phone Redo clear of Undo, cut box 44 px; `scripts/anatomy/q492/verify_shell_q492.py`), **Q493** imaging/injection windows (rectus femoris reflected head own fibre axis, rule-based; phone thumbnail press places probe; CT/MRI phone header 107->74 px; injection buttons 44-48 px; `scripts/anatomy/q493/verify_tools_q493.py`), **Q494** (rework of Q491: step CINE draws hidden views with a 1x1 box -> their wmLift 0 -> name laid on the watermark then jumped 56 px, F 390x844; `markBox()` uses the last on-screen view's box). Guards 0 FAIL: r26 `$S/qq9` (q490 q492 q482 q483 q461 q470 q409 q343 q493 q473 q488 q465 q440 q460 q474 q477; only q479 F 390 failed) + r27 `$S/qq10` (q479 M+F both sizes, q482, q473, q465, q440, q493 M). OPEN: q294 red (J full-screen split: paused probe dragged by hand leaves framed half); Esc does not close Labels; Undo/Redo message on open phone sheet 2 s; desktop Search list height / 1920x1080 scaling; dead phone 'use' button CSS rule; scheduled tasks cannot be created from this session ('only tasks bound to its own computer') -> CHANGELOG updated by hand; sprint owner questions (defaults shipped) in `$S/q49[0-3]/_summary.txt` section 3.
  - **Q482 DONE 2026-12-25 (8bf6676c, live M v137 / F v134, build `$S/regen/r21`)**: phone module sheets open in peek (30-35 %, half 55 %, landscape 33-45 % width), title row / handle cycles peek>half>full, '–' folds to a 48 px bar, common controls pinned, hint card small at top, Hidden chip off the tiles; modes.js/css, innervation, attachments, layout, tips, showall, needle/ultrasound/imaging tools. Check `scripts/anatomy/q482/verify_phone_sheets_q482.py` 696/696 (r20 fails 118/320). Guards OK on r21 except q479 phone freeze-long step-back (fails on r19/r20 too when run alone: timing). q383 menu test edited to accept pinned controls. Open: ultrasound/comparison open on image (not body)? scan pane 9 pictures at 360 px; real phone untested. Denver STL ARRIVED 2026-12-25 on owner's laptop `C:\Synch OneDrive\OneDrive\CLAUDE-TRUSTED\NMSK` (attached via Remote Control, host laptop-ofjcaidl, Bash/Read with `_host`; zips Final 3D STL Models M/F + MetaData M/F + femors; stats JSON `C:/Users/razle/AppData/Local/Temp/dvh_stats.json` from `dvh_stats.py`; 256 structures, mm, edge 1.2/1.8/0.6-0.9 mm bone/muscle/cartilage, closed). Next: check round Base-M legs only (stats table, compare to Base meshes, proposal only; owner said yes). Scheduled tasks deleted 12-25 (cannot exist while folder attached): re-create daily log `CRON_TZ=Asia/Jerusalem 47 22 * * *` + 3-day guidance review `33 18 */3 * *` after owner disconnects (prompt texts: scratchpad `trig/daily.txt`, `trig/review.txt`).
  - **Q481 DONE 2026-12-24 (a3fd81ab, live M v136 / F v133, build `$S/regen/r20`)**: the "no mesh" gap in CT/MR/US is NOT closed, only named: filler is mostly another person's soft tissue (VH) carried by bones (Q295), 75-97 % lies between muscles and skin. Tap/read-out now says "≈ muscle (rule-based / our convention, d mm)" within 4 mm, "between muscles and skin" otherwise, else "no mesh"; tissue classes/HU unchanged. `scripts/anatomy/q481/verify_gap_q481.py`. Open: draw skin-side filler as subcutaneous fat (changes CT/MR values)? needs Base-own imaging or soft-tissue registration; Denver leg STL (403, manual download). Owner log: `docs/CHANGELOG.md` (daily; scheduled task deleted 12-25, see Q482 line).
  - **LIVE 2026-12-23: Base·M v135, Base·F v132** (HEAD 38dee563, build `$S/regen/r19`) = v134/v131 + Q479 + Q480. **Q479 ultrasound** (`clinical/ultrasound_tool.js`, needle_tool, imaging_tool; `scripts/anatomy/q479/verify_us_q479.py`+`audit_unlabelled_q479.py`): probe editable during cine (image follows), abbreviations in structure search, probe-side priority, text on image/outside/hidden, steady labels in cine (≤12 px step), freeze + ❙◀ ▶❙ + ←/→, unlabelled muscles: phone label-limit bug fixed (muscles exempt) + imaging gaps with no muscle mesh now marked 'no mesh' (REAL MODEL GAP: muscles thinner than imaging, % unlabelled M forearm 4.4, shoulder 14.9, foot 12.2; F thigh 6.5; needs muscle refit = anatomy work); q465 verifier relaxed for 'no mesh'. Known: q479 step-cine 'old seat' flaky 1/16 (F desktop, passed on rerun); `pump()` '// Q325' comment swallows `perf.last=`; motion text under 'simulated' badge on desktop. **Q480 innervation** (`viewer/innervation/innervation.js`, `data/anatomy/innervation_q480.json`, `scripts/anatomy/q480/`): per-part nerve colours (19 two-nerve muscles; rule splits badged 'rule-based / our convention'; variants as thin stripes with literature %), myotome strictly by root, plexus level selector Root/Trunk/Division/Cord/Nerve; FPB heads told apart by depth only (CHECK); FDP/adductor magnus/subscapularis borders our rule. Guards on r19: q480 q465×4 q473 q440 q450M q453M q475 q477 q474 q470 q460 q409 q461F q462 q452 OK; q476 F phone fails (software-GL frame gap, also on r17). Previous v134/v131 = Q478 (POSE rig glide offsets, `scripts/anatomy/q478/glide_q478.py`; KNOWN deep elbow flexion artefacts: M cephalic v. through skin ≤3.8 mm at 120°, branches part from trunk ≤5–8 mm, M cubital nodes −18 %; muscle length limit dropped by owner 2026-12-23, vessels/nerves keep 12 %; q384 part_touch race not fixed; F index.html 16.6 MB, limit 32); v132/v129 = Q476 (POSE freeze: the empty chip-row box `#sa-bar` ate touches over the thighs/knees in Pose after innervation mode on phone (q344.css top:auto + q300 pointer-events); Play looped and overwrote every pose edit -> `nmsk-pose-take` event stops Play when the user grabs the body; verifier q476 + q475 q474 q470 q460 q409 q461F OK; ) ; v131/v128 = Q475 (innervation window tab 'Cutaneous nerves': 55 nerves, 125 skin regions = 30 single/87 mixed/8 unresolved (digits, nails), every choice 'our convention', 9 nerves 'recalled/unverified' need textbook check, Hebrew names unreviewed; guards q475 q470 OK) + Q474 (MCL flow: Search row 'הדגש' button = select that side + all others 50 % + fly camera, 3 taps from mode wall instead of 6; box add-ons '+ שלד הברך' (rule-based), adjacent chips (sartorius), 'בלי עור ושומן' optional (our convention, default off), undo; guards q474 q409 q460 q464 q321 q441 q461F q440 OK; open: MCL seen almost edge-on, quick card has no own button, kept-whole system stays out of fade) + Q473 (scan-image colour layer/labels/pulse registered to the grey image: the skin-seat shift was added twice, up to ~43 CSS px in continuous long slides; 3-D fibre lines now opt-in, other-frame planes opt-in, legend line) + Q461 (phone layout + on-screen keyboard) + Q462 (Play for a muscle, hint, first-visit tour) + Q463 (5 UI items) + Q464 (superseded F shapes removed at load, honest fade, 'highlight system' chips) + Q465 (scan-image labels follow the image shown, abbreviation key, tap-label card) + Q470 ('Muscles & nerves' entry, bone browser, ligament switch) + Q471 (CT/MRI Fill / Outline only: global, per tissue group, per structure; scan-image 'outline' choice untested in browser) + Q472 (ITB drawn as a filled band ~2.2 mm M/1.8 mm F instead of a 1-px sheet; zoomed CT/MR no longer turn fat/skin ring into air; ACL double mesh; 0 unmapped structures not on `scripts/anatomy/q472/accepted_unmapped_q472.json`; 4 rule-based class mappings). Guards OK on r10/r11 (q461 q462 q463 q464 q465 q470 q471 q472 q440 q460 q409 q321); known fails: q465 F 390 deltoid-humerus label (O1), q420 cine drift + tour box (pre-existing), q450/q453/q451@390 (pre-existing). Container restarts kill queues. OPEN: Q472: gingiva/nasal mucosa/soft palate/uvula (both), nipples/areolae/perineal body/CT breast (F) unmapped (owner class decision); ITB scan-image thickness now 2.2 mm vs earlier 1.1 mm (table cites ~2.4 mm; owner confirm); ACL/transverse ligament covered by cartilage mesh, ossicles, abducens, piriformis nerve (F) painted over; broken meshes never drawn: posterior spinal roots, splenic nodes (M), intrapulmonary nodes (F); linea alba + interosseous membranes may deserve fill. Q471: single structure only by tapping it; first-pass slice briefly filled. Q465: O1-O7 (see `$S/q465/status.md`). Q470: q451 phone crash (pre-existing), bones alphabetical. Q464: F hides 11 shapes on purpose (psoas minor, 8 HRA sculpted, ovarian suspensory R) - owner to decide removal. Q453 abducens on F 390; Q451 coverage gaps; Q450 dermatome map recalled/unverified; Q460 sciatic proximal greyed; Q441 Search jump unconfirmed on device; Hub 'Open viewer' cause unknown; real iOS/Android keyboards untested; frozen models untested. RUNNING: nothing. Q473 open: q289 verifier opener stale, phone menu has no legend/toggles for the two 3-D layers, long-slide probe positions ~3 mm off skin. Model review 12-19 done (no change); next ~12-22/23. Env: $S=/tmp/claude-0/s/746410109552/scratchpad; python playwright MUST be 1.63.0; expect-changed in $S/expect.txt (+attachments_q451.json,nmsk-attachments,nmsk-ultrasound-inline,clinical_ultrasound_tool.js,clinical_imaging_tissues.json,nmsk-imaging-tissues). Publish: files map only changed siblings, always capabilities {downloads:true}. Earlier: **v126/v123** = Q441+Q450 (muscle innervation: search/mark, roots axis, plexus bar, dermatome skin view; dermatome map region-level, 'recalled/unverified'). Container rebuilt 2026-12-11: build/q309 restored from live; python playwright MUST be `pip install playwright==1.63.0`; $S=/tmp/claude-0/s/746410109552/scratchpad; expect-changed list in $S/expect.txt (+attachments_q451.json,nmsk-attachments). Before that: **v125/v122** = v124/v121 + Q440 (US mode: scan-image labels none/abbr/full + font size, display by tissue group, pinned tissues, arterial pulse 40–160 bpm, CINE play/pause pill in full-screen view; pulse literature numbers labelled 'recalled/unverified' on the page: 8%/5% diameter change = our convention; no Doppler). Q441 RUNNING. Before that: **v124/v121** = the v122/v119 content below + Q430 fade, Q431 muscle sites (in `regen/q421`), Q432 memory library (`viewer/library`, ZIP with state.json/image.png/model.glb/notes.txt) and Q433 (files the page generates go through the viewer's `downloads` capability via `NMSKSave`, link as fallback; artifacts publish with `capabilities:{downloads:true}` -- NOTE: always pass it on later publishes or the stored declaration is kept only when omitted). Q441 (Search window jump, selection colour button, default light-blue + colour question) RUNNING (agents a3f6065, a9cfa03; briefs `$S/q440/brief.md`, `$S/q441/brief.md`). Earlier: v122/v119 (2026-12-08) (build `regen/q420` = main 98cbffc + ed7a269…; files index.html, clinical_{imaging,needle,ultrasound}_tool.js, new `clinical_muscle_sites.json`). Contains Q410 figure window (name card left to its own placement on wide screens, user-sized boxes skipped, phone dragged card kept above the band line), Q411 scan injection, Q420 X-ray dual-energy soft film + CINE fix + one Imaging/CT-MRI window, Q421 every window movable/minimizable/close keep-or-discard (`viewer/layout/windows.js`), Q422 needle fallback + split into 2+ injections, Q430 fade level + bone floor, Q431 muscle-only injection (six sites, up to 3 approaches by preference; table `clinical/data/muscle_sites_q431.json`, build script `scripts/anatomy/q431/`). Guards on q420: Q410 F/M, q386, q321, q409, q421 M/F, q420 M, q430 M, q431 M all OK; q420 F fails only a 3 px figure drift in CINE (pre-existing 1–3 px); q393/q368/q406/q410 other sizes passed on earlier builds q416/q418, not rerun on q420.
  - **Open from this round:** Q432 untested: restore of scan/imaging settings, needle direction mode, saving inside planning workspace; labels not in the PNG; g …(see PROJECT_HISTORY)
- **Usage:** the account's 5-hour limit stopped agents AND the main session four times (2026-11-19 ×2, -20, -21).
  Rules now in `docs/MODEL_GUIDANCE.md`: at most two agents, at most one on the expensive model; every agent keeps
  `notes.md`. In practice ONE agent + the main thread's queue is what survives a window. When an agent stops near
  its end, finish its verification in the main thread instead of resuming it (resuming re-reads its whole context).
- Verification pattern that worked: a git worktree at HEAD with the unfinished round's files checked out at the
  live commit (`git worktree add --detach $S/wt… HEAD`), regen from it with absolute `--src/--ref build/q309`.
- Small UI leftovers: the ADD button reads "ADD" only (owner wrote "הוסף / ADD"); the adjacent list (82
  rows for biceps) fills a phone screen; joint-space tip target picks the largest bone interface (radiocarpal
  → lunate/hamate); clip-view markers ≈ 7 px; Safety size classes are a stated convention (books give none).

**Still wrong on the live pages:** Base·F chest: soft sternal crease, a step at the right anterior axillary
fold; Base·F vulva patch coarse and jagged, thin
gracilis slivers; dorsal toe-base line (faint); pupil has no mesh (lens made clear instead); third occipital
nerves nearly cross at the nape; nerves held by their rules (XI→SCM R, XII lingual L on M, femoral/tibial
muscular branches, anococcygeal, dorsal n. of clitoris, cranial ganglia); in-bone leftovers (testicular
veins, posterior circumflex humeral, calcaneal branches); skin tears in large poses; seams on toes /
finger bases; kidneys (both bodies) and small bowel have no usable real source (owner's call, below); the rest of
`docs/Q363_organ_audit.md` (pericardium, scrotum, choroid, conjunctiva, sinuses, tongue intrinsics,
jejunum inside-out); 96–102 single bones show their group record on the card.

Regen --expect-changed (current): index.html,nmsk-ultrasound-inline,nmsk-ultrasound-tissues,
nmsk-imaging-inline,nmsk-q309-layers,nmsk-pose-rig,nmsk-abbrev,nmsk-q306,nmsk-colours,nmsk-calibre,
clinical_ultrasound_tissues.json,clinical_ultrasound_tool.js,clinical_imaging_tool.js,clinical_needle_tool.js,
clinical_motor_points.json,clinical_injection_guide.json,clinical_vessel_calibre.json,parts_data.json,
symmetry_q237.json,plexus_groups.json,innervation_q322.json,groups_q342.json,__ANATOMY_manifest,
__ANATOMY_files, and the four `atlas_viewer_<page>_geo_0{0..3}.txt` of both pages.

**Owner's books** (Dropbox `/claude`, KNOWLEDGE ONLY: facts + page citations; no prose/figures copied; PDFs
never in the repo): nine PDFs in the scratchpad `refs/` (re-download with Dropbox `download_link` + curl
after a rebuild; network is unrestricted since 2026-11-16). Never touch other Dropbox folders.

**Decisions taken by the main thread (owner delegated):** vulva skin accepted as an overlapping real
surface; "horizontal" myofascial class shown disabled (no sourced line); rule-based muscle-part partitions
are NOT drawn (parts without a mesh are listed greyed); palmar conform approved; Q348 geometry findings
applied through guarded conform scripts (Q349/Q350), a structure whose guard fails is left as is.
**Owner's open calls:** resend the scan reference picture (fasciae) and the pose screenshot (neither reached the disk); scan-mode badge "סימולציה מהמשים" (typo? pinned by two tests); larger breast gap on
Base·F (`_r` pectoralis thin, R/L 0.76); **kidneys, both bodies** (asked 2026-11-18): rule-based from the
books, or the real CT kidneys moved to the book level T11–L3 with the shift recorded (my recommendation), or
none; small bowel: rule-based or none; a second browser lock (refused by the permission system); unfreeze question for the mirrored frozen pages; the neonatal-procedures "Atlas" PDF
(uploaded by mistake?).
**Do not run** `sync_learn_q283.py` / `sync_hub_link_q251.py`: the template is ahead of their source (Q312
edits were made in the template); running them reverts Q312.
**Other open:** Base·F trunk seam (geometry build); deltoid middle-belly motor rule on Base·F; 82
muscles/body without attachment points; teres major IZ band (no rule); Base·F latissimus iliac IZ bands (7.5 mm from the muscle); 7/10 (M) and 9/10 (F) finger sides keep the nerve dorsal to the artery; superficial venous palmar arch ~9 mm too deep; no median nerve trunk mesh (at-risk rows say so); thumb CMC rest pose outside its
ROM; 63 muscles' root levels unchecked; `test_q298::test_relations_exist…` fails (derived relations lack
new foot ids); Q292 `lib292.push_dir` decay bug unfixed in the library.
