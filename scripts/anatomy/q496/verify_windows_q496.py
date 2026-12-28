#!/usr/bin/env python3
"""Q496: every window collapses to a button and comes back unchanged, takes an opacity (floor 70 %) and remembers both; Esc closes the
window used last.

    python3 scripts/anatomy/q496/verify_windows_q496.py <page dir> [...] [--size 390x844] [--only k1,k2] [--shots DIR]

Sizes <= 960 wide open as a touch phone. Exit 1 when a cell fails (the build before the round has no window button: every cell fails there)."""
import argparse, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461")); sys.path.insert(0, str(REPO / "scripts/anatomy/q482")); sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import q461lib as L                        # noqa: E402
import verify_phone_sheets_q482 as P       # noqa: E402
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright            # noqa: E402

PAN = {p[0]: p[1] for p in P.PANELS}
CLICK = "() => document.getElementById('%s').click()"
# name, how to open it, the box
WINS = [("selection", PAN["selection"], "#ss-panel"), ("search", PAN["search"], "#q301-sheet"), ("muscles", PAN["muscles & nerves"], "#nm-mxa"),
        ("info", PAN["info"], "#q301-info"), ("attachments", PAN["attachments"], "#nm-att"), ("library", PAN["library"], "#nm-lib"), ("settings", PAN["settings"], "#q382-panel"),
        ("labels", CLICK % "t-labels", "#lab-panel"), ("legend", "() => { document.getElementById('t-labels').click(); setTimeout(() => document.getElementById('lab-legend-btn').click(), 700); }", "#lab-legend"),
        ("pose", PAN["pose"], "#pose-panel"), ("needle", PAN["needle"], "#needle-panel"), ("imaging", PAN["CT / MR"], "#img-root"), ("scan", PAN["scan"], "#us-root"),
        ("reference", PAN["reference"], "#ref-root"), ("measure", CLICK % "t-measure", "#ms-bar"), ("slices", CLICK % "t-slices", "#xsp-panel"), ("cut", CLICK % "t-cut", "#cut-panel")]
MODES = [("mode-inn", "inn", ".inn-side"), ("mode-us", "us", ".mm-side"), ("mode-inj", "inj", ".mc-pick"), ("mode-cmp", "cmp", ".mm-foot")]
SHOWN = """(s) => { const e = document.querySelector(s); if (!e) return false; const c = getComputedStyle(e), r = e.getBoundingClientRect();
  return c.display !== 'none' && c.visibility !== 'hidden' && r.width > 8 && r.height > 8 && r.top < innerHeight && r.bottom > 0 && r.left < innerWidth && r.right > 0; }"""
SNAP = """(s) => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return {r: [r.left, r.top, r.width, r.height].map(Math.round),
  sc: [e, ...e.querySelectorAll('*')].filter(n => n.scrollTop).map(n => n.scrollTop), n: e.querySelectorAll('button,input,select').length,
  v: [...e.querySelectorAll('input,select')].map(i => i.type + ':' + i.value + ':' + i.checked)}; }"""
SCROLL = """(s) => { const e = document.querySelector(s); for (const n of [e, ...e.querySelectorAll('*')]) if (n.scrollHeight > n.clientHeight + 40 && /auto|scroll/.test(getComputedStyle(n).overflowY)){ n.scrollTop = 30; return n.scrollTop; } return 0; }"""
HIT = """(s) => { const e = document.querySelector(s); if (!e) return 'no element'; const r = e.getBoundingClientRect(); if (r.width < 8) return 'not shown';
  const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return h && (h === e || e.contains(h)) ? '' : 'covered by ' + (h ? (h.id || h.className || h.tagName) : '-'); }"""
CHIP = """() => { const d = document.querySelector('#nm-dock .nm-chip'); if (!d) return null; const r = d.getBoundingClientRect(), x = innerWidth / 2, y = innerHeight / 2;
  const u = document.getElementById('q301-undo'), a = u && u.getBoundingClientRect(), ov = b => !!b && r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top;
  return {w: r.width, h: r.height, t: d.textContent, on: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, centre: r.left < x && r.right > x && r.top < y && r.bottom > y, undo: ov(a)}; }"""
