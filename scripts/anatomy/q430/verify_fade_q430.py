"""Q430: the FADE level is the user's to set -- the fade level and the bone floor, everywhere the rest is faded.

Owner (2026-12-08): "It should be possible to control the level of the FADE."

On one Base page at one size (checked through NMSKSelectCtl / NMSKHistory and real clicks; the effect on the figure through screenshots):
  (Q464 changed the expectations, owner 2026-12-15: the number shown and set is the TRANSPARENCY of the faded; default 70 % (opacity 0.30);
   no floor unless the user switches one on -- the bone floor is "minimum visibility for bone", off by default; the taps are 30/50/70/90 %.)
  A  defaults (Q464): opacity 30 % (transparency 70 %), bone floor off, every class at the same opacity (fadeAlpha per class), and the
     fade view at the defaults is drawn pixel for pixel as with a flat rule (no class floor) put back on the same page; with --before the difference to the page before
     this round is printed for information (the software renderer is not pixel-stable between two loads of one page);
  B  Fade on the others in the selection box: the fade box comes up under the actions with the live value; the one-tap levels
     5 / 15 / 30 / 50 % set it (real clicks), the slider sets it, each is one undo step (Undo / Redo of the page-wide history);
     the figure changes with the level (screenshots at 5 % and 50 % differ);
  C  the bone floor: "Keep bone at least" 0 % lets bone fade like the rest (fadeAlpha('bone') == the fade), the figure changes
     (screenshots at floor 0 / 55 differ), 55 % puts Q300's floor back, the slider sets any value (cartilage keeps 40/55 of it);
  D  both values travel with the page-wide snapshot (saved views), the link, and the browser preferences across a reload;
  E  the planning workspace (injection mode): the plan's own fade carries the same box on its card, hidden until the rest is
     faded, and a tap there sets the controller's level; the innervation mode likewise, when its sidecar is on the page;
  F  phone sizes: the box is reachable inside the bottom sheet, no horizontal page scroll; no page errors.

  python3 scripts/anatomy/q430/verify_fade_q430.py <page dir> [--size 1400x800] [--before <page dir>] [--shots DIR]
      -> Q430_FADE_OK / Q430_FADE_FAIL n
"""
import io, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (page copy, wait_ready, reload; Q.V = serve / route / open_page)
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image

ST = "() => { const s = NMSKSelectCtl.state(); return {n: s.marks.length, sel: s.sel, oth: s.oth, fade: s.fade, floor: s.floor}; }"
AL = "() => { const C = NMSKSelectCtl; return {muscle: C.fadeAlpha('muscle'), bone: C.fadeAlpha('bone'), cartilage: C.fadeAlpha('cartilage'), fl: C.fadeFloor()}; }"
FB = """(sel) => { const b = document.querySelector(sel); if (!b) return null; const r = b.getBoundingClientRect(), s = getComputedStyle(b);
  let shown = !b.hidden && s.display !== 'none' && r.width > 20 && r.height > 10;
  for (let p = b.parentElement; p && shown; p = p.parentElement) { if (p.hidden || getComputedStyle(p).display === 'none') shown = false; if (p.tagName === 'DETAILS' && !p.open) shown = false; }
  const v = b.querySelector('[data-fb="v"]'), fv = b.querySelector('[data-fb="fv"]'), lab = b.querySelector('.ssfb-l');
  const on = [...b.querySelectorAll('.ssfb-t[aria-pressed="true"]')].map(e => e.getAttribute('data-fa') != null ? 'fa' + e.getAttribute('data-fa') : 'fl' + e.getAttribute('data-fl'));
  return {shown, parent: b.parentElement ? (b.parentElement.id || b.parentElement.className) : '', v: v ? v.textContent : '', fv: fv ? fv.textContent : '', lab: lab ? lab.textContent : '', on,
    l: r.left, r: r.right, t: r.top, b: r.bottom, vw: innerWidth, vh: innerHeight, hscroll: document.scrollingElement.scrollWidth > innerWidth + 1}; }"""
CANVAS = """() => { let best = null; document.querySelectorAll('canvas').forEach(c => { const q = c.getBoundingClientRect();
  if (q.width > 200 && q.height > 200 && (!best || q.width * q.height > best.width * best.height)) best = {x: q.left, y: q.top, width: q.width, height: q.height}; }); return best; }"""
