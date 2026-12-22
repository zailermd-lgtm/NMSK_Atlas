# Which Claude model to use for which work in this project

Owner's instruction (Q319): *"produce a guidance file for using the different models and work by it
when starting the various agents, to save tokens and still keep the results good. It may take a
little longer, but not too much — that is a price I am willing to pay."*

So the trade this file makes is deliberate: **a cheaper model or a lower effort is allowed to take
more turns, but it is not allowed to produce a worse answer.** Where a task has a history of being
got wrong by guessing, it goes to the strong model regardless of price.

Read this file before dispatching work. It is compared against the real usage log every three days
(see *Keeping this file honest* at the end) and rewritten from what the log shows, not from opinion.

- **Guidance:** this file.
- **Log of what actually ran:** `docs/model_usage/usage_log.jsonl` (+ `scripts/model_log.py`).
- **Reviews:** `docs/model_usage/reviews/` — one dated file per review.

---

## 1. The models, and what they cost

Prices per million tokens, from the `claude-api` skill's table (cached 2026‑12‑10; re-read
2026‑12‑22: Opus 5.6 and Sonnet 5.6 added, prices unchanged). Always re-read that table in a review rather than trusting the copy below.

| Model | id | in | out | cache read | context |
|---|---|---|---|---|---|
| Opus 5.5 | `claude-opus-5-5` | $4 | $20 | $0.20 | 1M |
| Opus 5.6 | `claude-opus-5-6` | $4 | $20 | $0.20 | 1M |
| Sonnet 5.6 | `claude-sonnet-5-6` | $2 | $10 | $0.10 | 1M |
| Opus 5 | `claude-opus-5` | $5 | $25 | ~$0.50 | 1M |
| Sonnet 5.5 | `claude-sonnet-5-5` | $2 | $10 | $0.10 | 1M |
| Haiku 5.5 | `claude-haiku-5-5` | $0.10 | $0.50 | — | 1M (prompts >100K: $0.50 / $2.50) |
| Fable 5.2 | `claude-fable-5-2` | $8 | $40 | $0.20 | 1M |

**The cache-read column is the one that decides the bill here.** Measured on this project's own
session on 2026‑11‑11: 155.9 **billion** cache-read tokens against 23 M input and 453 M output. A
long session re-reads its own context on every turn, so the cache-read price is multiplied by the
number of turns, while the input price is paid once. Opus 5.5 reads cache at 2.5× less than Opus 5;
Sonnet 5.5 at 5× less.

**Opus 5.6 / Sonnet 5.6 (new 2026‑12‑22).** Same price and cache-read price as the 5.5 models, so on
cost alone they are interchangeable; the log has no run on them, so no routing row changes (rows keep
naming 5.5). They also need 30-day data retention, cannot turn thinking off, and default to `medium`
effort. If a later review wants to move a row to 5.6, run one round of that row on it first and
compare its `rework_of` and verifier results with the 5.5 rounds.

**Consequence, and the first rule of this file:** never run this project on Opus 5. Opus 5.5 is both
newer and cheaper on every axis. There is no task for which Opus 5 is the right answer.

---

## 2. Routing table

Pick by **what kind of wrongness the task risks**, not by how big it feels.

