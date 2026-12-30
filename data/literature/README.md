# Literature database (Q513): attachments, fibre twist, crossings

Owner request 2026-12-30: find anatomy / physiology papers on attachment points, fibre twist, and places
where a muscle or tendon passes over another (above all crossings); build a database the atlas can use;
keep a tracking list of every paper scanned and what was taken from it; verify before use.

## Files
- `papers_q513.json` – tracking list: every paper looked at, used or not.
- `records_q513.json` – the extracted data. Only records with `verification.status == "verified"` may be
  used by the atlas (rig rules, verifiers, cards). Everything else is a candidate.
- `scripts/literature/check_lit_q513.py` – structural check (every record points to a tracked paper,
  units present, atlas ids exist, quotes present, no use of unverified records).

## papers_q513.json: `{"schema": "q513-papers-1", "papers": [ ... ]}`
| field | meaning |
|---|---|
| `paper_id` | `pmid:<n>` if it has a PMID, else `doi:<doi>` |
| `pmid`, `pmcid`, `doi` | exactly as returned by PubMed / the publisher; never typed from memory |
| `title`, `first_author`, `year`, `journal` | from the PubMed record |
| `topics` | any of `crossing`, `overlap`, `footprint`, `twist`, `attachment` |
| `query` | the search that found it |
| `scanned_on` | ISO date |
| `access` | `full_text` (PMC or publisher text read) / `abstract_only` / `none` |
| `outcome` | `extracted` / `no_usable_data` / `rejected` / `not_accessible` |
| `reason` | one line: why rejected / no data (e.g. "case report", "no measurements", "animal") |
| `n_records` | records taken from it |

## records_q513.json: `{"schema": "q513-records-1", "records": [ ... ]}`
| field | meaning |
|---|---|
| `rec_id` | `q513_<kind>_<short>_<n>` |
| `kind` | `crossing` (one tendon/muscle crosses another), `overlap` (lies on / glides over another, no crossing), `footprint` (attachment area / shape / position), `twist` (fibre or subtendon rotation), `attachment_point` (position of an attachment relative to a landmark) |
| `region` | e.g. `distal forearm`, `knot of Henry`, `proximal humerus` |
| `structures` | list of `{name, atlas_id, role}`; `atlas_id` = the `st` id in the page's parts_data.json (null if the atlas has no such structure); `role` e.g. `superficial`, `deep`, `crossing_over`, `crossing_under`, `attaching` |
| `quantity` | what was measured, e.g. `distance of crossing from radial styloid` |
| `value`, `sd`, `min`, `max`, `unit` | numbers exactly as in the source (null when not given); `unit` always set when any number is set |
| `n` | specimens / limbs / subjects; `population` = e.g. `embalmed cadavers, 12 M 8 F, mean age 78` |
| `method` | `dissection` / `MRI` / `US` / `CT` / `X-ray` / `histology` / `review` |
| `landmark` | reference point of the measure, if any |
| `description` | one or two sentences, our words, no number that is not in the fields above |
| `source` | `{paper_id, locator, quote}`; `locator` = table / figure / section / page; `quote` = verbatim, ≤ 50 words, that contains the number or the fact |
| `extracted_by`, `extracted_on` | actor and date |
| `verification` | `{status, by, on, note}`; status `unverified` / `verified` (an independent second reader found the same number in the same source) / `mismatch` / `abstract_only` (the fact is in the abstract, full text not read: usable only as "recalled / unverified" badge) |
| `atlas_use` | proposed use (e.g. `rig: FHL passes plantar to FDL at knot of Henry`), or null |

## Rules
- Real sources only. Every `pmid`/`doi` comes from a PubMed or publisher record seen in this project, never from memory.
- No number in a record that is not in the quoted source. Ranges, SDs and n are copied, not derived.
  A value we derive (unit conversion, mean of sides) goes in `description` and is badged "rule-based / our convention".
- A record is used by the atlas only after `verified`. Abstract-only facts show the "recalled / unverified" badge.
- Cite with DOI links on any card that shows a record.
