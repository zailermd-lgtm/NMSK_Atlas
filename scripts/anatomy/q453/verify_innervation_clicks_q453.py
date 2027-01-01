#!/usr/bin/env python3
"""Q453: clicks in the MUSCLE INNERVATION mode hit what is under the pointer, and every click target does one stated thing.

Owner (2026-12-12, translated): "The dermatome selection is not accurate -- I click on one area and a different area is marked, mainly a
deviation to the RIGHT ... Clicking cranial nerves gives strange, unclear reactions, and so do other selections (roots, plexus, nerve
origin, spinal ...)."

Root cause of the drift (measured, Base Male 1400x800): entering a workspace mode docked the canvas into the mode's slot (1020 x 720 css
px), then the Q410 figure fit's glide back to the full screen (layout.js) ended, wrote 1400 x 800 over the dock and re-sized the
engine's buffer to it; the dock put its box back without telling the engine (the slot had not moved). The picture was drawn stretched
over the box and every click read the ID pixel of another place. Fixed in viewer/layout/layout.js (no glide while a mode docks the
canvas) and viewer/modes/modes.js (a dock that finds its element moved by someone else re-sizes the engine).

    python3 scripts/anatomy/q453/verify_innervation_clicks_q453.py <built Base page dir> [<another>] [--size WxH ...] [--as-built]

Each page dir (a built viewer_zan_atlas / viewer_base_female) is copied to /dev/shm/q453v/<dir> (big files symlinked) with this
checkout's layout, modes and innervation fragments pasted in and the innervation sidecar rebuilt from the committed data.
--as-built tests the page as it was built (only the test hook frontOf() is pasted into the old innervation code): the reproduction.
Checks per page and size:
  canvas   the engine's buffer matches the canvas box (x dpr) in the mode, in the dermatome view and after leaving; it is not re-sized
           over and over while nothing changes
  derm     >= 12 skin spots (head, neck, shoulder, arm, forearm, hand, chest, abdomen, thigh, knee, leg, foot, back, buttock, calf,
           heel; left and right; front and back): a real mouse click at the point where the picture SHOWS the region (its part
           nearest the eye) selects that region, marks exactly it (same side), and the card names it with its table dermatome
  types    real clicks: a muscle on the model, a nerve and a cranial nerve on the model (muscles hidden so the nerve is in view), the
           cranial-nerve key (CN VII), a root level (C5), a trunk chip, a plexus node (posterior cord), a nerve exit segment
           (axillary), a cutaneous plexus node with no muscle, a dermatome level (T10): each marks what its header says, the header
           states the kind; no click changes the colouring or the view; the header's clear empties marks, card and selection;
           Undo after two picks puts the first pick back (card and marks)
  page     no page errors
Prints OK / FAIL lines and Q453_CLICKS_OK / Q453_CLICKS_FAIL n.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V            # noqa: E402  (serve / route / open_page / check / ERRS)
from playwright.sync_api import sync_playwright  # noqa: E402

ERRS = V.ERRS
check = V.check
PAGE_KEY = {"viewer_zan_atlas": "base_m", "viewer_base_female": "base_f"}
# (skin region base, side, view): the owner's list -- head / face, neck, shoulder, arm, forearm, hand, chest, abdomen, thigh, knee, leg,
# foot, back, buttock, calf, heel, perineum; both sides; front and back
SPOTS = [("frontal_region", "r", "front"), ("zygomatic_region", "l", "front"), ("mental_region", "r", "front"),
         ("lateral_region_of_neck", "l", "front"), ("deltoid_region", "r", "front"), ("anterior_region_of_arm", "l", "front"),
         ("anterior_region_of_forearm", "r", "front"), ("palm", "l", "front"), ("mammary_region", "l", "front"),
         ("pectoral_region", "r", "front"), ("umbilical_region", "r", "front"), ("hypogastric_region", "l", "front"),
         ("anterior_region_of_thigh", "r", "front"), ("anterior_region_of_knee", "l", "front"), ("anterior_region_of_leg", "r", "front"),
         ("dorsum_of_foot", "l", "front"), ("metatarsal_region", "l", "front"), ("scapular_region", "l", "back"), ("lumbar_region", "r", "back"),
         ("gluteal_region", "l", "back"), ("posterior_region_of_thigh", "r", "back"), ("posterior_region_of_leg", "l", "back"),
         ("heel_region", "r", "back"), ("anal_region", "l", "below")]
FROZEN_HOOK = ("  return {data:function(){ return D; }, pickTrunk:pickTrunk, pickRoot:pickRoot, setBy:setBy, setIz:setIz, screenOf:screenOf,",)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def front_hook() -> str:
    """the frontOf() test hook, cut from this checkout's innervation.js (pasted into the old code for --as-built)"""
    js = (REPO / "viewer/innervation/innervation.js").read_text(encoding="utf-8")
    i = js.index("  function frontOf(id, frac){"); j = js.index("  return {data:function(){ return D; }")
    return js[i:j]


