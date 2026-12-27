#!/usr/bin/env python3
"""Q490: the shell's everyday controls are in reach and cover nothing, desktop and phone.

    python3 scripts/anatomy/q490/verify_shell_q490.py <page dir> [<page dir> ...] [--size WxH ...] [--shots DIR]

Per page and size (default 1400x800, 390x844, 360x640, 844x390; the last three with touch):
  toast   the short message of Undo / Redo / Reset is inside the screen; on a phone held upright it is centred (it began at the middle and
          ran to the right edge). On a wide screen and a phone held sideways the layout's guard places it beside the figure, so "centred" is
          not asked there
  cut     the cut box's move handle and its dots cover 0 px2 of the box's title and of the plane's read-out, and stand inside the box
  hint    the "what can I do now" line covers 0 px2 of the open cut box (a phone held sideways: it lay on it, text on text)
  undo    (phone) Undo is on the screen, uncovered and >= 44 px wherever the one-row bar is scrolled (start, middle, end); a real tap on it takes
          the last step back
  acts    (phone upright) with structures selected, Show only / Hide / Fade are inside the sheet as it opens, uncovered, >= 44 px, and still
          there when the sheet is scrolled to its end
  strip   (phone upright) something hidden + the selection sheet + the measure bar open: the "hidden / Show all" strip covers 0 px2 of the
          measure bar, every button of the bar that is on the screen takes its own tap, and "Show all" takes its own
  size    (phone) touch targets >= 44 px: the x of a selected-name chip, the tick of a Search row, the measure bar's buttons, the cut box's fold
The limits (44 px, 3 px off centre) are the round's own acceptance limits (UI conventions). Exit 1 when anything fails; the build before the
round (regen/r24) must fail."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461"))
import q461lib as L            # noqa: E402
from playwright.sync_api import sync_playwright            # noqa: E402

V = L.V
OV = """const ov = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
const shown = e => !!e && !e.hidden && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
const reach = e => { const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!h && (h === e || e.contains(h)); };
const txt = e => { const o = []; if (!e) return o; const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { if (!n.nodeValue.trim()) continue; const g = document.createRange(); g.selectNodeContents(n); for (const r of g.getClientRects()) o.push(r); } return o; };"""
TOAST = "() => { " + OV + """ const m = document.getElementById('hist-msg'); if (!shown(m)) return null; const r = m.getBoundingClientRect();
  const sheets = ['cut-panel', 'ss-panel'].map(i => document.getElementById(i)).filter(shown);
  return {off: Math.round(Math.abs((r.left + r.right) / 2 - innerWidth / 2)), in: r.left >= 0 && r.right <= innerWidth + 0.5 && r.top >= 0 && r.bottom <= innerHeight, sheet: Math.round(sheets.reduce((a, s) => a + ov(r, s.getBoundingClientRect()), 0)), txt: m.textContent}; }"""
CUT = "() => { " + OV + """ const p = document.getElementById('cut-panel'); if (!shown(p)) return null; const hs = [document.getElementById('nm-g-cut'), document.getElementById('nm-d-cut')].filter(shown);
  const t = txt(p.querySelector('.cp-head b')).concat(txt(document.getElementById('cut-state'))), b = p.getBoundingClientRect(); let a = 0; hs.forEach(h => t.forEach(q => { a += ov(h.getBoundingClientRect(), q); }));
  const f = document.getElementById('cut-min'), fr = f ? f.getBoundingClientRect() : null;
  return {n: hs.length, texts: t.length, ov: Math.round(a), inside: hs.every(h => { const r = h.getBoundingClientRect(); return r.left >= b.left - 1 && r.top >= b.top - 1 && r.right <= b.right + 1 && r.bottom <= b.bottom + 1; }), phone: p.classList.contains('cp-phone'), fold: fr ? [Math.round(fr.width), Math.round(fr.height)] : null}; }"""
UNDO = "(k) => { " + OV + """ const bar = document.getElementById('q301-bar'), u = document.getElementById('q301-undo'); if (!bar || !shown(u)) return null; const mx = bar.scrollWidth - bar.clientWidth;
  bar.scrollLeft = Math.round(mx * k); const r = u.getBoundingClientRect();
  return {x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), on: r.left >= 0 && r.right <= innerWidth + 0.5 && r.top >= 0, reach: reach(u), max: mx, cx: r.left + r.width / 2, cy: r.top + r.height / 2}; }"""
ACTS = "(end) => { " + OV + """ const p = document.getElementById('ss-panel'), body = document.getElementById('ssp-body'); if (!shown(p)) return null; if (end) body.scrollTop = body.scrollHeight;
  const pr = p.getBoundingClientRect(); return ['only', 'hide', 'fade'].map(a => { const e = p.querySelector('.ssp-main [data-a="' + a + '"]'); if (!shown(e)) return a + ': not shown'; const r = e.getBoundingClientRect();
    if (r.top < pr.top - 1 || r.bottom > Math.min(pr.bottom, innerHeight) + 1) return a + ': outside the sheet as it stands (' + Math.round(r.top) + '..' + Math.round(r.bottom) + ', sheet ' + Math.round(pr.top) + '..' + Math.round(pr.bottom) + ')';
    if (!reach(e)) return a + ': covered'; if (r.height < 43.5 || r.width < 43.5) return a + ': ' + Math.round(r.width) + 'x' + Math.round(r.height) + ' px'; return null; }).filter(Boolean); }"""
STRIP = "() => { " + OV + """ const s = document.getElementById('sa-bar'), m = document.getElementById('ms-bar'); if (!shown(s) || !shown(m)) return {missing: (shown(s) ? '' : 'strip ') + (shown(m) ? '' : 'measure bar')};
  let a = 0; const mr = m.getBoundingClientRect(); [...s.children].filter(shown).forEach(c => { a += ov(c.getBoundingClientRect(), mr); });
  const bs = [...m.querySelectorAll('.ms-row > button')].filter(shown).filter(e => { const r = e.getBoundingClientRect(), x = r.left + r.width / 2; return x > mr.left && x < mr.right; });
  const all = document.getElementById('sa-all');
  return {ov: Math.round(a), covered: bs.filter(e => { const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !h || !m.contains(h); }).map(e => (e.id || e.textContent).trim().slice(0, 14)), n: bs.length, small: bs.filter(e => e.getBoundingClientRect().height < 43.5).map(e => (e.id || e.textContent).trim().slice(0, 14) + ' ' + Math.round(e.getBoundingClientRect().height)),
    all: shown(all) && reach(all)}; }"""
SIZES = "(sel) => { " + OV + """ return [...document.querySelectorAll(sel)].filter(shown).slice(0, 6).map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }); }"""
MARK = "(n) => { const C = NMSKSelectCtl; C.markIds(C.othersIds().filter(i => /deltoid|biceps|pectoralis/i.test(i)).slice(0, n), true, true); }"
CLEAN = "() => { try { NMSKSelectCtl.clear(); } catch (e){} try { NMSKSelectCtl.closePanel(); } catch (e){} try { NMSKGroups.close(); } catch (e){} }"


class Run:
    def __init__(self, tag, w, h):
        self.tag, self.w, self.h, self.bad, self.n = tag, w, h, [], 0

    def say(self, ok, what):
        self.n += 1
        if not ok:
            self.bad.append(what)
        print(("ok    " if ok else "FAIL  ") + f"[{self.tag} {self.w}x{self.h}] {what}", flush=True)


def open_desktop(pl, d, w, h, errs):
    srv, port = V.serve(d)
    b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append("page error: " + str(e))); pg.route("**/*", V.route)
    pg.goto(f"http://127.0.0.1:{port}/{sorted(d.glob('atlas_viewer*.html'))[0].name}", wait_until="load", timeout=120000)
    pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
    pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(3000)
    pg.wait_for_function("window.NMSKQuick && window.NMSKHistory && NMSKHistory.active() && window.NMSKQ305 && NMSKQ305.ready()", timeout=120000)
    pg.wait_for_timeout(2000)
    return srv, b, ctx, pg


def run(pl, d, w, h, shots):
    R = Run(d.name, w, h); errs = []
    phone, upright = (w < 900 or h < 500), w <= 560
    srv, b, ctx, pg = (L.open_phone if phone else open_desktop)(pl, d, w, h, errs)
    ev = pg.evaluate

    def shot(name):
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_{name}.png"))
    try:
        ev("() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) { const x = t.querySelector('.nt-x, .nt-skip'); if (x) x.click(); } }"); pg.wait_for_timeout(300)
        # toast
        ev("() => { NMSKHistory.redo(); }"); pg.wait_for_timeout(250)
        t = ev(TOAST); shot("toast")
        # a wide screen and a phone held sideways: the layout's guard places the message beside the figure, so only "inside the screen" is asked there
        R.say(bool(t) and (t["off"] <= 3 or not upright) and t["in"], f"toast: the message is inside the screen" + (" and centred" if upright else "") + f" ({t})")
        pg.wait_for_timeout(2300)
        # cut box
        ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(1500)
        c = ev(CUT); shot("cut")
        R.say(bool(c) and c["n"] == 2 and c["texts"] >= 2 and c["ov"] == 0 and c["inside"], f"cut: the handle and the dots cover 0 px2 of the title and the read-out, inside the box ({c})")
        hn = ev("() => { " + OV + " const e = document.getElementById('nmsk-hint'), p = document.getElementById('cut-panel'); return shown(e) && shown(p) ? Math.round(ov(e.getBoundingClientRect(), p.getBoundingClientRect())) : 0; }")
        R.say(hn == 0, f"hint: the 'what can I do now' line covers {hn} px2 of the open cut box")
        if phone and c and c["phone"]:
            R.say(c["fold"] and min(c["fold"]) >= 44, f"size: the cut box's fold button is >= 44 px ({c['fold']})")
        ev("() => document.getElementById('t-cut').click()"); pg.wait_for_timeout(900)
        if phone:
            # Undo in the one-row bar
            for k, name in ((0, "start"), (0.5, "middle"), (1, "end")):
                u = ev(UNDO, k); pg.wait_for_timeout(200)
                if k == 0:
                    shot("bar")
                R.say(bool(u) and u["on"] and u["reach"] and u["w"] >= 44 and u["h"] >= 44, f"undo: on the screen, uncovered, >= 44 px with the bar scrolled to its {name} ({u})")
            ev("() => { document.getElementById('q301-bar').scrollLeft = 0; }")
            ev(MARK, 1); pg.wait_for_timeout(900); ev("() => NMSKHistory.commit()")
            i0, m0 = ev("() => NMSKHistory.state().idx"), ev("() => NMSKSelectCtl.state ? (NMSKSelectCtl.state().marks || []).length : null")
            u = ev(UNDO, 0)
            if u and u["on"]:
                pg.touchscreen.tap(u["cx"], u["cy"]); pg.wait_for_timeout(900)
            i1 = ev("() => NMSKHistory.state().idx")
            R.say(i1 == i0 - 1, f"undo: a real tap on it takes the last step back (history step {i0} -> {i1})")
            ev(CLEAN); pg.wait_for_timeout(500)
            # Search row ticks
            ev("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(1200)
            s = ev(SIZES, ".ss-mk"); R.say(len(s) > 0 and all(min(x) >= 44 for x in s), f"size: the ticks of the Search rows are >= 44 px ({s[:3]})")
            ev(CLEAN); pg.wait_for_timeout(500)
            ev(MARK, 3); pg.wait_for_timeout(1500)
            s = ev(SIZES, "#ss-panel .ss-chip button"); R.say(len(s) > 0 and all(min(x) >= 44 for x in s), f"size: the x of a selected-name chip is >= 44 px ({s[:3]})")
            if upright:
                a = ev(ACTS, False); shot("selection")
                R.say(a == [], f"acts: Show only / Hide / Fade are in the selection sheet as it opens, uncovered, >= 44 px ({a})")
                a = ev(ACTS, True); pg.wait_for_timeout(200); a = ev(ACTS, True)
                R.say(a == [], f"acts: and still there with the sheet scrolled to its end ({a})")
                ev("() => { document.getElementById('ssp-body').scrollTop = 0; }")
                ev("() => document.querySelector('#ss-panel .ssp-main [data-a=\"hide\"]').click()"); pg.wait_for_timeout(900)
                ev("() => document.getElementById('t-measure').click()"); pg.wait_for_timeout(2200)
                st = ev(STRIP); shot("strip")
                ok = bool(st) and "missing" not in st
                R.say(ok and st["ov"] == 0 and not st["covered"] and st["n"] >= 3 and st["all"], f"strip: 0 px2 of the measure bar under the 'hidden' strip, every button of the bar and 'Show all' take their own tap ({st})")
                R.say(ok and not st["small"], f"size: the measure bar's buttons are >= 44 px high ({st.get('small') if ok else st})")
                ev("() => document.getElementById('t-measure').click()"); pg.wait_for_timeout(500)
                ev("() => { try { document.getElementById('sa-all').click(); } catch (e){} }"); pg.wait_for_timeout(500)
            ev(CLEAN); pg.wait_for_timeout(300)
        R.say(not errs, f"0 page errors ({errs[:3]})")
    except Exception as e:      # noqa: BLE001
        R.say(False, "the run stopped: " + str(e)[:300])
    finally:
        b.close(); srv.terminate()
    return R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--size", action="append"); ap.add_argument("--shots")
    a = ap.parse_args(); sizes = a.size or ["1400x800", "390x844", "360x640", "844x390"]
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    n = bad = 0
    with sync_playwright() as pl:
        for d in a.dirs:
            for s in sizes:
                w, h = map(int, s.split("x")); R = run(pl, Path(d), w, h, shots); n += R.n; bad += len(R.bad)
    print(f"Q490 shell: {n} cells, {bad} FAIL", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
