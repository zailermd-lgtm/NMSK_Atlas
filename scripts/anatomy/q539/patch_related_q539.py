#!/usr/bin/env python3
"""Q539: bring the rows of the changed structures in data/derived/Q298_{relations,adjacency}_base_{m,f}.json up to date and leave every other row as
committed (the two tables were built on an older page: rebuilding them whole would mix this round with 19-25 meshes added since).
  relations  every link that touches a levator ani mesh, computed on the new page by relations_q298.build(); its functional groups
  adjacency  every pair that touches one of the two split right septa, computed on the new page by adjacency_q298.build()

    python3 scripts/anatomy/q539/patch_related_q539.py <root of the new page dirs>"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q298"))
import adjacency_q298 as A  # noqa: E402
import relations_q298 as R  # noqa: E402

LEV = {f"{b}_{s}" for b in ("levator_ani", "zan_iliococcygeus_muscle", "zan_pubococcygeus_muscle", "zan_pubo_analis_muscle") for s in "lr"}
SEPTA = {"lateral_intermuscular_septum_r", "posterior_intermuscular_septum_leg_r"}


def name_edges(ids, rel, want):
    return {(ids[int(i)], ids[j], k) for i, rows in rel.items() for j, k in rows if ids[int(i)] in want or ids[j] in want}


def main() -> int:
    root = sys.argv[1]
    for key in ("base_m", "base_f"):
        f = REPO / f"data/derived/Q298_relations_{key}.json"
        d, n = json.loads(f.read_text()), R.build(key, root)
        pos = {x: i for i, x in enumerate(d["ids"])}
        old, new = name_edges(d["ids"], d["rel"], LEV), {e for e in name_edges(n["ids"], n["rel"], LEV) if e[0] in pos and e[1] in pos}
        rel = {int(i): {(j, k) for j, k in rows} for i, rows in d["rel"].items()}
        for a, b, k in old - new:
            rel[pos[a]].discard((pos[b], k))
        for a, b, k in new - old:
            rel.setdefault(pos[a], set()).add((pos[b], k))
        d["rel"] = {str(i): [list(x) for x in sorted(v, key=lambda r: (r[1], r[0]))] for i, v in rel.items() if v}
        for g in d["fgroups"]:        # membership of the levator ani meshes in the functional groups (matched by group id)
            m = next((x for x in n["fgroups"] if x["id"] == g["id"]), None)
            was = {d["ids"][i] for i in g["i"]} & LEV
            now = {n["ids"][i] for i in m["i"]} & LEV if m else set()
            if was != now:
                print(key, "group", g["id"], sorted(was), "->", sorted(now))
                g["i"] = sorted({i for i in g["i"] if d["ids"][i] not in LEV} | {pos[x] for x in now if x in pos})
        fg = {}
        for gi, g in enumerate(d["fgroups"]):
            for i in g["i"]:
                fg.setdefault(i, []).append(gi)
        extra = {int(k): set(v) - set(fg.get(int(k), [])) for k, v in d["fg"].items() if d["ids"][int(k)] not in LEV}
        for i, v in extra.items():
            if v:
                fg[i] = sorted(set(fg.get(i, [])) | v)
        d["fg"] = {str(k): v for k, v in sorted(fg.items())}
        by = {}
        for rows in d["rel"].values():
            for _, k in rows:
                by[k] = by.get(k, 0) + 1
        d["counts"].update(with_relations=len(d["rel"]), links=sum(by.values()), by_kind=by, structures_with_a_group=len(d["fg"]))
        f.write_text(json.dumps(d, separators=(",", ":")))
        print(key, "relations: links removed", len(old - new), "added", len(new - old))

        f = REPO / f"data/derived/Q298_adjacency_{key}.json"
        d, n = json.loads(f.read_text()), A.build(key, root)
        pos, npos = {x: i for i, x in enumerate(d["ids"])}, {x: i for i, x in enumerate(n["ids"])}
        for s in sorted(SEPTA):
            was = {d["ids"][j] for j in d["adj"][pos[s]]}
            now = {n["ids"][j] for j in n["adj"][npos[s]]} & set(pos)
            for x in was - now:
                d["adj"][pos[x]].remove(pos[s])
            for x in now - was:
                d["adj"][pos[x]] = sorted(d["adj"][pos[x]] + [pos[s]])
            d["adj"][pos[s]] = sorted(pos[x] for x in now)
            print(key, s, "neighbours", len(was), "->", len(now), "| gone", sorted(was - now), "| new", sorted(now - was))
        d["pairs"] = sum(len(x) for x in d["adj"]) // 2
        f.write_text(json.dumps(d, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