ENGINE_OLD = """          if(add){ hidden.add(sk); pickKey=null; }
          var o=pick((e.clientX-r.left)*dpr,(e.clientY-r.top)*dpr);
          if(add){ hidden.delete(sk); pickKey=null; }"""


def engine_patch(text: str) -> str:
    """the Base engine's api.pick({all:true}) (viewer/zan_atlas.template.html, Q453) pasted over the built page's old block"""
    t = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    i = t.index("          if(add){ hidden.add(sk); pickKey=null; }\n          var o;")
    j = t.index("          if(add){ hidden.delete(sk); pickKey=null; }", i) + len("          if(add){ hidden.delete(sk); pickKey=null; }")
    if text.count(t[i:j]) == 1 and text.count(ENGINE_OLD) == 0:   # a page built from a checkout that already has Q453
        return text
    if text.count(ENGINE_OLD) != 1:
        raise SystemExit("engine pick block not found once in the built page")
    return text.replace(ENGINE_OLD, t[i:j])


def page_copy(src: Path, as_built: bool) -> tuple[Path, dict]:
    sc = _load("sc322", REPO / "scripts/anatomy/q322/build_sidecar_q322.py")
    dst = Path("/dev/shm/q453v") / (("asbuilt_" if as_built else "") + src.name)
    dst.mkdir(parents=True, exist_ok=True)
    D = json.loads((src / sc.NAME).read_text(encoding="utf-8")) if as_built else sc.build(PAGE_KEY[src.name])
    for f in src.iterdir():
        t = dst / f.name
        if t.is_symlink() or t.exists():
            t.unlink()
        if f.suffix == ".html":
            text = f.read_text(encoding="utf-8")
            if as_built:
                a = FROZEN_HOOK[0]
                if text.count(a) != 1:
                    raise SystemExit("as-built: the innervation return line not found once")
                text = text.replace(a, front_hook() + a.replace("screenOf:screenOf,", "screenOf:screenOf, frontOf:frontOf,"))
            else:
                text = engine_patch(text)
                text = _load("s382", REPO / "scripts/sync_layout_q382.py").render(text)
                text = _load("s272", REPO / "scripts/sync_modes_q272.py").render(text, "zan")
                text = _load("s322", REPO / "scripts/sync_innervation_q322.py").render(text)
            t.write_text(text, encoding="utf-8")
        elif f.name == sc.NAME and not as_built:
            t.write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        else:
            t.symlink_to(f.resolve())
    return dst, D


CANVAS = """() => { const c = document.getElementById('view'); const r = c.getBoundingClientRect(); const a = innerWidth * innerHeight;
  const dpr = Math.min(a > 800000 ? 1.5 : 2, devicePixelRatio || 1);
  return {bw: c.width, bh: c.height, w: r.width, h: r.height, l: r.left, t: r.top, dpr: dpr,
          ok: Math.abs(c.width - Math.round(r.width * dpr)) <= 1 && Math.abs(c.height - Math.round(r.height * dpr)) <= 1}; }"""


