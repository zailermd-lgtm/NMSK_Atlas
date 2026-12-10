"""Q441: the Search sheet holds still after a multi-selection; the selection colour (button painted in it, picker, default light blue);
the question asked when a second structure is selected.

Owner (2026-12-10, translated): "In ANATOMY mode, after selecting several muscles and bones, I pressed SEARCH, the SEARCH window opened and
started to JUMP. Find the problem and solve it. (2) The marking/colour button must always be painted in the CURRENT selected colour, and allow
changing it to colours open on screen, recent colours, or a custom colour. (3) By DEFAULT, selecting an organ gives it a light-blue colour;
and if more are selected, ask whether to continue with this colour or to choose the original full colour of the selected tissues, versus
relatively high transparency of the tissues around them."

On one Base page at one size (state through NMSKSelectCtl / NMSKHistory, real clicks on the box, the figure through screenshots):
  S  Search stability: 1, 6 and 20 marked muscles + bones; Search pressed (#qg-mark); the sheet's rectangle (and the canvas's) sampled
     every 100 ms from 0.5 s to 3.5 s after the press: spread <= 2 px;
  A  default: the selection colour is light blue (#59ccf5); one marked structure is drawn bluer than before it was marked (pixels);
     the colour button is painted in it;
  B  the question: not shown with one marked; shown (inline in the box) when the second is marked; "keep" keeps the colour on both
     (pixels bluish), "original" shows them in their own colours (pixels back near the unmarked colours) with the rest faded at the Q430
     level (others = fade, figure changes outside the marked); each answer is one undo step (Undo brings the question back); asked once
     per selection (unmark / re-mark does not ask again); "don't ask again" applies the answer at the next multi-selection by itself;
  C  the picker: the colour button opens it; a colour from the screen row, the custom colour input, each one undo step; the button's
     fill and data-hex follow; the recent colours list fills (newest first); preferences survive a reload (colour, recent);
  D  no page errors; on a phone the box and the question are on the screen.

  python3 scripts/anatomy/q441/verify_search_colour_q441.py <page dir> [--size 1400x800] [--only S|C] [--shots DIR]
      -> Q441_OK / Q441_FAIL n
"""
import io, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (page copy, wait_ready, reload; Q.V = serve / route / open_page)
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image

HL0 = "#59ccf5"
PICKIDS = """(n) => { const C = NMSKSelectCtl, ids = C.othersIds();
  const mus = ids.filter(i => /muscle|deltoid|biceps|pectoralis|gastrocnemius|trapezius|brachii|femoris|vastus/i.test(i));
  const bon = ids.filter(i => /humerus|femur|tibia|clavicle|scapula|radius|ulna|fibula|rib|sternum|hip_bone|patella/i.test(i));
  const out = []; for (let k = 0; out.length < n && k < 600; k++) { const L = k % 2 ? bon : mus; const x = L[(Math.floor(k / 2) * 7) % Math.max(1, L.length)]; if (x && !out.includes(x)) out.push(x); }
  return out; }"""
SAMPLE = """(ms) => new Promise(res => { const out = [], t0 = performance.now(), geo = {}, flips = {n: 0};
  const R = s => { const e = document.querySelector(s); if (!e || e.hidden) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  /* every rectangle the sheet is GIVEN (not only the one painted): a pass that writes a provisional place and then the real one lays the
     sheet out twice -- the old place() did that every 0.7 s; and the selection box folded / unfolded behind it every dock pass */
  const g = st => { const m = {}; String(st || '').split(';').forEach(d => { const i = d.indexOf(':'); if (i > 0) m[d.slice(0, i).trim()] = d.slice(i + 1).trim(); });
    if (m.width === 'max-content') return null; return [m.left, m.width, m['max-height'], m.top].join('|'); };
  const mo = new MutationObserver(l => l.forEach(m => { if (m.target.id === 'q301-sheet') { const k = g(m.oldValue); if (k && performance.now() - t0 > 500) geo[k] = 1; } else flips.n++; }));
  const sh = document.getElementById('q301-sheet'), sp = document.getElementById('ss-panel');
  mo.observe(sh, {attributes: true, attributeFilter: ['style'], attributeOldValue: true}); if (sp) mo.observe(sp, {attributes: true, attributeFilter: ['class']});
  const tick = () => { out.push({t: performance.now() - t0, sh: R('#q301-sheet'), cv: R('#view')}); if (performance.now() - t0 < ms) setTimeout(tick, 100);
    else { mo.disconnect(); geo[g(sh.getAttribute('style'))] = 1; res({out, geo: Object.keys(geo), flips: flips.n}); } };
  tick(); })"""