HIDE_UI = "(on) => { document.documentElement.classList.toggle('q430-shot', on); let s = document.getElementById('q430-shot-css'); if (!s) { s = document.createElement('style'); s.id = 'q430-shot-css'; s.textContent = 'html.q430-shot body > *:not(canvas):not(#view):not(:has(canvas)) {visibility:hidden!important}'; document.head.appendChild(s); } }"


def shot(pg, name=None, shots=None):
    """the figure only: every other box hidden for the moment of the screenshot, so the comparison is about the drawing"""
    pg.evaluate(HIDE_UI, True); pg.wait_for_timeout(900)
    r = pg.evaluate(CANVAS)
    png = pg.screenshot(clip={"x": r["x"], "y": r["y"], "width": min(r["width"], pg.viewport_size["width"] - r["x"]), "height": min(r["height"], pg.viewport_size["height"] - r["y"])})
    pg.evaluate(HIDE_UI, False)
    if shots and name:
        (Path(shots) / (name + ".png")).write_bytes(png)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.int16)


def diff(a, b):
    if a.shape != b.shape:
        return 999.0, 1.0
    d = np.abs(a - b).max(axis=2)
    return float(d.mean()), float((d > 8).mean())


def fade_view(pg):
    """mark one structure (a muscle if the page names one) and put all the others into Fade through the selection box (Invert + Fade)"""
    pg.evaluate("""() => { const C = NMSKSelectCtl, ids = C.othersIds(); let id = ids.find(i => /biceps_brachii|biceps-brachii|bicepsbrachii/i.test(i)) ||
      ids.find(i => /deltoid|pectoralis|gastrocnemius/i.test(i)) || ids[Math.floor(ids.length / 2)];
      C.markIds([id], true, true); C.setScope('sel'); NMSKHistory.commit(); }""")
    pg.wait_for_timeout(500)
    pg.evaluate("() => { NMSKSelectCtl.openPanel(); NMSKSelectCtl.setScope('oth'); }"); pg.wait_for_timeout(300)
    pg.click('#ss-panel [data-a="fade"]'); pg.wait_for_timeout(700)


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    before = Path(a[a.index("--before") + 1]) if "--before" in a else None
    shots = a[a.index("--shots") + 1] if "--shots" in a else None
    if shots: Path(shots).mkdir(parents=True, exist_ok=True)
    phone = w <= 560
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1
        return ok

    near = lambda x, y, e=0.006: x is not None and abs(x - y) <= e
    tag = f"{src.name} @ {w}x{h}"
    print("===", tag, "===", flush=True)
    with sync_playwright() as pl:
        ref = None
        for k in ((1,) if before else ()):
            srv, b, pg = Q.V.open_page(pl, Q.page_copy(before, False), w, h)
            try:
                Q.wait_ready(pg)
                pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)
                fade_view(pg)
                if k == 1:
                    print("     before page:", json.dumps(pg.evaluate(ST)))
                    ref = shot(pg, f"before_{src.name}_{w}x{h}", shots)
            finally:
                b.close(); srv.kill()
        srv, b, pg = Q.V.open_page(pl, Q.page_copy(src, False), w, h)
        try:
            Q.wait_ready(pg)
            pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)
            st = lambda: pg.evaluate(ST); al = lambda: pg.evaluate(AL); fb = lambda s="#ssp-fade": pg.evaluate(FB, s)
            # A. defaults
            s0, a0 = st(), al()
            say(near(s0["fade"], 0.30) and near(s0["floor"], 0), f"A defaults (Q464): opacity {s0['fade']} (70 % transparency), bone floor {s0['floor']} (off)")
            say(near(a0["muscle"], 0.30) and near(a0["bone"], 0.30) and near(a0["cartilage"], 0.30) and near(a0["fl"]["cartilage"], 0),
                f"A per-class fade at the defaults is one level, no floor: {json.dumps(a0)}")
            fade_view(pg)
            s1 = st()
            say(s1["n"] == 1 and s1["oth"] == "fade" and s1["sel"] == "show", f"B Fade on the others from the box: {json.dumps(s1)}")
            # A, same page: the drawing at the defaults against the pre-Q430 fade rule put back for the moment (Q300's fixed table)
            cur = shot(pg, f"after_{src.name}_{w}x{h}", shots)
            pg.evaluate("() => NMSKSelectCtl.setFade(0.30, true)")          # the same state redrawn: the renderer's own noise floor
            cur2 = shot(pg, f"after2_{src.name}_{w}x{h}", shots)
            mn, fn = diff(cur, cur2)
            print(f"     noise floor (same state, redrawn): mean diff {mn:.3f}, {fn*100:.3f} % of pixels > 8", flush=True)
            pg.evaluate("""() => { const C = NMSKSelectCtl; C.__q430 = C.fadeAlpha; const T = {};
              C.fadeAlpha = function (cls) { return Math.max(C.state().fade, (cls && T[cls]) || 0); }; C.setFade(0.30, true); }""")
            old = shot(pg, f"oldrule_{src.name}_{w}x{h}", shots)
            pg.evaluate("() => { const C = NMSKSelectCtl; C.fadeAlpha = C.__q430; delete C.__q430; C.setFade(0.30, true); }")
            m, f = diff(old, cur2)
            say(f <= max(fn * 1.5, 0.0005), f"A the fade view at the defaults is drawn as with a flat rule, no floor (same page: mean diff {m:.3f}, {f*100:.3f} % of pixels > 8; noise floor {fn*100:.3f} %)")
            if ref is not None:
                # across page loads the software renderer is not pixel-stable (measured: the before page against itself, 1st vs 2nd open,
                # 0.6-1.0 % of pixels), so the before page is reported, not judged
                m, f = diff(ref, cur)
                print(f"     info: against the before page (another load): mean diff {m:.3f}, {f*100:.3f} % of pixels > 8", flush=True)
            if "--only-a" in a:
                raise SystemExit(print(("Q430_FADE_OK" if not bad else f"Q430_FADE_FAIL {bad}") + f"  [{tag}, A only]", flush=True))
            f1 = fb()
            say(f1 and f1["shown"] and f1["parent"] == "ssp-body" and f1["v"].startswith("70 %") and "fa70" in f1["on"] and "שקיפות האחרים" in f1["lab"],
                f"B the fade box is up under the actions with the live value: {json.dumps(f1)}")
            # B. one-tap levels, real clicks, one undo step each
            pg.click('#ssp-fade [data-fa="50"]'); pg.wait_for_timeout(500); pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(500)
            f2, a2 = fb(), al()
            say(near(st()["fade"], 0.50) and f2["v"].startswith("50 %") and f2["on"] == ["fa50", "fl0"] and near(a2["muscle"], 0.50) and near(a2["bone"], 0.50),
                f"B tap 50 % transparency: opacity {st()['fade']}, shown '{f2['v']}', pressed {f2['on']}, muscle {a2['muscle']}, bone {a2['bone']}")
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            u = st()["fade"]; pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(500)
            say(near(u, 0.30) and near(st()["fade"], 0.50), f"B Undo takes the tap back ({u}), Redo puts it again ({st()['fade']})")
            pg.evaluate("""() => { const s = document.querySelector('#ssp-fade [data-fb="fade"]'); s.value = '42'; s.dispatchEvent(new Event('input', {bubbles: true}));
              s.dispatchEvent(new Event('change', {bubbles: true})); }"""); pg.wait_for_timeout(900)
            f3 = fb()
            say(near(st()["fade"], 0.58) and f3["v"].startswith("42 %") and not any(x.startswith("fa") for x in f3["on"]), f"B slider 42 % transparency: opacity {st()['fade']}, shown '{f3['v']}'")
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            say(near(st()["fade"], 0.50), f"B one Undo takes the slider back to 50 % ({st()['fade']})")
            pg.click('#ssp-fade [data-fa="90"]'); pg.wait_for_timeout(500)
            i5 = shot(pg, f"fade90_{src.name}_{w}x{h}", shots)
            pg.click('#ssp-fade [data-fa="30"]'); pg.wait_for_timeout(500)
            i50 = shot(pg, f"fade30_{src.name}_{w}x{h}", shots)
            m, f = diff(i5, i50)
            say(f > 0.01, f"B the figure follows the level: 90 % vs 30 % transparency differ on {f*100:.1f} % of pixels (mean {m:.2f})")
            # C. the bone floor (Q464: 'minimum visibility for bone', off by default)
            pg.click('#ssp-fade [data-fa="90"]'); pg.wait_for_timeout(400)
            c0, fc0 = al(), fb()
            say(near(st()["floor"], 0) and near(c0["bone"], 0.10) and near(c0["cartilage"], 0.10) and "כבוי" in fc0["fv"],
                f"C floor off by default: bone fades like the rest ({json.dumps(c0)}), shown '{fc0['fv']}'")
            ib0 = shot(pg, f"floor00_{src.name}_{w}x{h}", shots)
            pg.click('#ssp-fade .ssfb-fl > summary'); pg.wait_for_timeout(300)
            pg.click('#ssp-fade [data-fl="55"]'); pg.wait_for_timeout(500)
            ib55 = shot(pg, f"floor55_{src.name}_{w}x{h}", shots)
            m, f = diff(ib55, ib0)
            say(f > 0.003, f"C the figure follows the floor: floor 55 vs off at 90 % transparency differ on {f*100:.2f} % of pixels (mean {m:.2f})")
            pg.evaluate("""() => { const s = document.querySelector('#ssp-fade [data-fb="floor"]'); s.value = '30'; s.dispatchEvent(new Event('input', {bubbles: true}));
              s.dispatchEvent(new Event('change', {bubbles: true})); }"""); pg.wait_for_timeout(700)
            c3 = al()
            say(near(c3["bone"], 0.30) and near(c3["cartilage"], 0.30 * 0.40 / 0.55, 0.002), f"C floor slider 30: {json.dumps(c3['fl'])}")
            pg.click('#ssp-fade [data-fl="55"]'); pg.wait_for_timeout(500)
            c5 = al()
            say(near(c5["fl"]["bone"], 0.55) and near(c5["fl"]["cartilage"], 0.40, 0.0005), f"C tap 55 %: Q300's floor back {json.dumps(c5['fl'])}")
            # D. saved view / link / preferences
            pg.click('#ssp-fade [data-fa="70"]'); pg.wait_for_timeout(300)
            pg.evaluate("""() => { const s = document.querySelector('#ssp-fade [data-fb="floor"]'); s.value = '20'; s.dispatchEvent(new Event('input', {bubbles: true}));
              s.dispatchEvent(new Event('change', {bubbles: true})); NMSKHistory.commit(); }"""); pg.wait_for_timeout(700)
            sn = pg.evaluate("() => NMSKHistory.snapshot().selection")
            say(near(sn.get("fade"), 0.30) and near(sn.get("flo"), 0.20), f"D the page snapshot (saved views) carries both: fade {sn.get('fade')}, flo {sn.get('flo')}")
            link = pg.evaluate("() => NMSKSelectCtl.link()")
            say(link.split("~")[-1].split(".")[2] == "30" and link.split("~")[-1].split(".")[-1] == "20", f"D the link carries both: ...{link[-40:]}")
            Q.reload(pg); pg.wait_for_timeout(800)
            sr = st()
            say(near(sr["fade"], 0.30) and near(sr["floor"], 0.20), f"D after a reload the preferences are back: fade {sr['fade']}, floor {sr['floor']}")
            pg.evaluate("() => { NMSKSelectCtl.setFade(0.30); NMSKSelectCtl.setFloor(0); NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(500)
            # F. phone / layout
            fade_view(pg)
            pg.evaluate("() => { const e = document.querySelector('#ssp-fade'); if (e) e.scrollIntoView({block: 'nearest'}); }"); pg.wait_for_timeout(300)
            fp = fb()
            say(fp["shown"] and fp["l"] >= 0 and fp["r"] <= fp["vw"] + 0.5 and fp["t"] >= 0 and fp["b"] <= fp["vh"] + 0.5 and not fp["hscroll"],
                f"F the box is on screen inside the {'bottom sheet' if phone else 'selection box'}, no page scroll sideways: {json.dumps({k: round(v) if isinstance(v, float) else v for k, v in fp.items() if k in ('l','r','t','b','vw','vh','hscroll')})}")
            pg.click('#ssp-fade [data-fa="50"]'); pg.wait_for_timeout(400)
            say(near(st()["fade"], 0.50), f"F a tap at this size works ({st()['fade']})")
            pg.evaluate("() => { NMSKSelectCtl.setFade(0.30); NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(400)
            # E. the workspace modes
            has_inj = pg.evaluate("() => !!(window.NMSKModes && window.NMSKClinicalTool && NMSKClinicalTool.planPick)")
            if not has_inj:
                say(False, "E the injection mode is on the page")
            else:
                pg.evaluate("() => { const c = document.getElementById('mw-close'); if (c) c.click(); NMSKModes.enter('inj'); }"); pg.wait_for_timeout(2500)
                e0 = fb(".mc-right .ssfb")
                say(e0 is not None and not e0["shown"], f"E injection mode: the plan card carries the fade box, hidden before anything is faded ({e0 and e0['shown']})")
                ok = pg.evaluate("""() => { const T = NMSKClinicalTool; let i = T.recs.findIndex(r => /biceps brachii/i.test(r.name));
                  if (i < 0) i = T.recs.findIndex(r => /deltoid|gastrocnemius|pectoralis major/i.test(r.name)); if (i < 0) return false; T.planPick(i); return true; }""")
                pg.wait_for_timeout(1500)
                pg.evaluate("() => { const e = document.querySelector('.mc-right .ssfb'); if (e) e.scrollIntoView({block: 'nearest'}); }"); pg.wait_for_timeout(400)
                e1 = fb(".mc-right .ssfb")
                say(ok and e1 and e1["shown"] and st()["oth"] == "fade" and e1["v"].startswith("70 %") and e1["t"] >= 0 and e1["b"] <= e1["vh"] + 0.5,
                    f"E after the plan pick the rest is faded and the box shows '{e1 and e1['v']}' ('{e1 and e1['lab']}') on screen")
                try:
                    pg.click('.mc-right .ssfb [data-fa="50"]', timeout=8000); pg.wait_for_timeout(500)
                except Exception as ex:
                    print("     click failed:", str(ex)[:160])
                say(near(st()["fade"], 0.50), f"E a tap on the plan card sets the level ({st()['fade']})")
                pg.evaluate("() => { NMSKHistory.commit(); NMSKHistory.undo(); }"); pg.wait_for_timeout(500)
                say(near(st()["fade"], 0.30), f"E Undo in the mode takes it back ({st()['fade']})")
                pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
                pg.evaluate("() => { NMSKSelectCtl.setFade(0.30); NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(400)
            has_inn = pg.evaluate("() => { try { NMSKModes.enter('inn'); } catch (e) { return false; } return NMSKModes.current() === 'inn'; }")
            pg.wait_for_timeout(2500)
            if has_inn:
                i0 = fb(".inn-ctl .ssfb")
                pg.evaluate("""() => { const C = NMSKSelectCtl, ids = C.othersIds(); C.markIds([ids.find(i => /biceps|deltoid/i.test(i)) || ids[0]], true, true); C.setGroup('oth', 'fade', true); }""")
                pg.wait_for_timeout(800)
                pg.evaluate("() => { const e = document.querySelector('.inn-ctl .ssfb'); if (e) e.scrollIntoView({block: 'nearest'}); }"); pg.wait_for_timeout(300)
                i1 = fb(".inn-ctl .ssfb")
                try:
                    pg.click('.inn-ctl .ssfb [data-fa="90"]', timeout=8000); pg.wait_for_timeout(500)
                except Exception as ex:
                    print("     click failed:", str(ex)[:160])
                say(i0 is not None and not i0["shown"] and i1 and i1["shown"] and near(st()["fade"], 0.10),
                    f"E innervation mode: the box comes up when the rest is faded ({i0 and i0['shown']} -> {i1 and i1['shown']}) and a tap sets the level ({st()['fade']})")
                pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1200)
            else:
                print("     (no innervation mode on this page: E-inn not checked)")
            errs = [e for e in Q.V.ERRS if "page error" in e]
            say(not errs, f"F no page errors ({errs[:2]})")
        finally:
            b.close(); srv.kill()
    print(("Q430_FADE_OK" if not bad else f"Q430_FADE_FAIL {bad}") + f"  [{tag}]", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