def st(pg):
    return pg.evaluate("() => window.__innState()")


def settled(pg, sid):
    """the panel follows the page's selection on its own clock (slow under software drawing): wait until it shows this structure"""
    try:
        pg.wait_for_function(f"() => {{ const v = window.__innState().view; return v && v.key === '{sid}'; }}", timeout=15000, polling=100)
    except Exception:
        pass                                                          # the check that follows states what the panel shows instead
    pg.wait_for_timeout(100)


def marks(pg):
    return pg.evaluate("() => NMSKSelectCtl.state().marks")


def head(pg):
    return pg.evaluate("""() => { const h = document.querySelector('.inn-panel [data-inn=head]'); if (!h) return null;
      const q = s => { const e = h.querySelector(s); return e ? e.textContent.trim() : ''; };
      return {kind: q('[data-inn=head-kind]'), t: q('[data-inn=head-t]'), why: q('[data-inn=head-why]'), clear: !!h.querySelector('[data-inn=clear]')}; }""")


def pick_at(pg, x, y):
    return pg.evaluate(f"() => {{ const r = document.getElementById('view').getBoundingClientRect(); return __q334.pickAt({x} - r.left, {y} - r.top); }}")


def on_canvas(pg, x, y):
    return pg.evaluate(f"() => {{ const e = document.elementFromPoint({x}, {y}); return !!e && e.id === 'view'; }}")


def exists(pg, i):
    return pg.evaluate(f"() => __q334.index('{i}') >= 0")


def aim(pg, sid, verify: bool):
    """a client point on the visible surface of structure sid: the mean of its nearest vertices, checked (fixed page) by the engine's pick"""
    tried = []
    pg.evaluate("() => { if (window.NMSKQuick) NMSKQuick.close(); }")      # a docked name card must not cover the point
    for frac in (0.03, 0.01, 0.1, 0.2):
        p = pg.evaluate(f"() => NMSKInnervation.frontOf('{sid}', {frac})")
        if not p:
            continue
        x, y = round(p[0]), round(p[1])      # whole pixels: the click and the check read the same ID pixel
        if not on_canvas(pg, x, y):
            tried.append("off-canvas"); continue
        if not verify:
            return x, y, None
        u = pick_at(pg, x, y)
        tried.append(u)
        if u == sid:
            return x, y, u
    return None, None, tried


def unmark(pg):
    pg.evaluate("() => NMSKSelectCtl.markIds([], true, true, true)"); pg.wait_for_timeout(250)


def set_view(pg, front_az, view):
    az = front_az if view == "front" else front_az + 3.14159265
    el = -0.95 if view == "below" else 0.0
    pg.evaluate(f"() => __q334.cam({{az: {az}, el: {el}}})"); pg.wait_for_timeout(250)


def click(pg, x, y):
    pg.evaluate("() => { if (window.NMSKQuick) NMSKQuick.close(); }")
    pg.mouse.click(x, y); pg.wait_for_timeout(450)


