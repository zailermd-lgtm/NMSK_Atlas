#!/usr/bin/env python3
"""Q470: ONE simple way in to myotomes, dermatomes, the nerves of a muscle and the bones' attachments -- browser check, one Base page, one size.

Owner, 2026-12-17 (translated): "In MUSCLE INNERVATION we need myotomes, dermatomes, peripheral innervation, and the option to go through
the bones with the attachment points of the muscles by origin and insertion, with the option to add ligaments." -- "A convenient and simple
access."

  A  at load, with no menu opened: the bar's "Muscles & nerves" button is on the screen, whole, inside the viewport (phone: without scrolling
     the bar), tap target >= 40 px;
  B  each of the four choices is reached with TWO real taps (the bar button, the choice) and lands in the right tool and mode:
       myo   -> Muscle innervation mode, Show = Muscles, colour by root (Q480: a myotome is a root)
       derm  -> the same mode, Show = Skin (dermatomes), the skin layer on
       nerve -> the same mode, muscles, the search field on the screen (desktop: it has the cursor)
       bones -> the Attachments panel open on a bone (bone browser), markers drawn on that bone only
     the sequence is run back to back (from inside the mode too), and the window's choices are >= 40 px tall;
  C  the bone browser: Next changes the bone (and the markers follow it), Prev brings the first back, Undo puts the bone back;
  D  "Include ligaments" (on by default): on a bone with ligament ends, a real tap hides the ligament rows and markers and the window SAYS
     ligaments are hidden; a second tap brings them back;
  E  the coverage line carries the sidecar's numbers (structures per group, tendons with both ends); ends with no placed point are listed
     greyed (as many as the bone line counts);
  F  phone: every visible control of the panel's top block and its list rows is >= 40 px tall; no horizontal page scroll;
  G  no page errors.

  python3 scripts/anatomy/q470/verify_access_q470.py <page dir> [--size 1400x800] [--shots DIR]   -> Q470_ACCESS_OK / Q470_ACCESS_FAIL n
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

AST = "() => __att451State()"
IST = "() => __innState()"
RECT = """(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
  return {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight,
          shown: !e.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 4 && r.height > 4,
          hscroll: document.documentElement.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1}; }"""
SMALL = """(sel) => { const out = []; document.querySelectorAll(sel).forEach(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
  if (e.closest('[hidden]') || cs.display === 'none' || r.width < 2 || r.height < 2) return; if (r.height < 40) out.push((e.id || e.className || e.tagName) + ':' + Math.round(r.height)); }); return out; }"""


def main():
    a = sys.argv[1:]
    src = Path(a[0]); w, h = 1400, 800
    if "--size" in a:
        w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    phone = w <= 560
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
        bad += 0 if ok else 1
        return ok

    print("===", src.name, f"@ {w}x{h}", "===", flush=True)
    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, Q.page_copy(src, False), w, h)
        try:
            Q.wait_ready(pg)
            pg.wait_for_function("() => window.__att451State && __att451State().loaded && window.__innState && __innState().loaded", timeout=60000)
            pg.wait_for_timeout(1200)
            # A. the entry at load
            r = pg.evaluate(RECT, "#qg-muscles")
            say(bool(r and r["shown"] and r["l"] >= -1 and r["r"] <= r["vw"] + 1 and r["t"] >= -1 and r["b"] <= r["vh"] + 1 and (r["h"] >= 40 or not phone)),
                f"A the bar's 'Muscles & nerves' button is on the screen at load, whole, no menu opened: {r and [round(r[k]) for k in ('l', 't', 'r', 'b')]} h {r and round(r['h'])} (phone: >= 40)")
            say(bool(r) and pg.inner_text("#qg-muscles").strip().startswith("Muscles & nerves"), "A it is named in words: " + repr(r and pg.inner_text("#qg-muscles").strip()))
            if shots:
                pg.screenshot(path=str(shots / f"{src.name}_{w}x{h}_A_load.png"))

            def tap(sel):
                pg.click(sel, timeout=8000)

            def two_taps(k):
                taps = 0
                inmode = pg.evaluate("() => NMSKModes.current() === 'inn'")
                ent = "#mxa-mb" if inmode else "#qg-muscles"
                er = pg.evaluate(RECT, ent)
                if not (er and er["shown"] and er["r"] <= er["vw"] + 1 and er["l"] >= -1 and (er["h"] >= 40 or not phone)):
                    say(False, f"B the entry {ent} is not whole on the screen: {er}")
                tap(ent); taps += 1; pg.wait_for_timeout(500)
                rr = pg.evaluate(RECT, "#nm-mxa")
                small = pg.evaluate(SMALL, "#nm-mxa button")
                okw = bool(rr and rr["shown"] and rr["l"] >= -1 and rr["r"] <= rr["vw"] + 1 and rr["b"] <= rr["vh"] + 1)
                tap(f'#nm-mxa button[data-mx="{k}"]'); taps += 1; pg.wait_for_timeout(2500)
                return taps, okw, small, rr

            def ist():
                return pg.evaluate(IST)

            # B. the four choices, back to back (from inside the mode too)
            seq = ["myo", "derm", "nerve", "bones", "derm"]
            for i, k in enumerate(seq):
                try:
                    taps, okw, small, rr = two_taps(k)
                except Exception as e:      # noqa: BLE001
                    say(False, f"B {k}: a tap failed: {str(e)[:200]}")
                    continue
                say(okw and not small, f"B {k}: the window opened in the viewport, choices >= 40 px (too small: {small}) {rr and [round(rr[x]) for x in ('l', 't', 'r', 'b')]}")
                s = ist(); at = pg.evaluate(AST); acc = pg.evaluate("() => NMSKMuscleAccess.state()")
                if k == "myo":
                    ok = s["on"] and s["layer"] == "myo" and s["by"] == "root" and not at["open"]
                    say(ok, f"B myotomes in {taps} taps: innervation mode on={s['on']}, show={s['layer']}, colour by={s['by']}, attachments panel open={at['open']}")
                elif k == "derm":
                    ok = s["on"] and s["layer"] == "derm" and s["cats"]["skin"] and not at["open"]
                    say(ok, f"B dermatomes in {taps} taps (step {i + 1}): mode on={s['on']}, show={s['layer']}, skin layer={s['cats']['skin']}")
                elif k == "nerve":
                    q = pg.evaluate(RECT, ".inn-side .inn-q")
                    foc = pg.evaluate("() => !!(document.activeElement && document.activeElement.classList.contains('inn-q'))")
                    ok = s["on"] and s["layer"] == "myo" and bool(q and q["shown"]) and (phone or foc)
                    say(ok, f"B nerves of a muscle in {taps} taps: mode on={s['on']}, show={s['layer']}, search field shown={bool(q and q['shown'])}, has the cursor={foc}")
                    # one real use: type a muscle, take the first result -> its card names a nerve
                    try:
                        pg.fill(".inn-side .inn-q", "biceps"); pg.wait_for_timeout(700)
                        pg.click(".inn-side .inn-resbox button[data-res]", timeout=5000); pg.wait_for_timeout(1200)
                        s2 = ist(); txt = pg.inner_text(".inn-side .inn-panel")[:400]
                        say(s2["view"] is not None and s2["view"]["kind"] == "muscle" and "nerve" in txt.lower(),
                            f"B ... a muscle from the search gives its card with the nerve: view={s2['view']}, card starts {txt[:90]!r}")
                    except Exception as e:  # noqa: BLE001
                        say(False, f"B ... search a muscle failed: {str(e)[:160]}")
                else:
                    mk = pg.evaluate("() => NMSKAttach.markers().map(m => m.bone)")
                    bn = at.get("bone_now")
                    ok = at["open"] and not s["on"] and bn is not None and len(mk) > 0 and all(x == bn["b"] for x in mk)
                    say(ok, f"B bones in {taps} taps: panel open={at['open']}, mode left={not s['on']}, bone={bn and bn['b']} ({bn and bn['k'] + 1}/{bn and bn['of']}), "
                            f"markers {len(mk)} all on it={all(x == (bn or {}).get('b') for x in mk)}")
                    if shots:
                        pg.screenshot(path=str(shots / f"{src.name}_{w}x{h}_B_bones.png"))
                say(acc["err"] == "", f"B {k}: no error from the entry ({acc['err']!r})")
            # back to the panel for C-F
            pg.evaluate("() => { try { NMSKModes.exit(); } catch (e) {} }"); pg.wait_for_timeout(800)
            two_taps("bones")
            at0 = pg.evaluate(AST); b0 = at0["bone_now"]["b"]
            # C. Prev / Next
            tap('#nm-att button[data-a="bnext"]'); pg.wait_for_timeout(1500)
            at1 = pg.evaluate(AST); b1 = at1["bone_now"]["b"]
            mk1 = pg.evaluate("() => NMSKAttach.markers().map(m => m.bone)")
            sel1 = pg.evaluate("() => document.getElementById('att-b').value")
            fly = at1["fly"]
            say(b1 != b0 and sel1 == b1 and all(x == b1 for x in mk1), f"C Next: {b0} -> {b1} (list shows {sel1}), {len(mk1)} markers all on it, camera flown: {bool(fly)}")
            tap('#nm-att button[data-a="bprev"]'); pg.wait_for_timeout(1500)
            b2 = pg.evaluate(AST)["bone_now"]["b"]
            say(b2 == b0, f"C Prev brings the first bone back: {b2}")
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1200)
            b3 = (pg.evaluate(AST)["bone_now"] or {}).get("b")
            say(b3 == b1, f"C Undo puts the bone back to {b1}: {b3}")
            # D. the ligament switch, on a bone with ligament ends (placed)
            D = pg.evaluate("() => { const d = NMSKAttach.data(); const n = {}; d.items.forEach(it => { if (it.g !== 'lig') return; it.ends.forEach(e => { if (e.bone && Object.keys(e.pts || {}).length) n[e.bone] = (n[e.bone] || 0) + 1; }); });"
                            " return {lig: Object.entries(n).sort((a, b) => b[1] - a[1]), cov: d.coverage, groups: d.groups.map(g => [g.k, g.he])}; }")
            lb = D["lig"][0][0] if D["lig"] else None
            say(lb is not None, f"D a bone with placed ligament ends: {lb} ({D['lig'][:3]})")
            if lb:
                pg.select_option("#att-b", lb); pg.wait_for_timeout(1500)
                on0 = pg.evaluate("() => document.getElementById('att-lig').checked")
                rows0 = pg.evaluate("() => document.querySelectorAll('#nm-att [data-att^=bl-lig] button').length")
                m0 = pg.evaluate("() => NMSKAttach.markers().filter(m => m.g === 'lig').length")
                tap("#nm-att .att-ligsw"); pg.wait_for_timeout(1200)
                rows1 = pg.evaluate("() => document.querySelectorAll('#nm-att [data-att^=bl-lig] button').length")
                m1 = pg.evaluate("() => NMSKAttach.markers().filter(m => m.g === 'lig').length")
                off = pg.evaluate("() => { const e = document.querySelector('#nm-att [data-att=off]'); return e && !e.hidden ? e.innerText : ''; }")
                say(on0 and rows0 > 0 and m0 > 0, f"D ligaments are on by default: switch={on0}, {rows0} ligament rows, {m0} ligament markers on {lb}")
                say(rows1 == 0 and m1 == 0 and "רצועות" in off, f"D a tap on 'Include ligaments' hides them and the window says so: rows {rows1}, markers {m1}, notice {off[:80]!r}")
                if shots:
                    pg.screenshot(path=str(shots / f"{src.name}_{w}x{h}_D_ligoff.png"))
                tap("#nm-att .att-ligsw"); pg.wait_for_timeout(1200)
                rows2 = pg.evaluate("() => document.querySelectorAll('#nm-att [data-att^=bl-lig] button').length")
                say(rows2 == rows0, f"D a second tap brings them back: {rows2} rows")
            # E. coverage line and greyed ends
            cov = pg.inner_text("#nm-att [data-att=cov]")
            want = [f"{he} {D['cov'][k]['structures']}" for k, he in D["groups"]] + [f"{D['cov']['ten']['both_placed']} עם שני הקצוות"]
            say(all(x in cov for x in want), f"E the coverage line carries the sidecar's numbers {want}: {cov[:160]!r}")
            grey = pg.evaluate("() => { const d = NMSKAttach.data(); const n = {}; d.items.forEach(it => it.ends.forEach(e => { if (e.bone && !Object.keys(e.pts || {}).length) n[e.bone] = (n[e.bone] || 0) + 1; })); "
                               "return Object.entries(n).sort((a, b) => b[1] - a[1])[0] || null; }")
            if grey:
                pg.select_option("#att-b", grey[0]); pg.wait_for_timeout(1200)
                ng = pg.evaluate("() => document.querySelectorAll('#nm-att .att-res button.att-grey').length")
                bn = pg.evaluate(AST)["bone_now"]
                say(ng > 0 and ng == bn["counts"]["grey"], f"E ends with no placed point are listed greyed on {grey[0]}: {ng} rows (the bone line counts {bn['counts']['grey']})")
            else:
                say(True, "E no end without a placed point that names a bone")
            # F. phone tap targets
            if phone:
                small = pg.evaluate(SMALL, "#nm-att .at-head button, #nm-att .att-bones button, #nm-att .att-bones select, #nm-att .att-ligsw, #nm-att .att-res button")
                say(not small, f"F phone: every control of the top block and the list rows is >= 40 px tall (too small: {small[:8]})")
            rr = pg.evaluate(RECT, "#nm-att")
            say(rr and not rr["hscroll"] and rr["l"] >= -1 and rr["r"] <= rr["vw"] + 1, f"F the panel lies inside the viewport, no horizontal page scroll: {rr and [round(rr[k]) for k in ('l', 't', 'r', 'b')]}")
            if shots:
                pg.screenshot(path=str(shots / f"{src.name}_{w}x{h}_F_panel.png"))
            errs = [e for e in Q.V.ERRS]
            say(not errs, f"G no page errors ({len(errs)}{': ' + errs[0][:160] if errs else ''})")
        finally:
            b.close(); srv.kill()
    print(("Q470_ACCESS_OK" if not bad else f"Q470_ACCESS_FAIL {bad}"), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
