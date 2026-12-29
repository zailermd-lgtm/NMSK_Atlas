#!/usr/bin/env python3
"""Q508: anatomical variants drawn by the prevalence rule with a badge, the Variants panel (all / by region), the switcher
("Variants of <structure>"), undo, saved set + link round trip, and the restored nipple / areola with their "illustrative" badge.

    flock <lock> python3 scripts/anatomy/q508/verify_variants_q508.py <viewer dir> [<viewer dir> ...] [--size WxH ...] [--shots DIR]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
GROUPS = {"psoas_minor": ["psoas_minor_l", "psoas_minor_r"], "palmaris_longus": ["zan_palmaris_longus_muscle_l", "zan_palmaris_longus_muscle_r"],
          "plantaris": ["plantaris_l", "plantaris_r"], "pyramidalis": ["pyramidalis_l", "pyramidalis_r"],
          "fibularis_tertius": ["fibularis_tertius_l", "fibularis_tertius_r"], "accessory_parotid_gland": ["zan_accessory_parotid_gland_l", "zan_accessory_parotid_gland_r"]}
PL = GROUPS["palmaris_longus"]
ILL = ["nipple_l", "nipple_r", "areola_l", "areola_r"]


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)


def run(pl, d: Path, w: int, h: int, shots: Path | None):
    female = "female" in d.name
    tag = f"{'F' if female else 'M'} {w}x{h}"
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    phone = w <= 460
    pg = b.new_context(viewport={"width": w, "height": h}, has_touch=phone, is_mobile=phone).new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    ev = pg.evaluate
    try:
        pg.goto(f"http://127.0.0.1:{port}/{sorted(d.glob('atlas_viewer*.html'))[0].name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKSelectCtl && window.__q464 && window.NMSKHistory", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=60000)
            ev("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            pass
        Q.wait_ready(pg)
        ev("() => { try { localStorage.clear(); } catch (e) {} }")
        ev("() => { window.DR = i => { const a = window.__q464.alpha(i); return !!a && !(a.why === 'hidden') && a.a > 0; }; }")
        has = ev("() => !!(window.NMSKVariants && NMSKVariants.table().groups)")
        say(has, f"[{tag}] the variants table (nmsk-variants) and module are on the page")
        man = set(ev("() => window.__ANATOMY_MANIFEST__.meshes.map(m => m.id)"))
        vs = ev("() => window.__viewerState().hidden")
        say(vs == 0, f"[{tag}] hidden at load: {vs} (no variant here is present in 10 % of people or fewer; psoas minor ~60 % is drawn)")
        for g, ids in GROUPS.items():
            drawn = ev("(ids) => ids.map(i => DR(i))", ids)
            say(all(drawn) and all(i in man for i in ids), f"[{tag}] {g}: both sides drawn at load {drawn}")
        if not has:
            return
        tips = ev("(ids) => ids.map(i => NMSKVariants.tip(i))", [v[0] for v in GROUPS.values()])
        say(all("variant \u2014 present in about" in t and "doi" in t for t in tips), f"[{tag}] hover text names the prevalence and the source ({tips[1][:90]})")
        say(ev("() => NMSKVariants.labelSuffix('plantaris_l')") == " (variant)", f"[{tag}] label suffix '(variant)'")
        # list row badge
        ev("() => { const s = document.getElementById('search'); s.value = 'palmaris longus'; s.dispatchEvent(new Event('input', {bubbles: true})); }")
        pg.wait_for_timeout(800)
        rb = ev("() => Array.from(document.querySelectorAll('#list .vr-badge')).map(e => e.textContent)")
        say(len(rb) >= 1, f"[{tag}] list row badge on the search result ({rb[:2]})")
        ev("() => { const s = document.getElementById('search'); s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); }")
        # card + switcher (select through the engine, like a tap or a search pick)
        ev("(i) => window.__q508E && window.__q508E.select(i)", PL[0])
        pg.wait_for_timeout(900)
        card = ev("""() => { const i = document.getElementById('info'), q = document.querySelector('.qc-vr');
            const vis = e => !!(e && e.offsetParent && e.getBoundingClientRect().width > 0);
            const qs = Array.from(document.querySelectorAll('.qc-vr')).filter(vis);
            return {info: !!(i && i.querySelector('.vr-badge')), infoSw: !!(i && i.querySelector('.vr-sw')), infoVis: vis(i && i.querySelector('.vr-badge')),
                    quickVis: qs.length, quickBtn: qs.some(e => e.querySelector('.vr-open')), head: (i && i.querySelector('.vr-sw-h') || {}).textContent || ''}; }""")
        say((card["infoVis"] and card["infoSw"]) or (card["quickVis"] and card["quickBtn"]), f"[{tag}] name card shows the variant badge and the switcher / Variants button ({card})")
        if card["quickBtn"]:
            ev("() => { const b = Array.from(document.querySelectorAll('.qc-vr .vr-open')).filter(e => e.offsetParent)[0]; b && b.click(); }"); pg.wait_for_timeout(500)
            sw = ev("() => { const p = document.getElementById('vr-panel'); const f = p && !p.hidden && p.querySelector('.vr-focus .vr-sw-h'); return f ? f.textContent : ''; }")
            say("Variants of Palmaris longus" in sw, f"[{tag}] Variants button opens the switcher 'Variants of Palmaris longus' ({sw})")
            ev("() => NMSKVariants.openPanel(false)")
        if shots:
            pg.screenshot(path=str(shots / f"card_{'F' if female else 'M'}_{w}x{h}.png"))
        # switcher: left only
        ev("() => NMSKVariants.choose('palmaris_longus', 'l')"); pg.wait_for_timeout(400)
        st = ev("(ids) => ids.map(i => DR(i))", PL)
        say(st == [True, False] and ev("() => NMSKVariants.formNow('palmaris_longus')") == "l", f"[{tag}] switcher 'left side only': drawn {st}")
        ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
        st2 = ev("(ids) => ids.map(i => DR(i))", PL)
        say(st2 == [True, True], f"[{tag}] undo brings the right palmaris longus back {st2}")
        # panel and region switch
        ok_btn = ev("""() => { const b = document.getElementById('t-variants'); if (!b || !b.offsetParent) return null; const r = b.getBoundingClientRect(); const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return {x: r.left, y: r.top, w: r.width, h: r.height, top: t === b}; }""")
        say(bool(ok_btn) and ok_btn["top"] and ok_btn["x"] >= 0 and ok_btn["x"] + ok_btn["w"] <= w and (not phone or ok_btn["h"] >= 43.5), f"[{tag}] the Variants button is on screen and tappable ({ok_btn})")
        ev("() => NMSKVariants.openPanel(true)"); pg.wait_for_timeout(400)
        pv = ev("""() => { const p = document.getElementById('vr-panel'); if (!p || p.hidden) return null; const r = p.getBoundingClientRect();
            return {x: r.left, y: r.top, w: r.width, h: r.height, regs: p.querySelectorAll('input[data-vr-reg]').length, txt: p.querySelectorAll('.vr-txt').length,
                    small: Array.from(p.querySelectorAll('input,button')).filter(e => { const b = e.closest('label') || e; const q = b.getBoundingClientRect(); return q.height < (innerWidth <= 900 ? 43.5 : 1); }).length}; }""")
        say(bool(pv) and pv["x"] >= -1 and pv["y"] >= -1 and pv["x"] + pv["w"] <= w + 1 and pv["y"] + pv["h"] <= h + 1 and pv["regs"] >= 5,
            f"[{tag}] Variants panel inside the viewport with all + region switches ({pv})")
        say(bool(pv) and pv["small"] == 0, f"[{tag}] panel touch targets >= 44 px on phone ({pv and pv['small']} small)")
        if shots:
            pg.screenshot(path=str(shots / f"panel_{'F' if female else 'M'}_{w}x{h}.png"))
        ev("() => { const c = document.querySelector('#vr-panel input[data-vr-reg=upper_limb]'); c.checked = false; c.dispatchEvent(new Event('change')); }")
        pg.wait_for_timeout(500)
        st3 = ev("(ids) => ids.map(i => DR(i))", PL)
        other = ev("() => DR('plantaris_l')")
        say(st3 == [False, False] and other, f"[{tag}] region switch 'upper limb' off hides only its variants (palmaris {st3}, plantaris drawn {other})")
        ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
        say(ev("(ids) => ids.every(i => DR(i))", PL), f"[{tag}] undo of the region switch")
        ev("() => NMSKVariants.setRegion('*', false)"); pg.wait_for_timeout(500)
        alloff = ev("(g) => Object.values(g).flat().every(i => !DR(i))", GROUPS)
        ev("() => NMSKVariants.setRegion('*', true)"); pg.wait_for_timeout(500)
        allon = ev("(g) => Object.values(g).flat().every(i => DR(i))", GROUPS)
        say(alloff and allon, f"[{tag}] 'Show all variants' off / on ({alloff}, {allon})")
        # saved set + link round trip
        ev("() => NMSKVariants.choose('plantaris', 'r')"); pg.wait_for_timeout(300)
        ev("() => NMSKSelectCtl.markIds(['zan_palmaris_longus_muscle_l'], true)"); pg.wait_for_timeout(300)
        link = ev("() => NMSKSelectCtl.link()")
        saved = ev("() => NMSKSelectCtl.save('q508 test')")
        ev("() => NMSKVariants.choose('plantaris', 'both')"); pg.wait_for_timeout(300)
        ev("() => NMSKSelectCtl.load('q508 test')"); pg.wait_for_timeout(500)
        r1 = ev("() => [DR('plantaris_l'), DR('plantaris_r')]")
        say(saved and r1 == [False, True], f"[{tag}] saved set restores the variant form (plantaris drawn {r1})")
        ev("() => NMSKVariants.choose('plantaris', 'both')"); pg.wait_for_timeout(300)
        ev("(t) => NMSKSelectCtl.importText(t)", link); pg.wait_for_timeout(500)
        r2 = ev("() => [DR('plantaris_l'), DR('plantaris_r')]")
        say("v:" in link and r2 == [False, True], f"[{tag}] share link carries the variants (v: field) and restores them {r2}")
        ev("() => NMSKVariants.choose('plantaris', 'both')"); ev("() => NMSKVariants.openPanel(false)")
        # nipple / areola
        if female:
            ill = ev("(ids) => ids.map(i => ({id: i, drawn: DR(i), badge: NMSKVariants.badge(i)}))", ILL)
            say(all(x["drawn"] for x in ill) and all("illustrative shape (sculpted reference, not measured)" in x["badge"] for x in ill),
                f"[{tag}] nipple + areola (both sides) drawn at load with the illustrative badge ({[x['drawn'] for x in ill]})")
            ev("(i) => window.__q508E && window.__q508E.select(i)", "nipple_l"); pg.wait_for_timeout(700)
            cv = ev("() => Array.from(document.querySelectorAll('.qc-vr')).filter(e => e.offsetParent).map(e => e.textContent).join('|')")
            say("illustrative shape" in cv, f"[{tag}] the nipple's visible card says 'illustrative shape' ({cv[:80]})")
            if shots:
                pg.screenshot(path=str(shots / f"nipple_card_F_{w}x{h}.png"))
        else:
            say(not [i for i in ILL if i in man], f"[{tag}] Male page has no nipple / areola mesh (none in the donor data)")
        say(not errs, f"[{tag}] no page errors ({errs[:2]})")
    finally:
        b.close(); srv.terminate()


def main():
    a = sys.argv[1:]
    sizes, shots = [], None
    while "--size" in a:
        i = a.index("--size"); sizes.append(tuple(map(int, a[i + 1].split("x")))); del a[i:i + 2]
    if "--shots" in a:
        i = a.index("--shots"); shots = Path(a[i + 1]); shots.mkdir(parents=True, exist_ok=True); del a[i:i + 2]
    with sync_playwright() as pl:
        for d in a:
            for w, h in (sizes or [(1400, 800)]):
                run(pl, Path(d), w, h, shots)
    print("Q508_VARIANTS_OK" if not BAD else f"Q508_VARIANTS_FAIL {len(BAD)}")
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