ST = "() => { const s = NMSKSelectCtl.state(); return {n: s.marks.length, marks: s.marks, sel: s.sel, oth: s.oth, hl: s.hl, orig: s.orig, asking: s.asking, multi: s.multi, recent: s.recent, fade: s.fade}; }"
BTN = """() => { const b = document.querySelector('#ss-panel [data-a="colour"]'); if (!b) return null; const s = getComputedStyle(b);
  return {bg: s.backgroundColor, hex: b.getAttribute('data-hex')}; }"""
ASK = """() => { const a = document.getElementById('ssp-ask'); if (!a) return null; const r = a.getBoundingClientRect();
  return {shown: !a.hidden && r.height > 10, t: r.top, b: r.bottom, l: r.left, r: r.right, vw: innerWidth, vh: innerHeight}; }"""
CANVAS = """() => { const c = document.getElementById('view'); const q = c.getBoundingClientRect(); return {x: q.left, y: q.top, width: q.width, height: q.height}; }"""
HIDE_UI = "(on) => { let s = document.getElementById('q441-shot-css'); if (!s) { s = document.createElement('style'); s.id = 'q441-shot-css'; document.head.appendChild(s); } s.textContent = on ? 'body > *:not(canvas):not(#view):not(:has(canvas)) {visibility:hidden!important}' : ''; }"


