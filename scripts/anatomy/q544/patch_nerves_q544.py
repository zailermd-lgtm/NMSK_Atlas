#!/usr/bin/env python3
"""Q544: three faults of the nerve roots on the Base pages. Writes a NEW source dir; vertex counts, faces and vertex order stay.

    python3 scripts/anatomy/q544/patch_nerves_q544.py --src <root with viewer_zan_atlas / viewer_base_female> --out <new root> [--page DIR] [--only neck|lumbar]

Every rule below is OUR CONVENTION for a relation the sources state in words; it is badged on each mesh with its size and error.
Right and left are solved on their own meshes, never mirrored. Refuses a page that already carries a Q544 badge. Deterministic.

1. BRACHIAL PLEXUS: roots and trunks between scalenus anterior and medius (brachial_q544.py). Each root with its trunk is one course,
   foramen end and divisions fixed. Route = cheapest path on a 0.75 mm grid: price 1 per mm, + 0.35 per mm of distance from the present
   course, + 40 inside a muscle, bone or great artery, + up to 4 where the gap is narrower than the tube, + 10 inside another muscle, a vein or a foreign nerve, + 80 in front of scalenus
   anterior or more than 4 mm behind the front face of scalenus medius (so the route must take the gap),
   + 20 where C5 would pass below C6 or T1 above C8. Then a stiff smooth course that keeps tube radius + 0.3 mm
   from the muscles. Where the gap is narrower than the tube the tube is made thinner there, never the muscle. The distal third of
   each trunk runs back into its old course.
2. LUMBAR ROOT THAT IS A STUB (lumbar_q544.py): a root L2 - L4 that starts more than 8 mm from its own foramen AND ends more than 3 mm
   from every branch it feeds is laid again by the Q529 rule (foramen outlet -> psoas -> branch), with the rings it has.
3. JOIN OF THE L1 ROOT: where the root meets its branches outside psoas major, the join and the first stretch of those branches go into
   the muscle (tube wall + 1 mm deep) by the least move. The iliohypogastric and ilioinguinal nerves themselves are not moved.

Sources: Gray's Anatomy for Students and Moore, Clinically Oriented Anatomy (relations; recalled, no page opened); Harry 1997,
doi:10.1002/(SICI)1098-2353(1997)10:4<250::AID-CA6>3.0.CO;2-W (abstract only: plexus between the scalenes is the common form, 60 % of cadavers; C5 / C6 through
scalenus anterior is the commonest variant); Uribe 2010, doi:10.3171/2010.3.SPINE09766 (abstract only: all parts of the lumbar plexus with its roots
lie within psoas; the upper nerves leave at its lateral border).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brachial_q544 as BR  # noqa: E402
import lumbar_q544 as LU  # noqa: E402
from lib544 import L  # noqa: E402
from reroute_sciatic_q388 import write_copy  # noqa: E402

TAG = "Q544"
PAGES = ("viewer_zan_atlas", "viewer_base_female")
HARRY = "Harry 1997, doi:10.1002/(SICI)1098-2353(1997)10:4<250::AID-CA6>3.0.CO;2-W, abstract"
URIBE = "Uribe 2010, doi:10.3171/2010.3.SPINE09766, abstract"


def badge(k, V0, V1, rep):
    mv = float(np.linalg.norm(V1 - V0, axis=1).max())
    if "roots_of_brachial" in k or "brachial_trunk" in k:
        rows = [r for n, r in rep.items() if n.split(":")[0] == k and "inSA" in r]; a, m = (sum(r[j][0] for r in rows) for j in ("inSA", "inSM")); slim = min(r["slim_min"] for r in rows)
        thin = f" Where the gap is narrower than the nerve, the nerve is drawn thinner (down to {100 * slim:.0f} % of its radius on one side)." if slim < 0.95 else ""
        return (f"{TAG} RULE-BASED COURSE (our convention; course only, vertex order kept): {a} vertices lay inside scalenus anterior and {m} inside scalenus "
                f"medius; the course now runs through the gap between the two muscles of this page, foramen end and divisions unchanged. Moved up to {mv:.0f} mm.{thin} "
                f"Stated error: +/- {max(3.0, mv / 2):.0f} mm (half the largest move, at least 3 mm). C5 or C6 through scalenus anterior exists as a variant; the common "
                f"form is shown. Source of the relation: {HARRY}.")
    if k.startswith(("suprascapular", "zan_subclavian")):
        return (f"{TAG} RULE-BASED END (our convention): the superior trunk this nerve leaves was moved into the gap between the scalene muscles; the first 15 mm of the nerve follow "
                f"it (up to {mv:.1f} mm, fading out). Stated error: +/- 3 mm. The rest of the nerve is unchanged.")
    if k.startswith("lumbar_root_L1") or k.startswith(("iliohypogastric", "genitofemoral")):
        return (f"{TAG} RULE-BASED JOIN (our convention): the L1 root met its branches outside psoas major; the join now lies inside the muscle (tube wall 1 mm deep), by the "
                f"least move (up to {mv:.1f} mm). Stated error: +/- 10 mm along the nerve (the Q529 value), +/- 3 mm across it. Source of the relation: {URIBE}.")
    return (f"{TAG} RULE-BASED COURSE (our convention): this root was a {rep[k]['before']['length']:.0f} mm stub that began {rep[k]['before']['start_to_foramen']:.0f} mm from "
            f"its foramen and ended {rep[k]['before']['end_to_branch']:.0f} mm from the nearest branch it feeds; laid again by the Q529 rule (foramen outlet found on this page's bones, psoas, nearest branch it feeds) with the vertices it had. Stated error: +/- {LU.B529.ERR_MM:.0f} mm. Source of the relation: {URIBE}.")


def patch_page(src, out, only=None):
    D = L.LazyPage(src)
    if any(TAG in (m["rec"].get("procedural_badge") or "") for m in D.meta.values()):
        raise SystemExit(f"Q544_REFUSED: {src} already carries Q544")
    new, rep = {}, {}
    for s in "rl":
        if only != "lumbar":
            o, r = BR.Neck(D, s).solve(); new.update(o); rep.update({(k if k[-2:] == f"_{s}" or ":" in k else f"{k}_{s}"): v for k, v in r.items()})
        if only != "neck":
            o, r = LU.solve(D, s); new.update(o); rep.update(r)
    new = {k: v.astype(np.float32) for k, v in new.items() if np.abs(v - D[k]["V"]).max() > 0.05}
    for k, V in new.items():
        if V.shape != D[k]["V"].shape or not np.isfinite(V).all():
            raise SystemExit(f"Q544_REFUSED: {k}: bad result")
    if out.exists():
        raise SystemExit(f"Q544_REFUSED: {out} exists")
    shutil.copytree(src, out); write_copy(src, out, new, D, {k: badge(k, D[k]["V"], V, rep) for k, V in new.items()})
    rep = dict(page=src.name, moved={k: dict(vertices=int((np.linalg.norm(V - D[k]["V"], axis=1) > 0.05).sum()), max_mm=round(float(np.linalg.norm(V - D[k]["V"], axis=1).max()), 2))
                                     for k, V in sorted(new.items())}, detail=rep)
    (out.parent / f"Q544_{src.name}.json").write_text(json.dumps(rep, indent=1, default=float) + "\n")
    print(f"Q544_PATCH_OK {src.name}: {len(new)} structures moved:", " ".join(sorted(new)))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--page", action="append", choices=PAGES); ap.add_argument("--only", choices=("neck", "lumbar")); a = ap.parse_args(argv)
    src, out = Path(a.src).resolve(), Path(a.out).resolve()
    if src == out or src in out.parents:
        raise SystemExit("Q544_REFUSED: --out must be a new place")
    out.mkdir(parents=True, exist_ok=True)
    for p in a.page or PAGES:
        patch_page(src / p, out / p, a.only)


if __name__ == "__main__":
    main()