| Kind of work | Model | Effort | Why |
|---|---|---|---|
| Wiring an existing pattern into one more place: a new group entry, adopting a button, a CSS rule, a new field on a panel | `claude-sonnet-5-5` | `medium` | The pattern is in the file next to it. Half the price of Opus 5.5 and a fifth of its cache read. |
| Search / selection / colour plumbing, `colOf()` overrides, the systems list, the navigation-tool picker | `claude-sonnet-5-5` | `medium` | Known seams, named in `PROJECT_STATE.md`; the failure mode is a typo, not a wrong idea. |
| Geometry and measurement that must be *correct*: area, volume, circumference, Cobb, expected imaging value per pixel, ROM limits, pose kinematics | `claude-opus-5-5` | `high` | A plausible-looking wrong formula is the worst outcome this project can ship, and it will not announce itself. |
| Anything crossing module boundaries: worker protocols, cache invalidation (`rasterKey`, `axisCache`, `frames`), the pose rig against the engines, the two engines against each other | `claude-opus-5-5` | `high` | Every real bug found in Q318 lived in a seam: a debounce with no ceiling, a constant declared in the wrong scope, a system key the batching loop never visited. None were visible in the file being edited. |
| Debugging something that is reported broken and whose cause is not yet known | `claude-opus-5-5` | `high` | See above. Cheap models are fine at applying a diagnosis and poor at forming one. |
| Anatomical fact work: ROM tables, tissue properties, ligament subdivision, citations | `claude-opus-5-5` | `high` | The standing rule — real sources only, never fabricated geometry — makes a confident invention far more expensive than any token saving. |
| Running a test suite, a build, a regeneration; reading a log and reporting pass/fail | `claude-haiku-5-5` | — | No judgement required. Must return only the verdict lines, never the log. |
| Mechanical sweeps: rename across files, apply one known edit to six build dirs, collect ids from a manifest | `claude-haiku-5-5` | — | Verify the result with a test, not by reading it. |
| Something genuinely stuck after a strong-model attempt has failed twice | `claude-fable-5-2` | `high` | Twice Opus 5.5's input/output price but the same cache-read price, so on this project's bill the gap is smaller than 2x (unmeasured). As the weekly-limit stand-in for Opus rows: 2 of 3 clean (Q378, Q381); Q383's scan constants were recalled, not sourced, and redone by Q407. Under its own name once (Q400, after three Opus partials): the largest step of that chain, no defect rework. Escape hatch, not a default; record in the log why it was needed. |

**Effort.** Opus 5.5 defaults to `medium`, which is below where this project's hard work wants to
be, so set it explicitly. Do not use `max`: on the tasks above it has not been shown to buy anything
over `high`, and it is the most expensive setting there is. Prefer *Opus 5.5 at lower effort* over
*Sonnet at high effort* when the task has any correctness risk — a stronger model thinking less is a
better trade here than a weaker model thinking more.

---

## 3. Rules that save far more than the model choice does

Measured in the Q318 round. Each of these cost real tokens before it was fixed.

1. **Never read a published artifact in full to republish it.** `action: "list"` with
   `scope: "files"` is enough: it names the paths, which is all a `files` map needs. One full read of
   a built page costs ~15 k tokens and there are six pages. Read the page itself only when its text
   must actually be inspected.
2. **Send only what changed.** On an artifact update, files left out of `files` are kept. The
   geometry sidecars are 14 MB each and never change; listing them again is pure waste.
3. **Browser checks run in the background and return their verdict, not their output.** Every
   `verify_*_q*.py` prints `OK` / `FAIL` lines and a final `_OK` / `_FAIL`. Grep for those. A
   headless-Chromium run that is allowed to print freely will dump a page's worth of DOM.
4. **One regeneration per batch of changes, never per change.** `regen_template_only.py all` takes
   about four minutes and rewrites six pages. Finish the batch, then regenerate once.
5. **For a fast iteration loop, patch the built page in `/dev/shm` with the same string replacement
   as the source**, test there, and only then regenerate properly. This turned a four-minute cycle
   into seconds while hunting the multislices bug.
6. **Delegate verbose work, return a summary.** A subagent's whole output does not enter the main
   thread — only its report. Test runs, log analysis, exploration and doc fetching belong there.
7. **Targeted `grep` for a symbol beats opening a file**, and a large file is opened by line range.
   `viewer/zan_atlas.template.html` is ~15 k lines; a bare `grep` of a common word in it has
   produced a 220 KB tool result in this project.
8. **Quote paths and line numbers instead of pasting code** into the reply.
9. **One shared browser, one lock.** Every browser run goes through `flock /tmp/nmsk_browser.lock`;
   never a sleep-wait loop. The lock does not create capacity: with three agents plus the main thread
   queued, agents waited ~70–80 min each (Q347, Q354; Q337 134 min wall). Dispatch so that no more
   than two browser queues compete at once; give the others non-browser work first.
