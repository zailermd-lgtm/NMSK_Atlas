#!/usr/bin/env python3
"""Q475: the MUSCLE INNERVATION mode's third layer, "Skin (cutaneous nerves)" -- browser check, one Base page, one size.

Owner, 2026-12-21 (translated): "Add to the innervation page also a tab of cutaneous peripheral innervation."

  A  reach: from the page bar, TWO real taps ("Muscles & nerves", then "Cutaneous nerves") land in the mode with Show = cutaneous nerves,
     the skin layer on, the muscles off; inside the mode the layer button is one tap and on the screen;
  B  painting (read from the selection controller's drawn colours, not a screenshot): every drawn colour is on a SKIN structure (no other
     layer repainted), every skin structure of the page is painted, the colours are the data's (dominant nerve / neutral when not
     resolved), and they differ from the dermatome colouring;
  C  data coverage: every skin region of the page has a nerve or an explicit "not resolved" entry (no silent gaps); every nerve named
     exists; the not-resolved regions are listed in the data's missing_regions;
  D  legend: >= 40 nerve rows, each with colour, name, root origin and a source label; a "not resolved" row;
  E  a real click on a painted skin region opens its card: the nerve, its origin and roots, the overlapping dermatome(s) read from the
     dermatome data, the "rule-based / our convention" badge;
  F  "Show nerve" on that card marks the nerve's own structure(s) on the model (a nerve of the repository data present on this page);
  G  search: an abbreviation (LFCN) and a name (sural) find the nerve first; choosing it paints its territory (marks = its skin regions);
  H  undo: Undo takes back the search pick (the card before it returns), and Undo / Redo of the layer switch (derm <-> cut) restore the
     layer and its colours;
  I  switching back to muscles and to dermatomes restores them (muscle colours, no skin colour; dermatome colours as before);
  J  phone: the layer buttons and the card's controls inside the viewport, no horizontal page scroll; no page errors.

  python3 scripts/anatomy/q475/verify_cutaneous_q475.py <page dir> [--size 1400x800]   -> Q475_CUTANEOUS_OK / Q475_CUTANEOUS_FAIL n
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "q321"))
sys.path.insert(0, str(HERE / "q453"))
import verify_quickcard_q321 as Q          # noqa: E402
import verify_innervation_clicks_q453 as K  # noqa: E402  (aim / set_view / click / exists)
from playwright.sync_api import sync_playwright  # noqa: E402

IST = "() => __innState()"
RECT = """(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
  return {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight,
          shown: !e.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 4 && r.height > 4,
          hscroll: document.documentElement.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1}; }"""
COLS = "() => NMSKSelectCtl.colourState().ids"
CATS = "() => { const s = __innState(); return s.cats; }"
CLICK_SPOTS = [("anterior_region_of_thigh", "r", "front"), ("hip_region", "l", "front"), ("anterior_region_of_leg", "r", "front"),
               ("deltoid_region", "l", "front"), ("dorsum_of_foot", "r", "front"), ("posterior_region_of_leg", "l", "back")]


def main():
    a = sys.argv[1:]
    src = Path(a[0]); w, h = 1400, 800
    if "--size" in a:
        w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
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
            pg.wait_for_function("() => window.__innState && __innState().loaded && window.NMSKMuscleAccess && NMSKMuscleAccess.avail()", timeout=90000)
            pg.wait_for_timeout(1200)
            ist = lambda: pg.evaluate(IST)          # noqa: E731

            def two_taps(k):
                inmode = pg.evaluate("() => NMSKModes.current() === 'inn'")
                ent = "#mxa-mb" if inmode else "#qg-muscles"
                pg.click(ent, timeout=8000); pg.wait_for_timeout(500)
                pg.click(f'#nm-mxa button[data-mx="{k}"]', timeout=8000); pg.wait_for_timeout(2600)

            # dermatomes first (two taps): their colours, for B and I
            two_taps("derm")
            s = ist()
            derm_cols = pg.evaluate(COLS)
            say(s["on"] and s["layer"] == "derm" and len(derm_cols) > 100, f"(setup) dermatome view: layer={s['layer']}, {len(derm_cols)} skin colours")
            # A. two taps from the bar (from inside the mode: the mode's own copy of the entry)
            two_taps("cut")
            s = ist(); c0 = pg.evaluate(CATS)
            say(s["on"] and s["layer"] == "cut" and c0["skin"] and not c0["muscle"], f"A 'Cutaneous nerves' in 2 taps (bar entry, choice): mode on={s['on']}, layer={s['layer']}, skin={c0['skin']}, muscles={c0['muscle']}")
            pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
            two_taps("cut")
            s = ist()
            say(s["on"] and s["layer"] == "cut", f"A ... and from outside the mode (the page bar's button): layer={s['layer']}")
            lb = pg.evaluate(RECT, ".inn-ctl [data-layer=cut]")
            say(bool(lb and lb["shown"] and lb["l"] >= -1 and lb["r"] <= lb["vw"] + 1), f"A inside the mode the layer button is one tap and on the screen: {lb and [round(lb[k]) for k in ('l', 't', 'r', 'b')]}")
            # B. painting
            CS = pg.evaluate("() => NMSKInnervation.cutState()")
            cols = pg.evaluate(COLS)
            skin_ids = sorted({i for r in CS["regions"].values() if r for i in r["ids"]})
            allskin = set(pg.evaluate("() => NMSKInnervation.data() && Object.keys(NMSKSelectCtl.colourState().ids).filter(i => /^zan_skin_/.test(i) || !!(NMSKInnervation.data().q516 && NMSKInnervation.data().q516.meshes[i]))"))   # Q516: the female perineum / vulva skin is painted too
            other = [i for i in cols if i not in set(skin_ids) or i not in allskin]
            say(not other and len(cols) == len(skin_ids), f"B every drawn colour is on a skin structure ({len(cols)} painted, {len(skin_ids)} skin structures; other layers repainted: {other[:5]})")
            want = {i: r["colour"].lower() for r in CS["regions"].values() if r for i in r["ids"]}
            wrong = [i for i in want if cols.get(i) != want[i]]
            say(not wrong, f"B the colours are the data's (dominant nerve, neutral when not resolved): {len(wrong)} differ {wrong[:4]}")
            diff = sum(1 for i in cols if derm_cols.get(i) != cols[i])
            say(diff >= len(cols) * 0.8, f"B painting changes the skin colours from the dermatome view: {diff}/{len(cols)} structures differ")
            # C. coverage
            gaps = [b0 for b0, r in CS["regions"].items() if not r or r["status"] not in ("single", "mixed", "not_resolved") or (r["status"] != "not_resolved" and r["dom"] not in CS["nerves"])]
            unknown = sorted({k for r in CS["regions"].values() if r for k in r["also"] if k not in CS["nerves"]})
            D = pg.evaluate("() => NMSKInnervation.data().q475")
            nr = sorted(b0 for b0, r in CS["regions"].items() if r and r["status"] == "not_resolved")
            listed = sorted(m["region"] for m in D["missing_regions"])
            say(not gaps and not unknown and len(CS["regions"]) >= 100, f"C every one of the page's {len(CS['regions'])} skin regions has a nerve or an explicit not-resolved entry (gaps {gaps[:5]}, unknown nerves {unknown})")
            say(nr == listed and all(CS["regions"][b0]["colour"].lower() == D["not_resolved_colour"].lower() for b0 in nr),
                f"C the {len(nr)} not-resolved regions are in missing_regions and painted neutral: {nr}")
            st_count = {k: sum(1 for r in CS["regions"].values() if r and r["status"] == k) for k in ("single", "mixed", "not_resolved")}
            print(f"  info regions by status {st_count}; nerves {len(CS['nerves'])}; recalled {D['coverage']['recalled_nerves']}", flush=True)
            # D. legend
            L = pg.evaluate("""() => Array.from(document.querySelectorAll('.inn-ctl .inn-cutc')).map(b => ({k: b.getAttribute('data-key'),
                 col: (b.querySelector('i') || {}).style ? b.querySelector('i').style.background : '', name: (b.querySelector('b') || {}).textContent || '',
                 org: ((b.querySelector('[data-inn=cut-origin]') || b.querySelector('.inn-cut-o') || {}).textContent || '').trim(),
                 src: ((b.querySelector('[data-inn=cut-src]') || {}).textContent || '').trim()}))""")
            rows = [x for x in L if x["k"] != "nr"]
            badrows = [x["k"] for x in rows if not (x["col"] and x["name"].strip() and x["org"] and x["src"])]
            nr_ok = any(x["k"] == "nr" for x in L) if D["missing_regions"] else not any(x["k"] == "nr" for x in L)   # Q516: per-vertex labels resolve every region: no such row
            say(len(rows) >= 40 and not badrows and nr_ok,
                f"D legend: {len(rows)} nerve rows each with colour + name + root origin + source label (incomplete: {badrows[:5]}), 'not resolved' row only if some region is: {nr_ok}")
            # E. a real click on a painted region
            pg.evaluate("() => __q334.cam({az: 0, el: 0})"); pg.wait_for_timeout(300)
            um = "zan_skin_umbilicus" if K.exists(pg, "zan_skin_umbilicus") else "zan_skin_umbilical_region_r"
            lbm = "zan_skin_lumbar_region_r" if K.exists(pg, "zan_skin_lumbar_region_r") else "zan_skin_lumbar_region"
            zu = pg.evaluate(f"() => (NMSKInnervation.frontOf('{um}') || [0, 0, 1e9])[2]"); zl = pg.evaluate(f"() => (NMSKInnervation.frontOf('{lbm}') || [0, 0, 1e9])[2]")
            front_az = 0.0 if zu < zl else 3.14159265
            pg.evaluate("() => NMSKSelectCtl.markIds([], true, true, true)"); pg.wait_for_timeout(300)
            hit = None
            for base, side, view in CLICK_SPOTS:
                sid = f"zan_skin_{base}_{side}"
                if not K.exists(pg, sid):
                    continue
                K.set_view(pg, front_az, view)
                x, y, u = K.aim(pg, sid, True)
                if x is None:
                    print(f"  info {sid}: no visible point ({u})", flush=True); continue
                K.click(pg, x, y); pg.wait_for_timeout(900)
                s = ist()
                if s["view"] and s["view"]["kind"] == "skin" and s["view"]["key"] == base:
                    hit = (base, side, sid); break
                print(f"  info click on {sid} gave view {s['view']}", flush=True)
            if say(hit is not None, f"E a real click on a painted skin region opens its card: {hit}"):
                base = hit[0]; r = CS["regions"][base]
                card = pg.evaluate("""() => { const p = document.querySelector('.inn-panel'); const q = s => { const e = p.querySelector(s); return e ? e.textContent.trim() : ''; };
                    return {nerve: q('[data-inn=cut-nerve]'), origin: q('[data-inn=cut-origin]'), roots: q('[data-inn=cut-roots]'), derm: q('[data-inn=cut-derm]'),
                            conv: !!p.querySelector('[data-inn=cut-conv]'), show: !!p.querySelector('[data-shownerve]')}; }""")
                dm = pg.evaluate(f"() => NMSKInnervation.data().q450.dermatomes.regions['{base}']")
                N = CS["nerves"].get(r["dom"]) if r["dom"] else None
                say(bool(N) and N["label"] in card["nerve"] and card["origin"] == N["origin"] and card["roots"] == N["roots"],
                    f"E card: nerve {card['nerve'][:60]!r} origin {card['origin'][:50]!r} roots {card['roots']!r} (data: {N and N['label']})")
                say(dm["dom"] in card["derm"] and all(l in card["derm"] for l in dm["spans"]) and card["conv"],
                    f"E card: overlapping dermatome(s) {dm['dom']} / {dm['spans']} shown ({card['derm'][:40]!r}); convention badge {card['conv']}")
                # F. Show nerve
                if card["show"] and N and CS["structures"].get(r["dom"]):
                    dis = pg.evaluate("() => document.querySelector('.inn-panel [data-shownerve]').disabled")
                    pg.click(".inn-panel [data-shownerve]", timeout=6000); pg.wait_for_timeout(1000)
                    mk = pg.evaluate("() => NMSKSelectCtl.state().marks")
                    nids = CS["structures"][r["dom"]]
                    s = ist()
                    say(not dis and mk and all(m in nids for m in mk) and s["cut"]["shown"] == r["dom"],
                        f"F 'Show nerve' marks the nerve's own structure(s) on the model: {mk[:4]} (of {nids[:4]}), card still {s['view']}")
                else:
                    say(False, f"F no 'Show nerve' for {r['dom']} on the clicked region {base}")
            K.set_view(pg, front_az, "front")
            pick_before = ist()["pick"]
            # G. search
            for qq, key in (("LFCN", "lfcn"), ("sural", "sural")):
                pg.fill(".inn-side .inn-q", qq); pg.wait_for_timeout(700)
                first = pg.evaluate("() => { const b = document.querySelector('.inn-side .inn-resbox button[data-res]'); return b ? b.getAttribute('data-res') : null; }")
                say(first == "c:" + key, f"G search {qq!r}: first result {first} (want c:{key})")
            pg.fill(".inn-side .inn-q", "LFCN"); pg.wait_for_timeout(700)
            pg.click(".inn-side .inn-resbox button[data-res]", timeout=6000); pg.wait_for_timeout(1200)
            s = ist(); mk = pg.evaluate("() => NMSKSelectCtl.state().marks")
            terr = sorted(i for b0, r in CS["regions"].items() if r and (r["dom"] == "lfcn" or "lfcn" in r["also"]) for i in r["ids"])
            say(s["pick"] and s["pick"]["kind"] == "cut" and s["pick"]["key"] == "lfcn" and sorted(mk) == terr and len(terr) > 0,
                f"G choosing it paints its territory: pick {s['pick']}, {len(mk)} marked = its {len(terr)} skin structures: {sorted(mk) == terr}")
            pg.fill(".inn-side .inn-q", ""); pg.wait_for_timeout(300)
            # H. undo
            pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(300)
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1300)
            s = ist()
            say((s["pick"] or {}).get("key") == (pick_before or {}).get("key") and (s["pick"] or {}).get("kind") == (pick_before or {}).get("kind"),
                f"H Undo takes back the search pick: now {s['pick']} (before it: {pick_before})")
            pg.click(".inn-ctl [data-layer=derm]", timeout=6000); pg.wait_for_timeout(1500)
            pg.click(".inn-ctl [data-layer=cut]", timeout=6000); pg.wait_for_timeout(1500)
            pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(300)
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1500)
            s = ist(); cu = pg.evaluate(COLS)
            say(s["layer"] == "derm" and cu == derm_cols, f"H Undo of the layer switch: layer={s['layer']}, dermatome colours back={cu == derm_cols}")
            pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(1500)
            s = ist(); cr = pg.evaluate(COLS)
            say(s["layer"] == "cut" and cr == want, f"H Redo: layer={s['layer']}, cutaneous colours back={cr == want}")
            # I. back to muscles, then dermatomes
            pg.click(".inn-ctl [data-layer=myo]", timeout=6000); pg.wait_for_timeout(1500)
            s = ist(); cm = pg.evaluate(COLS); c1 = pg.evaluate(CATS)
            skinc = [i for i in cm if i.startswith("zan_skin_")]
            say(s["layer"] == "myo" and len(cm) > 50 and not skinc and c1["muscle"] and not c1["skin"],
                f"I back to muscles: layer={s['layer']}, {len(cm)} muscle colours, skin colours {len(skinc)}, muscles={c1['muscle']}, skin={c1['skin']}")
            pg.click(".inn-ctl [data-layer=derm]", timeout=6000); pg.wait_for_timeout(1500)
            s = ist(); cd = pg.evaluate(COLS)
            say(s["layer"] == "derm" and cd == derm_cols, f"I back to dermatomes: layer={s['layer']}, same colours as before={cd == derm_cols}")
            # J. phone / layout, errors
            pg.click(".inn-ctl [data-layer=cut]", timeout=6000); pg.wait_for_timeout(1300)
            rr = pg.evaluate(RECT, ".inn-ctl [data-layer=cut]"); lg = pg.evaluate(RECT, ".inn-ctl .inn-cutl")
            say(bool(rr and rr["shown"] and not rr["hscroll"] and lg and lg["l"] >= -1 and lg["r"] <= lg["vw"] + 1),
                f"J the layer button and the legend inside the viewport, no horizontal page scroll: {rr and [round(rr[k]) for k in ('l', 'r')]} legend {lg and [round(lg[k]) for k in ('l', 'r')]}")
            if phone:
                small = pg.evaluate("() => Array.from(document.querySelectorAll('.inn-ctl .inn-cutc')).filter(b => { const r = b.getBoundingClientRect(); return r.height > 2 && r.height < 40; }).length")
                say(small == 0, f"J phone: legend rows >= 40 px tall ({small} smaller)")
            errs = [e for e in Q.V.ERRS]
            say(not errs, f"J no page errors ({len(errs)}{': ' + errs[0][:160] if errs else ''})")
        finally:
            b.close(); srv.kill()
    print(("Q475_CUTANEOUS_OK" if not bad else f"Q475_CUTANEOUS_FAIL {bad}"), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
