"""Q402: write a rig from the skin abduction field + the structures kept by follow402 (their abd / flex fields).
   python3 final402.py PAGE ABD.pkl FOLLOW.pkl[,FOLLOW2.pkl] OUT.json [DROP_IDS]"""
import sys, json, pickle
from pathlib import Path
T = Path(__file__).resolve().parent
sys.path.insert(0, str(T))
import common_q402 as C
sys.path.insert(0, str(C.WT / "scripts/anatomy/q402"))
import helper_rig_q402 as H
page, abdp, folp, out = sys.argv[1:5]
drop = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] else set()
key = "m" if "zan_atlas" in page else "f"
rig0p = C.rig0_path(f"base_{key}")
pg = C.U.Page(Path(page), str(rig0p), None)
rig, Wd, _ = pg.rig()
abd = C.load_field(abdp, pg, rig, Wd) if abdp != "-" else {}
flex = {}
kept = {}
for f in folp.split(","):
    if f and f != "-":
        kept.update(pickle.load(open(f, "rb"))[0])
for k, d in kept.items():
    if k in drop:
        continue
    abd[k] = d["abd"][:, :len(rig["segs"])]; flex[k] = d["flex"][:, :len(rig["segs"])]
rig2, idx, changed = H.build(pg, rig, Wd, abd, flex or None)
src = json.loads(rig0p.read_text(encoding="utf-8"))
info = dict(rule="axillary helper segments + composed weights (scripts/anatomy/q402/helper_rig_q402.py; docs/Q402_axillary_helper.md)",
            helpers=len(rig2["helpers"]), skin_abduction_field=Path(abdp).name,
            structures_follow={k: kept[k]["variant"] for k in sorted(kept) if k not in drop},
            changed=sorted(pg.ids[n] for n in changed))
bad = H.write_rig(src, rig2, pg, Wd, changed, out, info)
print(f"Q402_FINAL {'OK' if not bad else 'MISMATCH'} {pg.d.name}: {len(changed)} entries, {len(rig2['helpers'])} helpers, "
      f"{len(info['structures_follow'])} structures with per-plane follow -> {out}")
