#!/usr/bin/env python3
"""Q450: the MUSCLE INNERVATION mode -- the owner's missing regions covered, search / mark / click one structure, the roots axis,
the plexus bar, the dermatome view. Base Male and Base Female, 1400x800 and 390x844, in a real Chromium.

    python3 scripts/anatomy/q450/verify_innervation_q450.py <built Base page dir> [<another>] [--size WxH ...] [--guards] [--no-copy]

Each page dir (a built viewer_zan_atlas / viewer_base_female) is copied to /dev/shm/q450v/<dir> (big files symlinked) with this
checkout's innervation fragment pasted in (scripts/sync_innervation_q322.py render) and its sidecar rebuilt from the committed data
(scripts/anatomy/q322/build_sidecar_q322.py, which merges data/anatomy/innervation_q450.json). --no-copy tests the dir as it is.
Checks:
  coverage   the sidecar's records per owner region (face, neck, shoulder, upper posterior trunk, intercostals, diaphragm, abdomen,
             posterior pelvis, internal pelvis, bladder, sole) >= the audited N (MIN_COVERED), every page muscle has a record
  search     a muscle of every owner region is found by typing (English; Hebrew for the diaphragm; an abbreviation), a click on the
             result marks it (the selection controller), opens its card with its roots / cranial nerve / autonomic line and the
             plexus path where it has one; a real click on a muscle on the model does the same
  axis       Colour by Root level shows the C1..S5 axis with one bar per region; a click on a level marks its muscles; hovering a level
             lights its column; the selected muscle's levels are flagged on the axis
  plexus     Colour by Plexus shows the four plexus bars + the outside groups; the exit bar runs in the sidecar's exit order (brachial
             starts with the root twigs to the scalenes (Q517), dorsal scapular, long thoracic, suprascapular); a click on the posterior cord marks the deltoid and the triceps
  derm       Skin (dermatomes): skin shown, muscles hidden, every skin region coloured, the colours differ by level (T10 umbilicus vs L2
             thigh vs C6 forearm); a level marks its regions; a region's card states the convention and the error bound; Undo / Redo
             of the page-wide history switch the view back and forth; leaving the mode puts the layers back
  page       no page errors, no horizontal page scroll on the phone
--guards runs the Q430 (fade), Q409 (selection) and Q421 (windows) verifiers on the first page at 1400x800.
Prints OK / FAIL lines and Q450_INNERV_OK / Q450_INNERV_FAIL n.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V            # noqa: E402  (serve / route / open_page / check / ERRS)
from playwright.sync_api import sync_playwright  # noqa: E402

ERRS = V.ERRS
check = V.check
PAGE_KEY = {"viewer_zan_atlas": "base_m", "viewer_base_female": "base_f"}
OWNER = ["face", "neck", "shoulder", "upper_back", "intercostal", "diaphragm", "abdomen", "posterior_pelvis", "internal_pelvis", "bladder", "sole"]
# N per owner region = the records the Q450 audit found on Base Male (Base Female has the same or more): see the notes' coverage table
MIN_COVERED = {"face": 34, "neck": 38, "shoulder": 12, "upper_back": 15, "intercostal": 4, "diaphragm": 1, "abdomen": 8,
               "posterior_pelvis": 10, "internal_pelvis": 3, "bladder": 1, "sole": 11}
# one muscle per owner region, found by what a user types (English / Hebrew / abbreviation)
PROBES = [("face", "masseter", "masseter"), ("neck", "SCM", "sternocleidomastoid"), ("shoulder", "deltoid", "deltoid"),
          ("upper_back", "rhomboid major", "rhomboid_major"), ("intercostal", "external intercostal", "external_intercostals"),
          ("diaphragm", "סרעפת", "diaphragm"), ("abdomen", "rectus abdominis", "rectus_abdominis"),
          ("posterior_pelvis", "gluteus medius", "gluteus_medius"), ("internal_pelvis", "levator ani", "levator_ani"),
          ("bladder", "bladder", "urinary_bladder"), ("sole", "abductor hallucis", "abductor_hallucis")]
PHONE_PROBES = ["masseter", "diaphragm", "abductor_hallucis"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def page_copy(src: Path) -> tuple[Path, dict]:
    s322 = _load("s322", REPO / "scripts/sync_innervation_q322.py")
    sc = _load("sc322", REPO / "scripts/anatomy/q322/build_sidecar_q322.py")
    D = sc.build(PAGE_KEY[src.name])
    dst = Path("/dev/shm/q450v") / src.name
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        t = dst / f.name
        if t.is_symlink() or t.exists():
            t.unlink()
        if f.suffix == ".html":
            t.write_text(s322.render(f.read_text(encoding="utf-8")), encoding="utf-8")
        elif f.name == sc.NAME:
            t.write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        else:
            t.symlink_to(f.resolve())
    return dst, D


def coverage(D: dict, tag: str):
    q = D.get("q450")
    if not check(f"[{tag}] sidecar carries the Q450 table", bool(q)):
        return
    rows = []
    for r in q["regions"]:
        ks = [k for k, m in D["muscles"].items() if m.get("group") == r["key"] and m["structures"]]
        lv = sum(1 for k in ks if D["muscles"][k]["roots"]["adopted"])
        cn = sum(1 for k in ks if not D["muscles"][k]["roots"]["adopted"] and D["muscles"][k].get("cranial"))
        au = sum(1 for k in ks if D["muscles"][k].get("kind") == "autonomic")
        rows.append((r["key"], len(ks), sum(len(D["muscles"][k]["structures"]) for k in ks), lv, cn, au, len(ks) - lv - cn - au))
    print(f"  [{tag}] coverage: region records meshes spinal cranial autonomic no-level")
    for row in rows:
        print("     %-17s %3d %4d %4d %4d %3d %3d" % row)
    got = {r[0]: r[1] for r in rows}
    for k in OWNER:
        check(f"[{tag}] {k}: {got.get(k, 0)} records >= N={MIN_COVERED[k]}", got.get(k, 0) >= MIN_COVERED[k])
    left = q["coverage"].get("page_muscles_without_record")
    check(f"[{tag}] no page muscle without a record ({left})", left == [])
    bl = D["muscles"].get("urinary_bladder", {})
    check(f"[{tag}] the bladder is autonomic, sympathetic + parasympathetic levels stated", bl.get("kind") == "autonomic" and "S2" in json.dumps(bl.get("autonomic", {})))
    dg = D["muscles"].get("diaphragm", {})
    check(f"[{tag}] the diaphragm is C3-C5 (phrenic)", dg.get("roots", {}).get("adopted") == ["C3", "C4", "C5"])


def st(pg):
    return pg.evaluate("() => window.__innState()")


def marks(pg):
    return pg.evaluate("() => NMSKSelectCtl.state().marks")


def run_size(pl, d: Path, D: dict, w: int, h: int, tag: str):
    phone = w <= 560
    T = f"[{tag} {w}]"
    print(f"--- {tag} {w}x{h}")
    srv, b, pg = V.open_page(pl, d, w, h)
    try:
        pg.wait_for_function("window.__innState && __innState().loaded && __modesState().registered.indexOf('inn') >= 0", timeout=90000)
        pg.evaluate("() => NMSKModes.show()"); pg.wait_for_timeout(300)
        pg.evaluate("() => document.querySelector('.mw-tile[data-mode=inn]').click()"); pg.wait_for_timeout(1500)
        check(f"{T} mode entered", st(pg)["on"])
        check(f"{T} search box, view switch and the Plexus colour button on the control card",
              pg.evaluate("() => !!document.querySelector('.inn-ctl .inn-q') && !!document.querySelector('.inn-ctl [data-layer=derm]') && !!document.querySelector('.inn-ctl [data-by=plexus]')"))
        # ---- search, mark, card: one muscle per owner region
        probes = PROBES if not phone else [p for p in PROBES if p[2] in PHONE_PROBES]
        for region, query, key in probes:
            m = D["muscles"][key]
            pg.fill(".inn-ctl .inn-q", query); pg.wait_for_timeout(250)
            res = pg.evaluate("() => [...document.querySelectorAll('.inn-res button[data-res]')].map(b => b.getAttribute('data-res'))")
            if not check(f"{T} {region}: '{query}' finds {key} ({len(res)} results)", ("m:" + key) in res):
                continue
            pg.click(f'.inn-res button[data-res="m:{key}"]'); pg.wait_for_timeout(900)
            s = st(pg); mk = set(marks(pg))
            check(f"{T} {region}: {key} marked ({len(mk & set(m['structures']))}/{len(m['structures'])} of its meshes), the card open",
                  s["pick"] and s["pick"]["kind"] == "muscle" and s["pick"]["key"] == key and set(m["structures"]) <= mk and s["view"]["key"] == key)
            card = pg.evaluate("""() => { const p = document.querySelector('.inn-panel'); const q = s => { const e = p.querySelector(s); return e ? e.textContent.trim() : ''; };
              return {name: q('[data-inn=muscle-name]'), roots: q('[data-inn=roots]'), auto: q('[data-inn=autonomic]'), path: q('[data-inn=path]'), src: q('[data-inn=src]')}; }""")
            want = m["roots"]["adopted"][:1] or (m.get("cranial") or [])[:1] or (["autonomic"] if m.get("kind") == "autonomic" else ["no segmental level"])
            check(f"{T} {region}: card '{card['name'][:30]}' shows its roots / nerve ({card['roots'][:40]})", card["name"].startswith(m["name"][:12]) and all(x in card["roots"] for x in want))
            if m.get("kind") == "autonomic":
                check(f"{T} {region}: autonomic supply stated ({card['auto'][:60]})", "Sympathetic" in card["auto"] and "Parasympathetic" in card["auto"])
            if m.get("exit") and not str(m["exit"]).startswith("outside"):
                check(f"{T} {region}: plexus path shown ({card['path'][:70]})", "→" in card["path"] or "→" in card["path"])
            if not phone and key == "deltoid":
                check(f"{T} deltoid path runs C5/C6 -> upper trunk -> posterior division -> posterior cord -> axillary",
                      all(x in card["path"] for x in ("C5", "Upper trunk", "posterior division", "Posterior cord", "Axillary")))
        pg.fill(".inn-ctl .inn-q", "")
        # ---- a real click on a muscle on the model does the same
        pg.evaluate("() => { if (window.NMSKQuick) NMSKQuick.close(); }")
        hit = None
        for target in ("zan_acromial_part_of_deltoid_muscle_r", "pectoralis_minor_r", "zan_temporalis_muscle_r", "rectus_abdominis_r", "external_oblique_r"):
            pt = pg.evaluate(f"() => NMSKInnervation.screenOf('{target}')")
            if not pt:
                continue
            for dx, dy in [(0, 0), (0, -8), (0, 8), (-6, 0), (6, 0)]:
                x, y = pt[0] + dx, pt[1] + dy
                if not pg.evaluate(f"() => {{ const e = document.elementFromPoint({x}, {y}); return !!e && e.tagName === 'CANVAS'; }}"):
                    continue
                pg.mouse.click(x, y); pg.wait_for_timeout(900)
                s = st(pg)
                if s["view"] and s["view"]["kind"] == "muscle":
                    hit = s; break
            if hit:
                break
        if check(f"{T} a real click on a muscle opens its card ({hit and hit['view']['key']})", hit is not None):
            k = hit["view"]["key"]
            check(f"{T} the clicked muscle is marked as from the search", hit["pick"] and hit["pick"]["kind"] == "muscle" and hit["pick"]["key"] == k and
                  set(D["muscles"][k]["structures"]) <= set(marks(pg)))
        # ---- the roots axis
        pg.click(".inn-ctl [data-by=root]"); pg.wait_for_timeout(700)
        ax = pg.evaluate("""() => { const a = document.querySelector('.inn-legend [data-inn=axis]'); if (!a) return null;
          const c = [...a.querySelectorAll('.inn-axc')]; const lb = [...a.querySelectorAll('.inn-ax-lb')].map(e => e.textContent);
          return {cells: c.map(e => e.getAttribute('data-key')), cols: c.map(e => getComputedStyle(e).backgroundColor), rows: lb.filter(x => x).length,
                  w: a.getBoundingClientRect().width, sel: c.filter(e => e.classList.contains('of-sel')).map(e => e.getAttribute('data-key'))}; }""")
        check(f"{T} roots axis present: {ax and len(ax['cells'])} levels {ax and ax['cells'][:1]}..{ax and ax['cells'][-1:]}, {ax and ax['rows']} rows",
              ax and ax["cells"][0] == "C1" and ax["cells"][-1] == "S5" and len(ax["cells"]) == 30 and ax["rows"] >= 8)
        if ax:
            check(f"{T} each level its own colour on the axis ({len(set(ax['cols']))} distinct)", len(set(ax["cols"])) >= 28)
            if hit:
                want = set(D["muscles"][hit["view"]["key"]]["roots"]["adopted"])
                check(f"{T} the selected muscle's levels flagged on the axis ({sorted(ax['sel'])})", want and want == set(ax["sel"]) or not want)
        pg.hover('.inn-legend .inn-axc[data-key="C5"]'); pg.wait_for_timeout(200)
        hv = pg.evaluate("() => document.querySelectorAll('.inn-legend .hov[data-lv=C5]').length")
        check(f"{T} hovering C5 lights its column in the region bars ({hv} cells)", hv >= 5)
        pg.click('.inn-legend .inn-axc[data-key="C5"]'); pg.wait_for_timeout(800)
        s = st(pg); want = {i for k, m in D["muscles"].items() if "C5" in m["roots"]["adopted"] for i in m["structures"]}
        check(f"{T} a click on C5 marks its muscles ({s['pick'] and s['pick']['n']} muscles, {len(set(marks(pg)) & want)}/{len(want)} meshes)",
              s["pick"] and s["pick"]["kind"] == "root" and s["pick"]["key"] == "C5" and want <= set(marks(pg)))
        pg.click('.inn-legend .inn-axc[data-key="C5"]'); pg.wait_for_timeout(400)
        cnb = pg.evaluate("() => [...document.querySelectorAll('.inn-ax-x .inn-chip')].map(b => b.getAttribute('data-key'))")
        check(f"{T} cranial nerves / autonomic / no-level keys beside the axis ({cnb})", "CN VII" in cnb and "autonomic" in cnb)
        col = pg.evaluate("() => NMSKSelectCtl.colourState().ids")
        fx = D["muscles"]["frontalis"]["structures"][0]
        check(f"{T} by root: a facial-nerve muscle in the CN VII colour ({col.get(fx)})", col.get(fx) == D["q450"]["cn_colours"]["CN VII"].lower())
        # ---- the plexus bar
        pg.click(".inn-ctl [data-by=plexus]"); pg.wait_for_timeout(800)
        px = pg.evaluate("""() => [...document.querySelectorAll('.inn-legend .inn-px')].map(p => ({k: p.getAttribute('data-plexus'),
              exits: [...p.querySelectorAll('.inn-px-seg')].map(e => e.getAttribute('data-key')), tiers: [...p.querySelectorAll('.inn-px-tl')].map(e => e.textContent)}))""")
        check(f"{T} plexus bar: {[p['k'] for p in px]}", [p["k"] for p in px] == ["cervical", "brachial", "lumbar", "sacral", "outside"])
        for p in D["q450"]["plexus"]:
            got = next((x for x in px if x["k"] == p["key"]), None)
            want = [n["id"] for n in p["nodes"] if n["tier"] in ("branch", "distal")]
            check(f"{T} {p['key']}: exit bar in exit order ({len(want)} nerves)", got and got["exits"] == want)
        br = next((x for x in px if x["k"] == "brachial"), {"exits": [], "tiers": []})
        check(f"{T} brachial: roots -> trunks -> divisions -> cords -> nerves, exits start {br['exits'][:3]}",
              br["tiers"][:5] == ["Roots", "Trunks", "Divisions", "Cords", "Nerves (exit order)"] and br["exits"][:4] == ["brachial_roots_to_scalenes_and_longus_colli", "dorsal_scapular_n", "long_thoracic_n", "suprascapular_n"])   # Q517: root twigs first
        col = pg.evaluate("() => NMSKSelectCtl.colourState().ids")
        dl = D["muscles"]["deltoid"]["structures"][0]; ax_c = next(n["colour"] for p in D["q450"]["plexus"] for n in p["nodes"] if n["id"] == "axillary_n")
        check(f"{T} by plexus: the deltoid in the axillary nerve's colour ({col.get(dl)} == {ax_c})", col.get(dl) == ax_c.lower())
        pg.click('.inn-legend .inn-chip[data-kind=node][data-key="brachial_cord_posterior"]'); pg.wait_for_timeout(800)
        mk = set(marks(pg))
        tri = [i for i in D["muscles"]["triceps_brachii"]["structures"]] + [s for p in D["muscles"]["triceps_brachii"].get("parts", []) for s in p.get("structures", [])]
        check(f"{T} the posterior cord marks the deltoid and the triceps", set(D["muscles"]["deltoid"]["structures"]) <= mk and (not tri or any(t in mk or t + "_r" in mk for t in tri)))
        pg.click(".inn-ctl [data-by=nerve]"); pg.wait_for_timeout(500)
        # ---- the dermatome view
        pg.click(".inn-ctl [data-layer=derm]"); pg.wait_for_timeout(1200)
        s = st(pg)
        check(f"{T} dermatome view on (layer={s['layer']}, axis={s['axis']}, layers={s['cats']})", s["layer"] == "derm" and s["axis"] and
              s["cats"]["skin"] and not s["cats"]["muscle"] and s["cats"]["skinAlpha"] == 1)
        col = pg.evaluate("() => NMSKSelectCtl.colourState().ids")
        dm = D["q450"]["dermatomes"]["regions"]
        skin = {k: v for k, v in col.items() if k.startswith("zan_skin_")}
        check(f"{T} every skin region coloured ({len(skin)})", len(skin) >= 240)
        def c_of(b):
            return col.get("zan_skin_" + b + "_r") or col.get("zan_skin_" + b + "_l")
        trio = {"umbilicus (T10)": c_of("umbilicus"), "anterior thigh (L2)": c_of("anterior_region_of_thigh"), "lateral forearm (C6)": c_of("lateral_border_of_forearm"),
                "frontal (V1)": c_of("frontal_region")}
        check(f"{T} colours differ by level {trio}", len(set(trio.values())) == 4 and None not in trio.values())
        lvls = {v["dom"] for v in dm.values()}
        check(f"{T} {len(set(skin.values()))} distinct skin colours for {len(lvls)} dominant levels", len(set(skin.values())) == len(lvls))
        pg.click('.inn-legend .inn-axc[data-key="T10"]'); pg.wait_for_timeout(800)
        s = st(pg); mk = set(marks(pg))
        check(f"{T} T10 marks its skin regions ({s['pick'] and s['pick']['skin']} regions, umbilicus in)", s["pick"] and s["pick"]["skin"] >= 2 and ("zan_skin_umbilicus_r" in mk or "zan_skin_umbilicus_l" in mk))
        pg.fill(".inn-ctl .inn-q", "umbilicus"); pg.wait_for_timeout(250)
        pg.click('.inn-res button[data-res="s:umbilicus"]'); pg.wait_for_timeout(900)
        sk = pg.evaluate("""() => { const p = document.querySelector('.inn-panel'); const q = s => { const e = p.querySelector(s); return e ? e.textContent : ''; };
          return {name: q('[data-inn=skin-name]'), derm: q('[data-inn=derm]'), conv: q('[data-inn=conv]'), bound: q('[data-inn=bound]'), kp: q('[data-inn=keypoint]')}; }""")
        check(f"{T} skin card: {sk['name'][:20]} = {sk['derm']}, convention + error bound + key point stated",
              "T10" in sk["derm"] and "Convention" in sk["conv"] and "Error bound" in sk["bound"] and "T10" in sk["kp"])
        pg.fill(".inn-ctl .inn-q", "")
        # undo / redo of the view switch (page-wide history)
        pg.wait_for_timeout(600)
        pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit(0)"); pg.wait_for_timeout(500)
        # undo back to before the view switch: step back until the layer is myo (the marks made in the view are steps of their own)
        n = 0
        while st(pg)["layer"] == "derm" and n < 8:
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500); n += 1
        check(f"{T} Undo brings the muscle view back ({n} steps, layer={st(pg)['layer']})", st(pg)["layer"] == "myo")
        m2 = 0
        while st(pg)["layer"] == "myo" and m2 < 8:
            pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(500); m2 += 1
        check(f"{T} Redo brings the dermatome view back ({m2} steps, layer={st(pg)['layer']})", st(pg)["layer"] == "derm")
        if phone:
            sw = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            check(f"{T} no horizontal page scroll ({sw})", sw <= 1)
        # ---- leave: layers and colours back
        pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
        out = pg.evaluate("() => ({cur: __modesState().cur, mode: NMSKSelectCtl.colourState().mode, cats: __innState().cats})")
        check(f"{T} exit: mode left, the mode's colours gone, skin back to its own opacity ({out})", out["cur"] != "inn" and out["mode"] == 0 and out["cats"]["skinAlpha"] != 1)
    finally:
        b.close(); srv.terminate()


def guards(d: Path) -> int:
    bad = 0
    for script, tok in (("q430/verify_fade_q430.py", "Q430_FADE_OK"), ("q409/verify_selection_q409.py", "Q409_SELECTION_OK"),
                        ("q421/verify_windows_q421.py", "Q421_WINDOWS_OK")):
        print(f"--- guard {script} on {d.name}", flush=True)
        r = subprocess.run([sys.executable, str(REPO / "scripts/anatomy" / script), str(d), "--size", "1400x800"], capture_output=True, text=True, timeout=2400)
        last = [l for l in r.stdout.splitlines() if l.startswith(tok.split("_OK")[0])]
        ok = check(f"guard {script}: {last[-1] if last else r.stdout[-300:]}", last and last[-1].startswith(tok))
        if not ok:
            print(r.stdout[-3000:]); print(r.stderr[-1500:]); bad += 1
    return bad


def main() -> int:
    a = sys.argv[1:]
    dirs = [Path(x) for x in a if not x.startswith("--") and Path(x).is_dir()]
    sizes = []
    for i, x in enumerate(a):
        if x == "--size" and i + 1 < len(a):
            w, h = a[i + 1].split("x"); sizes.append((int(w), int(h)))
    sizes = sizes or [(1400, 800), (390, 844)]
    if not dirs:
        print(__doc__); return 2
    run = []
    for src in dirs:
        if "--no-copy" in a:
            sc = _load("sc322", REPO / "scripts/anatomy/q322/build_sidecar_q322.py")
            d, D = src, json.loads((src / sc.NAME).read_text(encoding="utf-8"))
        else:
            d, D = page_copy(src)
        coverage(D, PAGE_KEY.get(src.name, src.name))
        run.append((d, D, PAGE_KEY.get(src.name, src.name)))
    with sync_playwright() as pl:
        for d, D, tag in run:
            for w, h in sizes:
                try:
                    run_size(pl, d, D, w, h, tag)
                except Exception as e:  # noqa: BLE001
                    check(f"[{tag} {w}] run completed ({type(e).__name__}: {str(e)[:200]})", False)
    if "--guards" in a:
        guards(run[0][0])
    bad = len(ERRS)
    print("Q450_INNERV_OK" if not bad else f"Q450_INNERV_FAIL {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
