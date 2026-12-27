#!/usr/bin/env python3
"""Q492: the shell on a desktop (first-visit tour card, keyboard) and three phone leftovers of Q490.

    python3 scripts/anatomy/q492/verify_shell_q492.py <page dir> [<page dir> ...] [--size WxH ...] [--shots DIR]

Desktop sizes (default 1400x800, 1920x1080):
  tour    first visit: the tour card is drawn and inside the screen; with the selection box, Search or the cut box open, the card as drawn
          covers 0 px2 of that box (it lay on each of them)
  keys    "?" opens the keyboard sheet (inside the screen, >= 12 rows, the focus in it), Esc closes it; "/" opens Search with the caret in
          its field and the hover help of Search names the key
Phone sizes (default 390x844, 360x640, 844x390; touch):
  redo    Redo brought into view (scrollIntoView, as the keyboard does) is not under the pinned Undo and takes its own tap
  cut44   the cut box's buttons are >= 44 px high (where the step row -10 .. +10 stands in the sheet as it opens is printed as a note)
The limits (44 px, 0 px2) are the round's own acceptance limits (UI conventions). Exit 1 when anything fails; regen/r25 must fail."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461")); sys.path.insert(0, str(REPO / "scripts/anatomy/q490"))
import q461lib as L            # noqa: E402
import verify_shell_q490 as Q            # noqa: E402
from playwright.sync_api import sync_playwright            # noqa: E402

OV = Q.OV
TOUR = "(sel) => { " + OV + """ const t = document.getElementById('nmsk-tour'), p = document.querySelector(sel); const drawn = shown(t); const r = t ? t.getBoundingClientRect() : null;
  return {drawn: drawn, box: shown(p), ov: drawn && shown(p) ? Math.round(ov(r, p.getBoundingClientRect())) : 0, in: !drawn || (r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5), at: r ? [Math.round(r.left), Math.round(r.top)] : null}; }"""
KEYS = "() => { " + OV + """ const k = document.getElementById('nmsk-keys'); if (!shown(k)) return {open: false}; const b = k.querySelector('.nk-box').getBoundingClientRect();
  return {open: true, rows: k.querySelectorAll('tr').length, in: b.left >= 0 && b.top >= 0 && b.right <= innerWidth + 0.5 && b.bottom <= innerHeight + 0.5, focus: k.contains(document.activeElement)}; }"""
REDO = "() => { " + OV + """ const u = document.getElementById('q301-undo'), r = document.getElementById('q301-redo'); if (!shown(u) || !shown(r)) return null; r.scrollIntoView({inline: 'end', block: 'nearest'});
  const a = r.getBoundingClientRect(); return {ov: Math.round(ov(a, u.getBoundingClientRect())), reach: reach(r), on: a.left >= 0 && a.right <= innerWidth + 0.5, x: [Math.round(a.left), Math.round(a.right)], undo: Math.round(u.getBoundingClientRect().left)}; }"""
CUT44 = "() => { " + OV + """ const p = document.getElementById('cut-panel'); if (!shown(p)) return null; const pr = p.getBoundingClientRect(), s = document.getElementById('cut-steps').getBoundingClientRect();
  const bs = [...p.querySelectorAll('.cp-body button')].filter(shown); return {phone: p.classList.contains('cp-phone'), n: bs.length, small: bs.filter(e => e.getBoundingClientRect().height < 43.5).map(e => (e.id || e.textContent).trim().slice(0, 12) + ' ' + Math.round(e.getBoundingClientRect().height)).slice(0, 6),
    steps: [Math.round(s.top), Math.round(s.bottom)], sheet: [Math.round(pr.top), Math.round(Math.min(pr.bottom, innerHeight))]}; }"""


def run(pl, d, w, h, shots):
    R = Q.Run(d.name, w, h); errs = []
    phone = w < 900 or h < 500
    srv, b, ctx, pg = (L.open_phone if phone else Q.open_desktop)(pl, d, w, h, errs)
    ev = pg.evaluate

    def shot(name):
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_{name}.png"))
    try:
        if not phone:
            pg.wait_for_timeout(800)
            t = ev(TOUR, "#ss-panel"); shot("first")
            R.say(t["drawn"] and t["in"], f"tour: on the first visit the card is drawn and inside the screen ({t})")
            ev(Q.MARK, 3); pg.wait_for_timeout(2600); t = ev(TOUR, "#ss-panel"); shot("tour_selection")
            R.say(t["box"] and t["ov"] == 0 and t["in"], f"tour: with the selection box open the card covers 0 px2 of it ({t})")
            ev(Q.CLEAN); pg.wait_for_timeout(1600)
            t = ev(TOUR, "#ss-panel"); R.say(t["drawn"] and t["in"], f"tour: the box closed, the card is drawn again ({t})")
            ev("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(2600); t = ev(TOUR, "#q301-sheet"); shot("tour_search")
            R.say(t["box"] and t["ov"] == 0 and t["in"], f"tour: with Search open the card covers 0 px2 of it ({t})")
            ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(2600); t = ev(TOUR, "#cut-panel"); t2 = ev(TOUR, "#q301-sheet"); shot("tour_cut")
            R.say(t["box"] and t["ov"] == 0 and t2["ov"] == 0, f"tour: with Search and the cut box open the card covers 0 px2 of either ({t})")
            ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(800)
            ev("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(800)
            ev("() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) t.querySelector('.nt-x').click(); if (document.activeElement) document.activeElement.blur(); }"); pg.wait_for_timeout(400)
            # keys
            pg.keyboard.press("?"); pg.wait_for_timeout(400); k = ev(KEYS); shot("keys")
            R.say(k["open"] and k.get("rows", 0) >= 12 and k.get("in") and k.get("focus"), f"keys: '?' opens the keyboard sheet, inside the screen, >= 12 rows, the focus in it ({k})")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300); k = ev(KEYS)
            R.say(not k["open"], f"keys: Esc closes the sheet ({k})")
            pg.keyboard.press("/"); pg.wait_for_timeout(1500)
            s = ev("() => { " + OV + " const sh = document.getElementById('q301-sheet'), a = document.activeElement; return {sheet: shown(sh), field: !!a && a.tagName === 'INPUT' && !!sh && sh.contains(a), title: (document.getElementById('qg-mark').title || '').indexOf('( / )') >= 0}; }")
            pg.keyboard.type("delt"); pg.wait_for_timeout(900); shot("slash")
            v = ev("() => { const a = document.activeElement; return a && a.tagName === 'INPUT' ? a.value : null; }")
            R.say(s["sheet"] and s["field"] and v == "delt", f"keys: '/' opens Search with the caret in its field (typed 'delt' -> field holds {v!r}) ({s})")
            R.say(s["title"], "keys: the hover help of Search names the key ( / )")
            ev("() => { const a = document.activeElement; if (a && a.blur) a.blur(); document.getElementById('qg-mark').click(); }"); pg.wait_for_timeout(700)
        else:
            ev("() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) { const x = t.querySelector('.nt-x, .nt-skip'); if (x) x.click(); } }"); pg.wait_for_timeout(300)
            r = ev(REDO); pg.wait_for_timeout(250); r = ev(REDO); shot("redo")
            R.say(bool(r) and r["ov"] == 0 and r["on"], f"redo: brought into view it is not under the pinned Undo ({r})")
            ev("() => { document.getElementById('q301-bar').scrollLeft = 0; }")
            ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(1500); c = ev(CUT44); shot("cut")
            if c and c["phone"]:
                R.say(c["n"] >= 8 and not c["small"], f"cut44: the cut box's buttons are >= 44 px high ({c['n']} buttons, small: {c['small']})")
                # the sheet opens 188-270 px high on an upright phone (the figure keeps 60 % of the screen), so the step row is one scroll down there, before and after this round: reported, not judged
                print(f"note  [{d.name} {w}x{h}] cut box: step row at {c['steps']}, sheet {c['sheet']} ({'inside' if c['steps'][1] <= c['sheet'][1] + 1 else 'one scroll down'})", flush=True)
            else:
                print(f"note  [{d.name} {w}x{h}] the cut box is not a phone sheet here ({c})", flush=True)
            ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(600)
        R.say(not errs, f"0 page errors ({errs[:3]})")
    except Exception as e:      # noqa: BLE001
        R.say(False, "the run stopped: " + str(e)[:300])
    finally:
        b.close(); srv.terminate()
    return R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--size", action="append"); ap.add_argument("--shots")
    a = ap.parse_args(); sizes = a.size or ["1400x800", "1920x1080", "390x844", "360x640", "844x390"]
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    n = bad = 0
    with sync_playwright() as pl:
        for d in a.dirs:
            for s in sizes:
                w, h = map(int, s.split("x")); R = run(pl, Path(d), w, h, shots); n += R.n; bad += len(R.bad)
    print(f"Q492 shell: {n} cells, {bad} FAIL", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