CONTRAST = r"""([s, op]) => { const e = document.querySelector(s); const RX = /simulated|rule-based|convention|recalled|unverified|not a scan|not clinical|approximation|מדומה|מוסכמה|קירוב/i;
  const rgb = c => { const m = c.match(/[\d.]+/g).map(Number); return [m[0], m[1], m[2], m.length > 3 ? m[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const mix = (a, b, k) => [0, 1, 2].map(i => a[i] * k + b[i] * (1 - k));
  const bg = n => { const stack = []; for (; n && n.nodeType === 1; n = n.parentElement){ const c = rgb(getComputedStyle(n).backgroundColor); if (c[3] > 0){ stack.push(c); if (c[3] >= .99) break; } } let out = [255, 255, 255]; for (const c of stack.reverse()) out = mix(c, out, c[3]); return out; };
  let worst = 99, n = 0, what = '';
  for (const t of e.querySelectorAll('*')){ const own = [...t.childNodes].filter(c => c.nodeType === 3).map(c => c.textContent).join(' ').trim(); if (!own || !RX.test(own) || !t.getClientRects().length || getComputedStyle(t).visibility === 'hidden') continue;
    const fg = rgb(getComputedStyle(t).color), back = bg(t), f = mix(fg, back, fg[3]); n++;
    for (const B of [[232, 236, 239], [150, 100, 80], [0, 0, 0]]){ const a = lum(mix(f, B, op)), b = lum(mix(back, B, op)), c = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); if (c < worst){ worst = c; what = own.slice(0, 40) + ' <' + t.tagName + '.' + t.className + ' fg ' + getComputedStyle(t).color + ' bg ' + back.map(Math.round) + '>'; } } }
  return {n, worst: Math.round(worst * 100) / 100, what}; }"""
CLOSEALL = """() => { try { NMSKWin.reset(); } catch (e){} }"""


class Run:
    def __init__(self, tag): self.tag, self.n, self.bad = tag, 0, []
    def say(self, ok, what):
        self.n += 1
        if not ok: self.bad.append(what)
        print(("ok    " if ok else "FAIL  ") + f"[{self.tag}] {what}", flush=True)


def close_all(pg):
    pg.evaluate(P.CLOSE); pg.evaluate(CLOSEALL)
    pg.evaluate("""() => { const M = {'t-labels':'#lab-panel','t-needle':'#needle-panel','t-measure':'#ms-bar','t-slices':'#xsp-panel','t-cut':'#cut-panel','qg-pose':'#pose-panel'};
      for (const [i, k] of Object.entries(M)){ const e = document.querySelector(k); if (e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden') document.getElementById(i)?.click(); }
      for (const s of ['#lab-legend', '#img-root', '#us-root', '#ref-root']){ const e = document.querySelector(s); if (e && e.getClientRects().length) [...e.querySelectorAll('button')].find(b => b.textContent.trim() === '×')?.click(); }
      document.getElementById('nm-wq')?.querySelector('[data-a=discard]')?.click(); }""")
    pg.wait_for_timeout(700)