10. **Background shell commands end at 2 h** (the tool's limit). Split a long verifier queue into
    runs that each finish well inside it, rather than losing the tail of one long run.
11. **Verify on a regenerated page, never on `build/` or a raw copy**, whenever the change goes
    through the builder or touches skin/geometry that the page welds at load time. Q325's fix never
    reached the pages (builder not in regen); Q353's first rule broke the load-time skin weld only
    visible after regen.

---

## 3a. Scope of every task: the two Base models only (owner, 2026-11-13)

The imaging-based and combined models are frozen. Brief every agent to verify on
`build/q309/viewer_zan_atlas` and `build/q309/viewer_base_female` only, to regenerate only
`base_m base_f`, and never to publish a frozen page. Verifying on a frozen page is wasted tokens.

## 4. How to dispatch an agent under this file

When starting a subagent, state in its prompt: the goal, what has already been ruled out, the files
worth reading **by path**, and the scope boundary. The prompt is the only context it gets.

- Give it the model from the table above; pass `effort` only where the table names one.
- Point it at the one or two files it needs, not at the repo.
- Tell it to return a short report: what changed, what was measured, what is still open. Not the
  diffs, not the logs.
- A check it could run in three tool calls is not worth an agent. Run it inline.
- Never let two agents edit the same file — shared data files (`pose_rig_*.json`) included; those
  are written only through their apply script, never from an agent's private copy (Q336).
- **Hand back only with its own verdicts**, on both Base pages; a failing or unfinished run is
  reported as such, not as done (Q321 card agent, Q347 first hand-back: 2 FAIL / 1 crash).
- Subagents cannot Write report files (the harness refuses); the report comes back as the hand-back
  text, sent once (Q337, Q344-B).
- **A Sonnet-row brief that touches mode switching or the regen/build path must say so**, and name
  the regenerated page as the place to verify. Two of the three Sonnet defects in 2026-11-14…16 sat
  there (Q325 builder, Q355 mode-switch parking), not inside the pattern; the third was an early
  hand-back (rule above).
- **Limits cap the number of agents, not just the price (2026-11-19).** At most **two agents at once
  in total**, and at most **one Fable-high** among them: two Fable-high plus one Sonnet exhausted the
  5-hour limit twice in a day and stopped every agent *and* the main session each time. Anything
  beyond that waits for a slot.
- **If the routed model is at its weekly limit** (Opus 5.5 hit it 2026-11-18, reset
  2026-11-22 13:00 UTC; Opus rows have run again since: Q388…Q398 and Q401…Q409): rows that
  risk a wrong answer (geometry, anatomical fact, cross-module, unknown-cause debug) either wait or go
  to `claude-fable-5-2` `high` (one at a time) — never to a cheaper model; Sonnet 5.5 `high` is allowed
  only for rows the table already gives Sonnet; Haiku rows are unaffected. Record the substitution in
  the log (`followed=false`, note why).
- **Each agent keeps progress notes in its scratch dir** (done / ruled out / next step), so a limit
  stop costs a resume, not a restart.
- **Log every agent stretch with its model, its effort, and the completion notice's
  `subagent_tokens` and tool-use count in `--notes`.** `get_session` sees only the main thread, so
  without this a subagent entry is blind (review 2026-11-13: 3 of 8 entries were). **Pass `--model`
  explicitly for a subagent entry**: 9 of 78 subagent entries (Q379, Q399 among the last eight) carry
  no model, and then "was the row followed?" cannot be answered from the log. An agent resumed
  after a limit stop: add up every notice's counts and say so in the notes (review 2026-11-22: 4 of 4
  resumed agents were logged "tokens unknown").