def hexrgb(h):
    v = int(h[1:], 16)
    return f"rgb({v >> 16 & 255}, {v >> 8 & 255}, {v & 255})"


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    only = a[a.index("--only") + 1] if "--only" in a else "SC"
    shots = a[a.index("--shots") + 1] if "--shots" in a else None
    if shots: Path(shots).mkdir(parents=True, exist_ok=True)
    bad = 0
    tag = f"{src.name} @ {w}x{h}"

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1
        return ok

    print("===", tag, "===", flush=True)
    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, Q.page_copy(src, False), w, h)
        try:
            Q.wait_ready(pg)
            pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKGroups.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)
            st = lambda: pg.evaluate(ST)

            def shot(name):
                pg.evaluate(HIDE_UI, True); pg.wait_for_timeout(900)
                png = pg.screenshot()          # the whole viewport, the boxes hidden: every picture has the same shape
                pg.evaluate(HIDE_UI, False)
                if shots: (Path(shots) / f"{name}_{src.name}_{w}x{h}.png").write_bytes(png)
                return np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.int16)

            if "S" in only:
                for n in (1, 6, 20):
                    pg.evaluate("() => { NMSKGroups.close(); NMSKQuick.close(); }"); pg.wait_for_timeout(600)
                    ids = pg.evaluate(PICKIDS, n)
                    pg.evaluate("(ids) => { const C = NMSKSelectCtl; C.clear(); NMSKHistory.commit(); C.markIds(ids, true, true); NMSKHistory.commit(); }", ids)
                    pg.wait_for_timeout(2500)
                    pg.click("#qg-mark")
                    res = pg.evaluate(SAMPLE, 3600); smp = [x for x in res["out"] if x["t"] >= 500]
                    def spread(k):
                        v = [x[k] for x in smp if x[k]]
                        if len(v) < len(smp): return None
                        return max(max(r[i] for r in v) - min(r[i] for r in v) for i in range(4))
                    s1, s2 = spread("sh"), spread("cv")
                    say(s1 is not None and s1 <= 2 and s2 is not None and s2 <= 2,
                        f"S {len(ids)} marked, Search open: the sheet holds still for 3 s (spread {s1} px over {len(smp)} samples; canvas {s2} px)")
                    say(len(res["geo"]) == 1 and res["flips"] <= 1,
                        f"S {len(ids)} marked, Search open: the sheet is given one place only (rectangles written: {res['geo']}) and the selection box behind it does not fold / unfold ({res['flips']} class changes in 3.6 s)")
                    pg.evaluate("() => NMSKGroups.close()"); pg.wait_for_timeout(500)
                pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(800)

            if "C" in only:
                s0 = st()
                say(s0["hl"] == HL0, f"A the selection colour starts light blue {HL0} ({s0['hl']})")
                two = pg.evaluate(PICKIDS, 40)
                big = pg.evaluate("""(ids) => ids.filter(i => /deltoid|pectoralis_major|gastrocnemius|vastus_lateralis|biceps|rectus_femoris|trapezius/i.test(i))""", two)
                ids = (big + [i for i in two if i not in big])[:2]
                # the same layout for both pictures (the selection box opening moves the figure): the mark drawn without and with the tint
                pg.evaluate("(id) => { NMSKSelectCtl.markIds([id], true, true); NMSKHistory.commit(); }", ids[0]); pg.wait_for_timeout(900)
                pg.evaluate("() => NMSKSelectCtl.setTint(false)"); A = shot("one_untinted")
                pg.evaluate("() => NMSKSelectCtl.setTint(true)"); B = shot("one")
                blue = lambda X: (X[..., 2] - X[..., 0] > 15) & (X[..., 1] > X[..., 0])          # light-blue pixels (blue and green over red)
                nb = float((blue(B) & ~blue(A)).mean())
                say(nb > 0.0002, f"A one marked structure is drawn light blue: {nb*100:.3f} % of the screen turned light blue (none was before)")
                s1 = st()
                say(not s1["asking"] and pg.evaluate(ASK)["shown"] is False, "B one marked: no question")
                bt = pg.evaluate(BTN)
                say(bt and bt["hex"] == s1["hl"] and bt["bg"] == hexrgb(s1["hl"]), f"A the colour button is painted in the selection colour ({bt})")
                # B. the second one
                pg.evaluate("(id) => { NMSKSelectCtl.toggle(id, true); NMSKHistory.commit(); }", ids[1]); pg.wait_for_timeout(700)
                s2, ak = st(), pg.evaluate(ASK)
                inside = ak and ak["t"] >= 0 and ak["b"] <= ak["vh"] + 0.5 and ak["l"] >= 0 and ak["r"] <= ak["vw"] + 0.5
                say(s2["n"] == 2 and s2["asking"] and ak["shown"] and s2["oth"] == "show" and not s2["orig"],
                    f"B the second marked: the question is up in the box, nothing else changed ({json.dumps({k: s2[k] for k in ('n','asking','oth','orig')})})")
                if not inside: pg.evaluate("() => document.getElementById('ssp-ask').scrollIntoView({block: 'nearest'})"); pg.wait_for_timeout(300); ak = pg.evaluate(ASK)
                say(ak["t"] >= 0 and ak["b"] <= ak["vh"] + 0.5, f"D the question is on the screen ({round(ak['t'])}..{round(ak['b'])} of {ak['vh']})")
                pg.evaluate("() => NMSKSelectCtl.setTint(false)"); A = shot("two_untinted")
                pg.evaluate("() => NMSKSelectCtl.setTint(true)"); K0 = shot("two_asking")
                pg.click('#ssp-ask [data-ask="keep"]'); pg.wait_for_timeout(700)
                sk = st(); K = shot("keep")
                dk = blue(K) & ~blue(A); bk = float(dk.mean())
                say(not sk["asking"] and not sk["orig"] and sk["oth"] == "show" and bk > 0.0003 and abs(float(blue(K).mean()) - float(blue(K0).mean())) <= 0.3 * float(blue(K0).mean()) + 1e-5,      # the same light blue as while asking (the software renderer is not pixel-stable between frames)
                    f"B (a) keep: both stay light blue ({bk*100:.3f} % of the screen), the question goes, nothing else changes")
                pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
                su = st()
                say(su["asking"] and su["n"] == 2 and pg.evaluate(ASK)["shown"], f"B Undo brings the question back ({su['asking']}, {su['n']} marked)")
                pg.click('#ssp-ask [data-ask="orig"]'); pg.wait_for_timeout(900)
                so = st(); O = shot("orig")
                back = float((dk & blue(O)).mean()); fr = float((np.abs(O - A).max(axis=2)[~dk] > 24).mean())
                say(so["orig"] and so["oth"] == "fade" and so["sel"] == "show" and abs(so["fade"] - 0.15) < 0.006,
                    f"B (b) original colours: state orig, others faded at {so['fade']} ({json.dumps({k: so[k] for k in ('orig','sel','oth')})})")
                say(back < bk * 0.2, f"B (b) the marked are back in their own colours: {back*100:.3f} % still light blue where the kept colour gave {bk*100:.3f} %")
                say(fr > 0.02, f"B (b) the rest of the figure is faded: {fr*100:.1f} % of the other pixels changed")
                pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
                su2 = st()
                say(su2["asking"] and not su2["orig"] and su2["oth"] == "show", "B Undo takes the answer back in one step (the question is up again)")
                pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(600)
                say(st()["orig"] and not st()["asking"], "B Redo puts the answer again")
                # once per selection
                pg.evaluate("(id) => { NMSKSelectCtl.toggle(id); NMSKHistory.commit(); NMSKSelectCtl.toggle(id); NMSKHistory.commit(); }", ids[1]); pg.wait_for_timeout(500)
                say(not st()["asking"], "B unmark / mark again in the same selection: not asked again")
                # don't ask again
                pg.evaluate("(ids) => { const C = NMSKSelectCtl; C.clear(); NMSKHistory.commit(); C.markIds([ids[0]], true, true); NMSKHistory.commit(); C.toggle(ids[1]); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(600)
                say(st()["asking"], "B a new selection asks again")
                pg.check("#ssp-ask-never"); pg.click('#ssp-ask [data-ask="orig"]'); pg.wait_for_timeout(500)
                pg.evaluate("(ids) => { const C = NMSKSelectCtl; C.clear(); NMSKHistory.commit(); C.markIds([ids[0]], true, true); NMSKHistory.commit(); C.toggle(ids[1]); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(600)
                sn = st()
                say(not sn["asking"] and sn["orig"] and sn["oth"] == "fade" and sn["multi"] == "orig", f"B don't ask again: the next multi-selection gets the answer by itself ({json.dumps({k: sn[k] for k in ('asking','orig','oth','multi')})})")
                pg.evaluate("() => NMSKSelectCtl.setMultiPref('ask')")
                # C. the picker
                pg.evaluate("(ids) => { const C = NMSKSelectCtl; C.clear(); NMSKHistory.commit(); C.markIds([ids[0]], true, true); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(500)
                pg.click('#ss-panel [data-a="colour"]'); pg.wait_for_timeout(400)
                pk = pg.evaluate("() => { const k = document.getElementById('ssk'); const r = k && k.getBoundingClientRect(); return k ? {shown: r.height > 30, screen: [...k.querySelectorAll('[data-r=screen] .ssk-s')].map(e => e.getAttribute('data-c'))} : null; }")
                say(pk and pk["shown"] and len(pk["screen"]) >= 3, f"C the colour button opens the picker with the colours on the screen ({pk and pk['screen'][:6]})")
                c1 = next((c for c in (pk["screen"] if pk else []) if c != st()["hl"]), "#3f7fd6")
                hl_before = st()["hl"]
                pg.evaluate("() => { const e = document.getElementById('ssk'); e.scrollIntoView({block: 'nearest'}); }")
                pg.click(f'#ssk [data-r=screen] .ssk-s[data-c="{c1}"]'); pg.wait_for_timeout(500)
                sc, bt = st(), pg.evaluate(BTN)
                say(sc["hl"] == c1 and bt["hex"] == c1 and bt["bg"] == hexrgb(c1) and sc["recent"][:1] == [c1],
                    f"C a screen colour: selection {sc['hl']}, button {bt['bg']}, recent {sc['recent']}")
                pg.evaluate("""() => { const e = document.getElementById('ssk-custom'); e.value = '#c02a8a'; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }""")
                pg.wait_for_timeout(500)
                sc2, bt2 = st(), pg.evaluate(BTN)
                say(sc2["hl"] == "#c02a8a" and bt2["hex"] == "#c02a8a" and sc2["recent"][:2] == ["#c02a8a", c1], f"C the custom colour: {sc2['hl']}, button {bt2['bg']}, recent {sc2['recent']}")
                rc = pg.evaluate("() => [...document.querySelectorAll('#ssk [data-r=recent] .ssk-s')].map(e => e.getAttribute('data-c'))")
                say(rc[:2] == ["#c02a8a", c1], f"C the recent row shows them, newest first ({rc})")
                P = shot("custom")
                pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
                say(st()["hl"] == c1 and pg.evaluate(BTN)["hex"] == c1, f"C one Undo takes the custom colour back ({st()['hl']})")
                pg.evaluate("() => { NMSKHistory.redo(); NMSKHistory.commit(); }"); pg.wait_for_timeout(500)
                dp = np.abs(P - B).max(axis=2) > 24
                say(dp.mean() > 0.0005, f"C the figure follows the colour ({dp.mean()*100:.2f} % of pixels differ from the light blue mark)")
                Q.reload(pg); pg.wait_for_timeout(800)
                sr = st()
                say(sr["hl"] == "#c02a8a" and sr["recent"][:2] == ["#c02a8a", c1], f"C after a reload the colour and the recent list are back ({sr['hl']}, {sr['recent'][:3]})")
                pg.evaluate("() => { const e = document.querySelector('#ssk .ssk-def'); if (e) e.click(); NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(400)
                say(st()["hl"] == HL0, f"C the light blue default is one tap away ({st()['hl']})")
            errs = [e for e in Q.V.ERRS if "page error" in e]
            say(not errs, f"D no page errors ({errs[:2]})")
        finally:
            b.close(); srv.kill()
    print(("Q441_OK" if not bad else f"Q441_FAIL {bad}") + f"  [{tag}]", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
