"""Q461 step 1: phone diagnosis. Screenshots + a JSON audit (panels, canvas, tap targets, horizontal scroll) in several states.

  python3 scripts/anatomy/q461/diagnose_phone_q461.py <page dir> <out dir> [--size 390x844] [--raw]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import q461lib as L                     # noqa: E402
from playwright.sync_api import sync_playwright


def main():
    a = sys.argv[1:]; src = Path(a[0]); out = Path(a[1]); out.mkdir(parents=True, exist_ok=True)
    w, h = 390, 844
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    tag = f"{src.name}_{w}x{h}" + ("_raw" if "--raw" in a else "")
    errs, rep = [], {}
    with sync_playwright() as pl:
        srv, b, ctx, pg = L.open_phone(pl, L.page_copy(src, "--raw" not in a), w, h, errs)
        try:
            def snap(name):
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(out / f"{tag}_{name}.png"))
                taps = pg.evaluate(L.TAPS); pan = pg.evaluate(L.PANELS)
                small = [t for t in taps if min(t["w"], t["h"]) < 40]
                rep[name] = {"panels": pan, "n_taps": len(taps), "small40": len(small), "small44": len([t for t in taps if min(t["w"], t["h"]) < 44]),
                             "unreach": [t for t in taps if not t["reach"]][:15], "small": small[:40],
                             "tiny_text": len([t for t in taps if t["fs"] < 12])}
                print(f"{name}: taps {len(taps)} <40px {len(small)} unreachable {len([t for t in taps if not t['reach']])} hscroll {pan['hscroll']} canvas {pan['canvas']}", flush=True)

            snap("01_default")
            ids = pg.evaluate("() => NMSKSelectCtl.othersIds().filter(i => /biceps_brachii|deltoid/i.test(i)).slice(0, 1)")
            pg.evaluate("(ids) => { NMSKSelectCtl.markIds(ids, true, true); NMSKHistory.commit(); }", ids)
            snap("02_selected")
            pg.evaluate("() => { const e = document.getElementById('qg-mark'); if (e) e.click(); }")
            snap("03_search")
            f = pg.evaluate("() => { const i = document.querySelector('#q301-sheet input[type=search], #q301-sheet input[type=text], #q301-sheet input'); if (!i) return null; i.focus(); const r = i.getBoundingClientRect(); return [r.left, r.top, r.width, r.height, i.id]; }")
            rep["search_input"] = f
            if f:
                pg.keyboard.type("bicep"); snap("04_search_typed")
            pg.evaluate("() => { NMSKGroups.close(); }")
            pg.evaluate("(ids) => { NMSKQuick.close(); }", ids)
            pg.evaluate("() => { const C = NMSKSelectCtl; const x = C.othersIds().filter(i => /deltoid|biceps|pectoralis/i.test(i)).slice(0, 3); C.markIds(x, true, true); NMSKHistory.commit(); }")
            snap("05_selection_box")
            # name card through a tap in the figure's middle
            cv = pg.evaluate("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.35]; }")
            pg.touchscreen.tap(cv[0], cv[1]); snap("06_name_card")
            pg.evaluate("() => NMSKInfo.open()"); snap("07_info")
            pg.evaluate("() => NMSKInfo.close()")
            pg.evaluate("() => { try { NMSKInnervation.toggle(true); } catch (e) {} }"); snap("08_innervation")
            pg.evaluate("() => { try { NMSKInnervation.toggle(false); } catch (e) {} }")
            pg.evaluate("() => { try { NMSKAttach.open(); } catch (e) {} }"); snap("09_attachments")
            pg.evaluate("() => { try { NMSKAttach.close(); } catch (e) {} }")
            pg.evaluate("() => { try { NMSKLibrary.open(); } catch (e) {} }"); snap("10_library")
            pg.evaluate("() => { try { NMSKLibrary.close(); } catch (e) {} }")
            pg.evaluate("() => { try { NMSKLayout.open(); } catch (e) {} }"); snap("11_settings")
        finally:
            b.close(); srv.terminate()
    rep["errors"] = errs
    (out / f"{tag}.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("DIAG_DONE", tag, "errors", len(errs))


if __name__ == "__main__":
    main()