def run_size(pl, d: Path, D: dict, w: int, h: int, tag: str, as_built: bool):
    T = f"[{tag} {w}{' as-built' if as_built else ''}]"
    print(f"--- {tag} {w}x{h}{' (as built)' if as_built else ''}", flush=True)
    errs0 = len(ERRS)
    srv, b, pg = V.open_page(pl, d, w, h)
    page_err = []
    pg.on("pageerror", lambda e: page_err.append(str(e)[:200]))
    try:
        pg.wait_for_function("window.__innState && __innState().loaded && __modesState().registered.indexOf('inn') >= 0", timeout=90000)
        pg.evaluate("() => NMSKModes.show()"); pg.wait_for_timeout(300)
        pg.evaluate("() => document.querySelector('.mw-tile[data-mode=inn]').click()"); pg.wait_for_timeout(2200)
        check(f"{T} mode entered", st(pg)["on"])
        cv = pg.evaluate(CANVAS)
        check(f"{T} canvas: engine buffer {cv['bw']}x{cv['bh']} for a {cv['w']:.0f}x{cv['h']:.0f} box (dpr {cv['dpr']})", cv["ok"])
        # steady: nothing re-sizes the canvas again and again
        pg.evaluate("""() => { window.__q453n = 0; const c = document.getElementById('view');
          new MutationObserver(m => { window.__q453n += m.filter(x => x.attributeName === 'width' || x.attributeName === 'height').length; }).observe(c, {attributes: true}); }""")
        pg.wait_for_timeout(1500)
        n_res = pg.evaluate("() => window.__q453n")
        check(f"{T} canvas steady: {n_res} buffer re-sizes in 1.5 s with nothing changing", n_res <= 2)
        state0 = st(pg)
        # ---------------- dermatome clicks ----------------
        pg.click(".inn-ctl [data-layer=derm]"); pg.wait_for_timeout(1400)
        cv = pg.evaluate(CANVAS)
        check(f"{T} dermatome view: engine buffer {cv['bw']}x{cv['bh']} for a {cv['w']:.0f}x{cv['h']:.0f} box", cv["ok"])
        cam0 = pg.evaluate("() => __q334.cam()")
        # which azimuth shows the front: the umbilicus nearer the eye than the lumbar region
        um = "zan_skin_umbilicus" if exists(pg, "zan_skin_umbilicus") else "zan_skin_umbilical_region_r"
        lb = "zan_skin_lumbar_region_r" if exists(pg, "zan_skin_lumbar_region_r") else "zan_skin_lumbar_region"
        pg.evaluate("() => __q334.cam({az: 0, el: 0})"); pg.wait_for_timeout(250)
        zu = pg.evaluate(f"() => (NMSKInnervation.frontOf('{um}') || [0, 0, 1e9])[2]"); zl = pg.evaluate(f"() => (NMSKInnervation.frontOf('{lb}') || [0, 0, 1e9])[2]")
        front_az = 0.0 if zu < zl else 3.14159265
        dm = D["q450"]["dermatomes"]["regions"]
        good = 0; rows = []; aimed = []
        # pass 1, nothing marked (nothing faded): where each region is seen, checked against the engine's own pick there
        unmark(pg)
        for base, side, view in SPOTS:
            sid = f"zan_skin_{base}_{side}"
            if not exists(pg, sid):
                sid = f"zan_skin_{base}"
                if not exists(pg, sid):
                    rows.append((base, side, view, "not on this page")); continue
            set_view(pg, front_az, view)
            x, y, u = aim(pg, sid, verify=not as_built)
            if x is None:
                rows.append((base, side, view, f"no visible point (engine pick there: {u})")); continue
            aimed.append((base, side, view, sid, x, y))
        # pass 2: real clicks one after another -- each leaves the rest faded, so the next click goes through the mode's fade
        for base, side, view, sid, x, y in aimed:
            set_view(pg, front_az, view)
            click(pg, x, y)
            s = st(pg); mk = marks(pg); selid = pg.evaluate("() => __modesState().selected"); hd = head(pg) if not as_built else None
            vside = (s["view"] or {}).get("key")
            ok = selid == sid and s["view"] and s["view"]["kind"] == "skin" and vside == base and mk == [sid] and \
                (as_built or (hd and hd["kind"] == "אזור עור" and dm[base]["dom"].split(" ")[-1] in hd["why"]))
            good += 1 if ok else 0
            rows.append((base, side, view, f"aimed {sid} at ({x:.0f},{y:.0f}); selected {selid}; "
                                           f"marked {mk[:4]}{'..' if len(mk) > 4 else ''} ({len(mk)}); card {s['view']}"))
            check(f"{T} derm {base} ({side}, {view}): marked == under the cursor ({selid}, {len(mk)} marked), dermatome {dm[base]['dom']}", ok)
        for r in rows:
            if "not on this page" in r[3] or "no visible point" in r[3]:
                print(f"     skip {r[0]} ({r[1]}, {r[2]}): {r[3]}")
        tested = sum(1 for r in rows if r[3].startswith("aimed"))
        check(f"{T} {good}/{tested} dermatome spots right (>= 12 spots tested)", tested >= 12 and good == tested)
        Path("/dev/shm/q453v").mkdir(exist_ok=True)
        with open(f"/dev/shm/q453v/spots_{tag}_{w}{'_asbuilt' if as_built else ''}.json", "w") as f:
            json.dump(rows, f, ensure_ascii=False, indent=0)
        pg.evaluate(f"() => __q334.cam({json.dumps(cam0)})"); pg.wait_for_timeout(200)
        if as_built:
            return
        # a dermatome level: its skin, both sides
        pg.click('.inn-legend .inn-axc[data-key="T10"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        want = {i for i in mk if i.startswith("zan_skin_")}
        check(f"{T} T10 (dermatome view): {s['pick'] and s['pick']['skin']} skin regions marked, header '{hd and hd['kind']}'",
              s["pick"] and s["pick"]["kind"] == "root" and s["pick"]["key"] == "T10" and hd and hd["kind"] == "דרמטום" and mk == want and len(mk) >= 2)
        # C1 greyed with its reason
        c1 = pg.evaluate("() => { const b = document.querySelector('.inn-legend .inn-axc[data-key=C1]'); return b ? [b.disabled, b.title] : null; }")
        check(f"{T} C1 greyed in the dermatome view, with the reason ({c1 and c1[1][:60]})", c1 and c1[0] and "no skin dermatome" in c1[1])
        pg.click(".inn-ctl [data-layer=myo]"); pg.wait_for_timeout(1000)
        # ---------------- the click targets (muscle view) ----------------
        set_view(pg, front_az, "front")
        by0 = st(pg)["by"]

        def same_look(label):
            s2 = st(pg)
            check(f"{T} {label}: the colouring and the view unchanged (by={s2['by']}, layer={s2['layer']})", s2["by"] == by0 and s2["layer"] == "myo")

        # muscles on the model: aimed with nothing marked; the deltoid, then another muscle while the rest is faded
        unmark(pg)
        aims = {}
        for key in ("deltoid", "pectoralis_major", "biceps_brachii", "rectus_abdominis", "sartorius", "tibialis_anterior"):
            for sid in [i for i in D["muscles"].get(key, {}).get("structures", []) if i.endswith("_r") or i.endswith("_l")]:
                x, y, u = aim(pg, sid, True)
                if x is not None:
                    aims[key] = (sid, x, y); break
        if check(f"{T} a deltoid part and a second muscle in view to click ({sorted(aims)})", "deltoid" in aims and len(aims) >= 2):
            for key in ["deltoid"] + [k for k in aims if k != "deltoid"][:1]:
                sid, x, y = aims[key]
                if key != "deltoid":
                    # Q521: aim again after the first click -- on a phone the card opens and the canvas box (and so the picture) moves; a point
                    # aimed before it lands on another muscle (the base_f 390 'pectoralis_major click opens Deltoid' failure was this stale aim)
                    x2, y2, _u = aim(pg, sid, True)
                    if x2 is not None:
                        x, y = x2, y2
                click(pg, x, y); s = st(pg); hd = head(pg); mk = set(marks(pg))
                check(f"{T} muscle click ({'through the fade' if key != 'deltoid' else 'first'}): {key} card + marks, header '{hd and hd['kind']}: {hd and hd['t'][:30]}'",
                      s["view"] and s["view"]["kind"] == "muscle" and s["view"]["key"] == key and set(D["muscles"][key]["structures"]) <= mk and hd and hd["kind"] == "שריר" and hd["clear"])
                same_look(f"{key} click")
        # nerves on the model (the muscles hidden, so the nerve is in view) -- a spinal one and a cranial one
        pg.evaluate("() => __q334.layer('muscle', 0)"); pg.wait_for_timeout(300)
        spinal = sorted({n for k, m in D["muscles"].items() if m.get("kind") != "cranial" and m["roots"]["adopted"] for n in m["nerve_structures"] if n.endswith("_r")})
        cranial = sorted({n for k, m in D["muscles"].items() if m.get("kind") == "cranial" for n in m["nerve_structures"] if n.endswith("_r") or not re.search(r"_[lr]$", n)})
        unmark(pg)
        naim = []
        camN = pg.evaluate("() => __q334.cam()")
        for label, pool, kind in (("spinal nerve", spinal, "עצב"), ("cranial nerve", cranial, "עצב גולגולתי")):
            hit = None
            for zoom in (False, True):          # a thin nerve on a phone: the camera brought close to it (as a user zooms in)
                for sid in pool[:60]:
                    if not exists(pg, sid):
                        continue
                    pg.evaluate(f"() => __q334.cam({json.dumps(camN)})"); pg.wait_for_timeout(120 if not zoom else 0)
                    if zoom:
                        p = pg.evaluate(f"() => NMSKInnervation.frontOf('{sid}')")
                        if not p:
                            continue
                        pg.evaluate(f"() => __q334.cam({{tgt: {json.dumps(p[3])}, dist: {camN['dist'] * 0.25}}})"); pg.wait_for_timeout(450)
                    x, y, u = aim(pg, sid, True)
                    if x is not None:
                        hit = sid; break
                if hit:
                    break
            if check(f"{T} a {label} in view to click ({hit}{', zoomed in' if hit and zoom else ''})", hit):
                naim.append((label, kind, hit, x, y, pg.evaluate("() => __q334.cam()")))
        for label, kind, hit, x, y, cm in naim:
            pg.evaluate(f"() => __q334.cam({json.dumps(cm)})"); pg.wait_for_timeout(200)
            click(pg, x, y); s = st(pg); hd = head(pg); mk = set(marks(pg))
            want = {i for k, m in D["muscles"].items() if hit in m["nerve_structures"] for i in m["structures"] if not re.search(r"_l$", i)}
            check(f"{T} {label} click: {hit} + its muscles on its side marked ({len(mk)}), header '{hd and hd['kind']}: {hd and hd['t'][:30]}'",
                  s["view"] and s["view"]["kind"] == "nerve" and (s["view"]["key"] == hit and hit in mk or want <= mk and re.sub(r"_[lr]$", "", s["view"]["key"]) in D.get("q573", {})) and hd and hd["kind"] == kind and not any(i.endswith("_l") for i in mk)
                  and (want & mk or not want))
            same_look(f"{label} click")
        pg.evaluate(f"() => __q334.cam({json.dumps(camN)})")
        pg.evaluate("() => __q334.layer('muscle', 1)"); pg.wait_for_timeout(300)
        # Q573: a motor nerve mesh that no muscle record names (the trunk of CN XI, a named muscular branch) marks its muscles too
        bad, seen = [], 0
        for mesh, ks in D.get("q573", {}).items():
            sid = next((i for i in (mesh + "_r", mesh + "_l", mesh) if exists(pg, i)), None)
            if not sid:
                continue
            seen += 1; side = sid[-2:] if sid[-2:] in ("_l", "_r") else ""
            pg.evaluate(f"() => __q334.select('{sid}')"); settled(pg, sid)
            s, hd, mk = st(pg), head(pg), set(marks(pg))
            # per muscle, not per mesh: Base F keeps a replaced mesh in its list (the older anal sphincter) that is never shown or marked
            want = {k: {i for i in D["muscles"][k]["structures"] if (not side or i[-2:] not in ("_l", "_r") or i.endswith(side)) and exists(pg, i)} for k in ks}
            left = [k for k, ids in want.items() if ids and not ids & mk]
            if not (s["view"] and s["view"]["kind"] == "nerve" and s["view"]["key"] == sid and not left and sid in mk and hd and hd["kind"].startswith("עצב")):
                bad.append((sid, s["view"], left[:4], hd and hd["kind"]))
        check(f"{T} Q573: {seen} motor nerve meshes outside the records mark their muscles {bad[:4]}", seen >= 20 and not bad)
        sens = next((i for i in ("great_auricular_n_r", "sural_n_r") if exists(pg, i)), None)
        if sens:
            pg.evaluate(f"() => __q334.select('{sens}')"); settled(pg, sens); hd = head(pg)
            check(f"{T} Q573: a skin nerve ({sens}) says that it has no muscle ('{hd and hd['kind']}')", hd and ("עורי" in hd["kind"] or "אין לעצב זה שריר" in hd["why"]))
        pg.evaluate("() => __q334.select(null)"); pg.wait_for_timeout(300)
        # the cranial-nerve key, a root level (colour by root)
        pg.click(".inn-ctl [data-by=root]"); pg.wait_for_timeout(600); by0 = "root"
        pg.click('.inn-ax-x .inn-chip[data-key="CN VII"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        fx = set(D["muscles"]["frontalis"]["structures"])
        cnn = {n for m in D["muscles"].values() if m.get("kind") == "cranial" and "CN VII" in (m.get("cranial") or []) for n in m["nerve_structures"]}
        check(f"{T} CN VII key: its muscles and its nerve meshes marked ({len(mk)}; nerve {len(cnn & mk)}/{len(cnn)}), header '{hd and hd['kind']}'",
              s["pick"] and s["pick"]["key"] == "CN VII" and fx <= mk and (cnn & mk or not cnn) and hd and hd["kind"] == "עצב גולגולתי")
        same_look("CN VII key")
        v1 = pg.evaluate("() => { const b = document.querySelector('.inn-ax-x .inn-chip[data-key=\"CN V1\"]'); return b ? [b.disabled, b.title] : null; }")
        check(f"{T} CN V1 (sensory) shown greyed with the reason ({v1 and v1[1][:50]})", v1 and v1[0] and "sensory" in v1[1])
        pg.click('.inn-legend .inn-axc[data-key="C5"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        want = {i for m in D["muscles"].values() if "C5" in m["roots"]["adopted"] for i in m["structures"]}
        check(f"{T} C5 level: its myotome marked ({s['pick'] and s['pick']['n']} muscles), header '{hd and hd['kind']}', card = the list",
              s["pick"] and s["pick"]["key"] == "C5" and want <= mk and hd and hd["kind"] == "שורש (מיוטום)" and s["view"] is None)
        same_look("C5 level")
        # Undo after two picks: the first pick and its card come back
        pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit(0)"); pg.wait_for_timeout(300)
        pg.click('.inn-legend .inn-axc[data-key="C6"]'); pg.wait_for_timeout(500)
        pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit(0)"); pg.wait_for_timeout(300)
        pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        check(f"{T} Undo after C5 then C6: the C5 pick, its card and its marks back ({s['pick'] and s['pick']['key']}, '{hd and hd['t']}')",
              s["pick"] and s["pick"]["key"] == "C5" and want <= mk and hd and hd["t"] == "C5")
        pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(600)
        check(f"{T} Redo: C6 again ({st(pg)['pick'] and st(pg)['pick']['key']})", st(pg)["pick"] and st(pg)["pick"]["key"] == "C6" and head(pg)["t"] == "C6")
        # a trunk chip (colour by nerve)
        pg.click(".inn-ctl [data-by=nerve]"); pg.wait_for_timeout(600); by0 = "nerve"
        tk = pg.evaluate("() => (document.querySelector('.inn-legend .inn-chip[data-kind=trunk]') || {}).getAttribute ? document.querySelector('.inn-legend .inn-chip[data-kind=trunk]').getAttribute('data-key') : null")
        pg.click(f'.inn-legend .inn-chip[data-kind=trunk][data-key="{tk}"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg)
        check(f"{T} trunk chip {tk}: {s['pick'] and s['pick']['n']} muscles marked, header '{hd and hd['kind']}'",
              s["pick"] and s["pick"]["kind"] == "trunk" and s["pick"]["n"] > 0 and len(marks(pg)) > 0 and hd and hd["kind"] == "גזע עצבי")
        same_look("trunk chip")
        # plexus: a node, a nerve exit, a cutaneous node
        pg.click(".inn-ctl [data-by=plexus]"); pg.wait_for_timeout(700); by0 = "plexus"
        pg.click('.inn-legend .inn-chip[data-kind=node][data-key="brachial_cord_posterior"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        check(f"{T} posterior cord: {s['pick'] and s['pick']['n']} muscles downstream marked (deltoid in), header '{hd and hd['kind']}'",
              s["pick"] and s["pick"]["key"] == "brachial_cord_posterior" and set(D["muscles"]["deltoid"]["structures"]) <= mk and hd and hd["kind"].startswith("מקלעת"))
        same_look("plexus node")
        pg.click('.inn-legend .inn-px-seg[data-key="axillary_n"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg); mk = set(marks(pg))
        check(f"{T} axillary nerve exit: its muscles marked ({s['pick'] and s['pick']['n']}), header '{hd and hd['t']}'",
              s["pick"] and s["pick"]["key"] == "axillary_n" and set(D["muscles"]["deltoid"]["structures"]) <= mk and hd and "xillary" in hd["t"])
        same_look("nerve exit")
        pg.click('.inn-legend .inn-chip[data-kind=node][data-key="great_auricular_n"]'); pg.wait_for_timeout(500)
        s = st(pg); hd = head(pg)
        check(f"{T} great auricular (cutaneous): nothing marked, the card says why ('{hd and hd['why'][:50]}')",
              s["pick"] and s["pick"]["key"] == "great_auricular_n" and len(marks(pg)) == 0 and hd and "תחושתי" in hd["why"])
        same_look("cutaneous node")
        # the header's clear
        pg.click('.inn-legend .inn-chip[data-kind=node][data-key="brachial_cord_posterior"]'); pg.wait_for_timeout(400)
        pg.click(".inn-panel [data-inn=clear]"); pg.wait_for_timeout(500)
        s = st(pg)
        check(f"{T} clear: no pick, no card, no marks, nothing selected ({s['pick']}, {s['view']}, {len(marks(pg))})",
              s["pick"] is None and s["view"] is None and len(marks(pg)) == 0 and pg.evaluate("() => __modesState().selected") is None and head(pg) is None)
        same_look("clear")
        pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
        cv = pg.evaluate(CANVAS)
        check(f"{T} after leaving the mode: engine buffer {cv['bw']}x{cv['bh']} for a {cv['w']:.0f}x{cv['h']:.0f} box", cv["ok"])
    finally:
        check(f"{T} no page errors ({page_err[:2]})", not page_err)
        print(f"  [{T}] {len(ERRS) - errs0} failures", flush=True)
        b.close(); srv.terminate()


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
    as_built = "--as-built" in a
    with sync_playwright() as pl:
        for src in dirs:
            d, D = page_copy(src, as_built)
            for w, h in sizes:
                try:
                    run_size(pl, d, D, w, h, PAGE_KEY.get(src.name, src.name), as_built)
                except Exception as e:  # noqa: BLE001
                    check(f"[{src.name} {w}] run completed ({type(e).__name__}: {str(e)[:200]})", False)
    bad = len(ERRS)
    print("Q453_CLICKS_OK" if not bad else f"Q453_CLICKS_FAIL {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