def one(R, pg, press, name, sel, shots=None):
    btn, ch = f"{sel} .nm-wc", "#nm-dock .nm-chip"
    if not pg.evaluate(SHOWN, sel):
        R.say(False, f"{name}: the window did not open"); return
    why = pg.evaluate(HIT, btn)
    R.say(why == "", f"{name}: a window button in reach {why}")
    if why:
        R.say(False, f"{name}: collapse to a button"); R.say(False, f"{name}: comes back the same"); R.say(False, f"{name}: opacity"); return
    press(btn); pg.wait_for_timeout(300)
    sc = pg.evaluate(SCROLL, sel); pg.wait_for_timeout(200)
    before = pg.evaluate(SNAP, sel)
    if shots: pg.screenshot(path=str(shots / f"{R.tag}_{name}_menu.png".replace(" ", "_").replace("/", "-")))
    press("#nm-wop .nm-wop-col"); pg.wait_for_timeout(900)
    c = pg.evaluate(CHIP)
    R.say(bool(c) and not pg.evaluate(SHOWN, sel) and c["on"] and not c["centre"] and not c["undo"] and c["h"] >= (43.5 if R.touch else 30), f"{name}: collapse to a button {c}")
    if shots: pg.screenshot(path=str(shots / f"{R.tag}_{name}_collapsed.png".replace(" ", "_").replace("/", "-")))
    if not c: return
    pg.wait_for_timeout(700)
    why = pg.evaluate(HIT, ch); R.say(why == "", f"{name}: the button stays in reach {why}")
    press(ch); pg.wait_for_timeout(1300)
    after = pg.evaluate(SNAP, sel) if pg.evaluate(SHOWN, sel) else None
    same = bool(after) and all(abs(a - b) <= 3 for a, b in zip(before["r"], after["r"])) and before["sc"] == after["sc"] and before["n"] == after["n"] and before["v"] == after["v"]
    R.say(same and not pg.evaluate(CHIP), f"{name}: comes back the same (scrolled {sc}) " + ("" if same else f"{before['r']} {before['sc']} {before['n']} -> {after and (after['r'], after['sc'], after['n'])}"))
    if not after: return
    press(btn); pg.wait_for_timeout(300)
    pg.evaluate("() => { const r = document.querySelector('#nm-wop input'); r.value = 10; r.dispatchEvent(new Event('input', {bubbles: true})); }")
    pg.wait_for_timeout(900)
    op = pg.evaluate("(s) => +getComputedStyle(document.querySelector(s)).opacity", sel)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    R.say(pg.evaluate("() => !document.getElementById('nm-wop')") and pg.evaluate(SHOWN, sel), f"{name}: Esc closes the window menu first, the window stays")
    k = pg.evaluate("(s) => document.querySelector(s + ' .nm-wc').dataset.k", sel)
    mem = pg.evaluate("(k) => (JSON.parse(localStorage.getItem('nmsk.q496.op') || '{}'))[k]", k)
    why = pg.evaluate(HIT, btn)
    R.say(abs(op - 0.7) < 0.01 and mem == 0.7 and why == "", f"{name}: opacity {op} (floor 0.7), remembered {mem}, still clickable {why}")
    cr = pg.evaluate(CONTRAST, [sel, 0.7])
    if cr["n"]: R.say(cr["worst"] >= 3.0, f"{name}: {cr['n']} honesty texts at the floor, worst contrast {cr['worst']} ({cr['what']})")
    pg.evaluate("(k) => NMSKWin.opacity(k, 1)", k)