- **One entry per agent stretch, written at hand-back, not at dispatch** (Q400 has a dispatch entry
  and a result entry naming different rows). **`followed` means the row's model *and* effort**: Q402
  ran at `low` under a `high` row and was logged `yes`. **Start `rework_of` with `defect:`,
  `open list:` or `owner:`**, so a review can tell repair from continuation (review 2026-12-01: of 10
  `rework_of` entries, 1 was a defect, 6 an open list, 3 an owner's follow-up).

### The project rules every agent inherits

These are not negotiable and must be repeated into any agent prompt that could touch them:

- **Real sources only.** Nothing fitted from literature is presented as measured; it is badged
  rule-based, with its volume recorded and its citations on its card.
- **Edit the single source**, `viewer/<module>/*.js` or `clinical/*.js`, then run the matching
  `scripts/sync_*.py`. Editing a template directly breaks the sync tests, and has been done by
  mistake in at least three rounds.
- **The public templates must not name the private modalities** — the Q226/Q228 word list. A member
  may claim a private button by class (`adoptSel`), never by id.
- **Nothing in `build/` is deleted without the owner's approval, per deletion.**
- Develop and push only to `claude/3d-human-anatomy-atlas-e0kbxe`; no pull request unless asked.
- No model identifier in any commit message, code comment, or anything else pushed to the
  repository. This file is the one exception, because naming the models *is* its subject.

---

## 5. Keeping this file honest

Every three days a review runs (owner's instruction: *"compare the guidance with the log and check
whether it was actually followed, and whether the guidance justifies itself, and whether there is new
information or new models worth taking into account"*). The procedure:

1. `python3 scripts/model_log.py summary --days 3` — what ran, on what, for how much.
2. Re-read the `claude-api` skill's model table. New model, or a price change? Prices have already
   moved once during this project.
3. For each routing row the log exercised, ask the two questions separately:
   - **Was it followed?** A row nothing obeyed is a row that is wrong or unknown, not a row to
     repeat louder.
   - **Did it pay?** A cheap row that produced a bug someone else had to find was not cheap. The log
     records `rework_of` for exactly this.
4. Propose a change only where the log supports it, then check the proposal against every finding in
   the log — not only the ones that prompted it — before writing it in.
5. Write the review to `docs/model_usage/reviews/<date>.md`, update this file, and commit both.

A review that changes nothing is a real outcome and is still written down.

Reviews so far: `reviews/2026-11-13.md` — no routing row changed; subagent logging made mandatory;
watch items: run-and-report inline vs Haiku, cache-write cost after restarts.
`reviews/2026-11-16.md` — no routing row changed (38 of 40 entries unpriced); operating rules 9–11
and four dispatch rules added from the log; watch items: Sonnet rows at seams, run-and-report on
Haiku (never tried), verifier flakes under lock load, cache writes ~20 % of priced cost.
`reviews/2026-11-20.md` — no routing row changed (0 of 28 entries priced); dispatch rules added from
the limit stops: agent cap by tier, weekly-limit fallback, progress notes; watch items: Sonnet rows
at seams, Haiku never run, whether a two-agent cap is enough.
`reviews/2026-11-22.md` — no routing row changed (0 of 6 entries priced); Fable high held as the
weekly-limit stand-in (3 of 3, no rework); Fable's cache-read price noted equal to Opus 5.5; resumed
agents must sum their token counts; watch items: first Opus row after the 11-22 reset, the two-agent
cap (Q381-383 predate it), Sonnet rows at seams, Haiku never run.
`reviews/2026-11-28.md` — no routing row changed (4 of 4 window entries unpriced; skill table
unchanged); Opus rows confirmed running again after the weekly reset; `--model` made explicit in the
logging rule; watch items: Q400 (first `stuck`-row use, Fable high) after three Opus partials, whether
escalating at the second failure would have paid, Sonnet rows at seams, Haiku never run.
`reviews/2026-12-01.md` — no routing row changed (0 of 12 window entries priced: 12 `unknown`, 0
`delta_suspect`; skill table unchanged); Fable stand-in record corrected to 2 of 3 clean (Q383 redone
by Q407), Q400 recorded as the first own-name `stuck` use (paid on outcome); logging rule: one entry at
hand-back, `followed` covers effort, `rework_of` prefixes; watch items: priced entries, the flat Q408
round, a Sonnet run on layout work, Haiku never run.
Later reviews (`2026-12-06`, `-07`, `-10`, `-13`) are in `reviews/`; none changed a routing row.
`reviews/2026-12-16.md` — no routing row changed (0 of 5 window entries priced: 5 `unknown`, 0
`delta_suspect`; skill table unchanged); Q461–Q465 all Opus 5.5 high, no rework; Q463 (UI plumbing)
ran on Opus instead of the row's Sonnet, one unpriced entry, not enough to move the row; watch items:
UI-plumbing drifting to Opus, `subagent_tokens` missing from notes, `followed` left unset, Haiku never run.
`reviews/2026-12-19.md` — no routing row changed (0 of 5 window entries priced: 5 `unknown`, 0
`delta_suspect`; skill table unchanged); Q470–Q473 all Opus 5.5 high as their rows say, no rework; watch
items: `followed` left unset (4 of 5), `subagent_tokens` missing from notes, UI-plumbing and Haiku rows unexercised.