def esc(R, pg):
    def st(): return [pg.evaluate(SHOWN, "#q382-panel"), pg.evaluate(SHOWN, "#lab-panel")]
    close_all(pg)
    pg.evaluate(PAN["settings"]); pg.wait_for_timeout(900); pg.evaluate(CLICK % "t-labels"); pg.wait_for_timeout(1500)
    a = st(); pg.keyboard.press("Escape"); pg.wait_for_timeout(900); b = st()
    for _ in range(8):                      # Q499: the window under it unfolds (q406) 0.8-1.2 s after the Esc on a loaded machine (probe q499/tools/probe_esc.py)
        if b != [False, False]: break
        pg.wait_for_timeout(300); b = st()
    pg.keyboard.press("Escape"); pg.wait_for_timeout(900); c = st()
    R.say(a[1] and b == [True, False] and c == [False, False], f"Esc closes the last window first [settings, labels]: {a} -> {b} -> {c}")
    close_all(pg)
    pg.evaluate(PAN["search"]); pg.wait_for_timeout(1000)
    f = pg.evaluate("() => { const i = document.querySelector('#q301-sheet input[type=search], #q301-sheet input[type=text]'); if (!i) return false; i.focus(); return true; }")
    pg.keyboard.type("del"); pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
    R.say(f and pg.evaluate(SHOWN, "#q301-sheet"), "Esc in a text field keeps its own meaning (the sheet stays)")
    close_all(pg)
    pg.evaluate(PAN["pose"]); pg.wait_for_timeout(1500)
    pg.evaluate("""() => { const s = [...document.querySelectorAll('#pose-panel input[type=range]')].find(x => x.getClientRects().length); s.value = +s.min + (s.max - s.min) * 0.75;
      s.dispatchEvent(new Event('input', {bubbles: true})); s.dispatchEvent(new Event('change', {bubbles: true})); s.blur(); }""")
    pg.wait_for_timeout(900); pg.keyboard.press("Escape"); pg.wait_for_timeout(700)
    q = pg.evaluate("() => !!document.getElementById('nm-wq')")
    R.say(q and pg.evaluate(SHOWN, "#pose-panel"), f"Esc on a changed window asks keep / discard (question {q})")
    pg.evaluate("() => document.querySelector('#nm-wq [data-a=discard]')?.click()"); pg.wait_for_timeout(700)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--size", default="390x844"); ap.add_argument("--only", default=""); ap.add_argument("--shots")
    a = ap.parse_args(); w, h = map(int, a.size.split("x")); only = [x for x in a.only.split(",") if x]
    shots = Path(a.shots) if a.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    tot, bad = 0, []
    with sync_playwright() as pl:
        for d0 in a.dirs:
            d = L.page_copy(Path(d0).resolve(), False); R = Run(("F" if "female" in d0 else "M") + f" {w}x{h}"); R.touch = w <= 960; errs = []
            if R.touch:
                srv, b, ctx, pg = L.open_phone(pl, d, w, h, errs); press = lambda s: pg.locator(s).first.tap(timeout=20000)
            else:
                srv, b, pg = Q.V.open_page(pl, d, w, h); pg.on("pageerror", lambda e: errs.append(str(e))); press = lambda s: pg.locator(s).first.click(timeout=20000)
            pg.wait_for_timeout(2000)
            pg.evaluate("() => { const t = document.getElementById('nmsk-tour'); if (t) t.remove(); }")
            for name, op, sel in WINS:
                if only and name not in only: continue
                try:
                    close_all(pg); pg.evaluate(op); pg.wait_for_timeout(3500 if name in ("imaging", "scan", "legend") else 1500)
                    one(R, pg, press, name, sel, shots)
                except Exception as e:
                    R.say(False, f"{name}: {str(e).splitlines()[0][:150]}")
            if not only or "esc" in only:
                try: esc(R, pg)
                except Exception as e: R.say(False, f"esc: {str(e).splitlines()[0][:150]}")
            if not only or "memory" in only:
                try:
                    close_all(pg); pg.evaluate(PAN["settings"]); pg.wait_for_timeout(1200)
                    press("#q382-panel .nm-wc"); pg.wait_for_timeout(300); press("#nm-wop .nm-wop-col"); pg.wait_for_timeout(800)
                    press("#q382-settings, #q382-gear, #qg-settings") if False else pg.evaluate("() => NMSKWin.opacity('labels', 0.8)")
                    kept = pg.evaluate("() => [localStorage.getItem('nmsk.q496.col'), localStorage.getItem('nmsk.q496.op')]")
                    R.say('settings' in (kept[0] or '') and '0.8' in (kept[1] or ''), f"memory: both are stored {kept}")
                    pg.evaluate("() => NMSKMove.restore()"); pg.wait_for_timeout(800)
                    R.say(pg.evaluate("() => !document.querySelector('.nm-col, .nm-tr, #nm-dock .nm-chip')"), "memory: Restore layout opens collapsed windows and resets opacity")
                except Exception as e: R.say(False, f"memory: {str(e).splitlines()[0][:150]}")
            if R.touch:
                for name, m, sel in MODES:
                    if only and name not in only: continue
                    try:
                        close_all(pg); pg.evaluate("(m) => { NMSKModes.show(); NMSKModes.hide(); NMSKModes.enter(m); }", m); pg.wait_for_timeout(5000)
                        one(R, pg, press, name, sel, shots)
                    except Exception as e:
                        R.say(False, f"{name}: {str(e).splitlines()[0][:150]}")
            R.say(not errs, f"no page errors {errs[:3]}")
            tot += R.n; bad += [R.tag + " " + x for x in R.bad]; b.close()
    print(f"Q496_WINDOWS_{'FAIL ' + str(len(bad)) if bad else 'OK'} of {tot} cells")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
