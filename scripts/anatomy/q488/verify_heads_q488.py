#!/usr/bin/env python3
"""Q488: the named heads of the multi-headed muscles, in a real headless Chromium (desktop 1400x800, phone 390x844 touch).

A  search, typed in the page's own box and read off its own list: common, partial, Hebrew, Latin and abbreviated names give exactly
   the heads stated HERE (not read from the data block); a muscle's heads stand right under it; nothing is listed twice.
B  the whole muscle: pressing its row selects it whole; "whole muscle" buttons of muscles whose heads are own meshes mark all heads.
C  every head (both sides), pressed and selected: the GL draw calls of the next frame are recorded: the tint pass (or the
   selection colour) covers that head's triangles and none of the rest, the heads' runs add up to the whole muscle, and "Only this head" drops exactly the others.
D  the row's press and tick, the card's chooser, undo, and the whole muscle again.
G  (Q489) every head's card against the head table (names, origin, page, the parts listed), nothing cut or overlapping.
E  negative control: the same page with the head data block emptied gives no head rows and no head draws (A must fail there).
F  0 page errors.

    flock /tmp/nmsk_browser.lock python3 scripts/anatomy/q488/verify_heads_q488.py PAGE_DIR [--size WxH] [--shots DIR]"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "q283"), str(HERE.parent / "q298")]
import verify_q283 as V  # noqa: E402
import verify_q298 as Q  # noqa: E402
import build_heads_q488 as BH  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BB, BF, GC = "biceps_brachii", "biceps_femoris", "gastrocnemius"
T = "zan_{}_head_of_triceps_brachii"
# query -> (must be listed, right side; may be listed besides (None = anything))
EXACT = {
    "long head": [BB + "#long_head", BF + "#long_head", T.format("long")],
    "short head": [BB + "#short_head", BF + "#short_head"],
    "biceps short": [BB + "#short_head", BF + "#short_head"],
    "medial gastrocnemius": [GC + "#medial_head"],
    "lateral gastroc": [GC + "#lateral_head"],
    "LHB": [BB + "#long_head"],
    "ראש ארוך": [BB + "#long_head", BF + "#long_head", T.format("long")],
    "ראש קצר": [BB + "#short_head", BF + "#short_head"],
    "caput longum": [BB + "#long_head", BF + "#long_head", T.format("long")],
    "תאומים": [GC, GC + "#medial_head", GC + "#lateral_head"],
    "טרפז": ["trapezius", "trapezius#descending_part", "trapezius#transverse_part", "trapezius#ascending_part"],
    "דו ראשי": [BB, BB + "#long_head", BB + "#short_head", BF, BF + "#long_head", BF + "#short_head"],
    "תלת ראשי": [T.format("long"), T.format("lateral"), T.format("medial")],
    "השריר הדו-ראשי של הירך": [BF, BF + "#long_head", BF + "#short_head"],
}
CONTAINS = {
    "biceps femoris": [BF, BF + "#long_head", BF + "#short_head"],
    "gastrocnemius": [GC, GC + "#medial_head", GC + "#lateral_head"],
    "lateral head": [GC + "#lateral_head", "flexor_hallucis_brevis#lateral_head", T.format("lateral")],
    "vastus": ["vastus_lateralis", "vastus_medialis", "vastus_intermedius"],
    "FCU": ["flexor_carpi_ulnaris", "flexor_carpi_ulnaris#humeral_head", "flexor_carpi_ulnaris#ulnar_head"],
}
NOT_IN = {"lateral head": ["lateral_pterygoid", BF, GC], "long head": [BB, BF], "soleus": ["#"], "femur": ["#"], "deltoid": ["#"]}
GROUPS = {"triceps": ("Triceps brachii", 3), "deltoid": ("Deltoid", 3), "pec major": ("Pectoralis major", 3), "FDS": ("Flexor digitorum superficialis", 2), "rectus femoris": ("Rectus femoris", 2)}

HOOK = """() => { const P = WebGLRenderingContext.prototype, G = window.WebGL2RenderingContext ? WebGL2RenderingContext.prototype : null;
  window.__rec = null; const names = new Map();
  [P, G].forEach(p => { if (!p) return;
    const gu = p.getUniformLocation, u3 = p.uniform3f, u1 = p.uniform1f, de = p.drawElements;
    p.getUniformLocation = function(a, n){ const l = gu.call(this, a, n); if (l) names.set(l, n); return l; };
    p.uniform3f = function(l, a, b, c){ if (names.get(l) === 'uColor') this.__col = [a, b, c].map(x => +x.toFixed(3)); return u3.call(this, l, a, b, c); };
    p.uniform1f = function(l, a){ if (names.get(l) === 'uHL') this.__hl = a; return u1.call(this, l, a); };
    p.drawElements = function(m, n, t, o){ if (window.__rec) window.__rec.push([n / 3, o / 2, this.__col, this.getParameter(this.FRAMEBUFFER_BINDING) ? 1 : 0, this.__hl || 0]); return de.call(this, m, n, t, o); }; }); }"""
# all draws of one fresh frame
FRAME = """async () => { const w = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); await w(); window.__rec = [];
  window.__redraw488(); await w(); await w(); const r = window.__rec; window.__rec = null; return r; }"""
CARD = """() => { const row = document.querySelector('.g3-prow'), note = document.querySelector('.g3-pnote'); if (!row || !note) return null; note.scrollIntoView({block: 'nearest'});
  const card = row.closest('.qc') || row.parentNode, C = card.getBoundingClientRect(), bs = [...row.querySelectorAll('.g3-pc')], R = bs.map(b => b.getBoundingClientRect()), bad = [];
  const out = (r, n) => { if (r.left < Math.max(C.left, 0) - 1 || r.right > Math.min(C.right, innerWidth) + 1) bad.push(n + ' past the edge'); };
  bs.forEach((b, i) => { out(R[i], b.textContent); if (b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1) bad.push(b.textContent + ' cut'); R.forEach((q, j) => { if (j > i && Math.min(q.right, R[i].right) - Math.max(q.left, R[i].left) > 1 && Math.min(q.bottom, R[i].bottom) - Math.max(q.top, R[i].top) > 1) bad.push(b.textContent + ' over ' + bs[j].textContent); }); });
  out(note.getBoundingClientRect(), 'note'); if (note.scrollWidth > note.clientWidth + 1) bad.push('note cut ' + note.scrollWidth + '>' + note.clientWidth);
  if (getComputedStyle(note).overflowY === 'hidden' && note.scrollHeight > note.clientHeight + 1) bad.push('note cut in height'); [...note.querySelectorAll('span,button')].forEach(e => [...e.getClientRects()].forEach(r => out(r, e.textContent)));
  return {note: note.textContent, chips: bs.map(b => b.textContent), bad}; }"""
ROWS = "() => [...document.querySelectorAll('#list .ss-lrow .ss-mk')].map(b => b.getAttribute('data-id'))"
ROW = "[data-q8id=\"%s\"]"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("page"); ap.add_argument("--size", default="1400x800"); ap.add_argument("--shots")
    a = ap.parse_args(); d = Path(a.page).resolve(); W, H = map(int, a.size.split("x")); phone = W < 520
    data = json.loads((HERE.parents[2] / "data/anatomy/muscle_heads_q488.json").read_text())["muscles"]
    errs, perr, n = [], [], [0]

    def check(label, ok, info=""):
        n[0] += 1
        if not ok:
            errs.append(label)
        if not ok or info is not None:
            print(("  OK   " if ok else "  FAIL ") + label + (f"  {info}" if info else ""), flush=True)

    srv, port = V.serve(d)
    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=V.LAUNCH_ARGS, executable_path="/opt/pw-browsers/chromium")

            def page(strip=False):
                c = b.new_context(viewport={"width": W, "height": H}, has_touch=phone, is_mobile=phone, device_scale_factor=1)
                pg = c.new_page(); pg.on("pageerror", lambda e: perr.append(str(e))); pg.route("**/*", V.route)
                pg.add_init_script("(" + HOOK + ")(); try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
                html = next(d.glob("atlas_viewer*.html")).name
                if strip:
                    def blank(rq):
                        t = (d / html).read_text(encoding="utf-8"); i = t.index('id="nmsk-q488">') + 15; j = t.index("</script>", i)
                        rq.fulfill(body=t[:i] + "{}" + t[j:], content_type="text/html; charset=utf-8")
                    pg.route(f"**/{html}", blank)
                pg.goto(f"http://127.0.0.1:{port}/{html}", wait_until="load", timeout=240000)
                Q.ready_safe(pg); Q.q298_ready(pg)
                return pg

            def typed(pg, q):
                if not pg.is_visible("#search"):
                    pg.evaluate("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(1200)
                pg.fill("#search", q); pg.wait_for_timeout(450)
                return pg.evaluate(ROWS)

            print(f"=== {d.name} @ {W}x{H} ===", flush=True)
            pg = page()
            st = pg.evaluate("NMSKHeads.state()")
            check("module live", st["on"] and st["heads"] == 66, f"{st['muscles']} muscles, {st['heads']} heads inside meshes")
            base = lambda i: i.replace("_r#", "#") if "#" in i else (i[:-2] if i[-2:] == "_r" else i)
            right = lambda L: [base(i) for i in L if "_l#" not in i and not i.endswith("_l")]
            # A
            for q, want in EXACT.items():
                L = typed(pg, q); got = right(L)
                check(f"A '{q}' lists exactly its {len(want)}", sorted(got) == sorted(want) and len(L) == 2 * len(want), "" if sorted(got) == sorted(want) else str(got))
            for q, want in CONTAINS.items():
                L = typed(pg, q); got = right(L)
                check(f"A '{q}' contains its {len(want)}", all(w in got for w in want), "" if all(w in got for w in want) else str(got))
                check(f"A '{q}' lists nothing twice", len(L) == len(set(L)), None)
            for q, no in NOT_IN.items():
                got = right(typed(pg, q)); bad = [g for g in got if any(x == g or (x == "#" and "#" in g) for x in no)]
                check(f"A '{q}' does not list {no}", not bad, str(bad) if bad else "")
            L = typed(pg, "biceps femoris"); i = L.index(BF + "_r")
            check("A the heads stand right under their muscle", L[i + 1:i + 3] == [BF + "_r#long_head", BF + "_r#short_head"], str(L[i:i + 3]))
            if a.shots:
                pg.screenshot(path=f"{a.shots}/{d.name}_{W}_list.png")
            # B
            for q, (nm, k) in GROUPS.items():
                typed(pg, q); bt = pg.evaluate("nm => [...document.querySelectorAll('#q8-groups button')].map(b => b.innerText).filter(t => t.includes(nm) && t.includes('whole muscle'))", nm)
                check(f"B '{q}' offers the whole muscle, right and left", len(bt) == 2, str(bt))
            typed(pg, "triceps")
            n0 = pg.evaluate("__selState().marks.length")
            pg.evaluate("() => [...document.querySelectorAll('#q8-groups button')].find(b => /whole muscle, right/.test(b.innerText)).click()"); pg.wait_for_timeout(500)
            m = pg.evaluate("__selState().marks")
            check("B 'Triceps brachii whole muscle, right' marks its 3 heads", len(m) - n0 == 3 and all(T.format(x) + "_r" in m for x in ("long", "lateral", "medial")), str(m))
            pg.evaluate("() => { window.__redraw488 = () => window.dispatchEvent(new Event('resize')); }")
            # C
            ctl = "window.NMSKSelectCtl"
            pg.evaluate(f"{ctl}.clear && {ctl}.clear()"); pg.wait_for_timeout(300)
            ist, bad, dropped, tint = {}, [], [], 0
            find = lambda fr, r, s0: [y for y in fr if y[0] == r[1] and y[1] == s0 + 3 * r[0]]
            frame = lambda: [x for x in pg.evaluate(FRAME) if not x[3]]
            for mus, rec in data.items():
                tot, runs = rec["tris"], {k: r["run"] for k, r in rec["heads"].items()}
                for hk in runs:
                    hid = f"{mus}#{hk}"; oth = [k for k in runs if k != hk]
                    # pressed in the list: the tint pass (uHL > 0) covers the head and nothing else of the muscle
                    pg.evaluate("i => { NMSKSelectCtl.clear(); NMSKQuick.open(i.split('#')[0]); NMSKHeads.pick(i); }", hid); pg.wait_for_timeout(60)
                    fr = frame()
                    # the muscle's index offset: the one at which every head's run is found in this frame
                    s0 = next((x[1] - 3 * runs[hk][0] for x in fr if x[0] == runs[hk][1] and all(find(fr, r, x[1] - 3 * runs[hk][0]) for r in runs.values())), None)
                    if s0 is None:
                        bad.append((hid, "not drawn as runs")); continue
                    whole = lambda fr: any(y[0] == tot and y[1] == s0 for y in fr)
                    ok = any(y[4] > 0 for y in find(fr, runs[hk], s0)) and not any(y[4] > 0 for k in oth for y in find(fr, runs[k], s0)) and not whole(fr)
                    tint += ok
                    # selected on the card: the head in the selection colour, the rest in the muscle's own
                    pg.evaluate("k => document.querySelector('.g3-prow [data-part=' + k + ']').click()", hk); pg.wait_for_timeout(60)
                    fr = frame(); col = {k: find(fr, r, s0)[0][2] for k, r in runs.items()}
                    diff = min(max(abs(p - q) for p, q in zip(col[hk], col[k])) for k in oth)
                    ist[hid] = round(diff, 2)
                    if not ok or whole(fr) or diff < 0.08 or sum(r[1] for r in runs.values()) != tot:
                        bad.append((hid, ok, whole(fr), round(diff, 2)))
                    if mus.endswith("_r"):
                        pg.evaluate("() => document.querySelector('.hd-only').click()"); pg.wait_for_timeout(60)
                        fr = frame(); has = {k: bool(find(fr, r, s0)) for k, r in runs.items()}
                        if not has[hk] or any(has[k] for k in oth) or whole(fr):
                            dropped.append((hid, has))
            check(f"C each of the {st['heads']} heads: pressed = tint on that head only; selected = selection colour on that head only", len(ist) == 66 and not bad,
                  f"tint {tint}/66, smallest colour difference {min(ist.values()) if ist else None} {bad[:4] if bad else ''}")
            check("C 'Only this head' leaves out exactly the other heads (33, right side)", not dropped, str(dropped[:4]) if dropped else "")
            # G (Q489): what the card says of each head is what the table says, and all of it can be read at this size
            wrong, cutt = [], []
            for mus, spec in BH.SPLIT.items():
                for h in spec[4]:
                    pg.evaluate("i => { NMSKSelectCtl.clear(); NMSKQuick.open(i.split('#')[0]); NMSKHeads.pick(i); }", f"{mus}_r#{h[0]}"); pg.wait_for_timeout(80)
                    c = pg.evaluate(CARD)
                    site = (("I" + h[7][1:]) if h[7].startswith("insertion") else "Origin: " + h[7]) + f" ({h[8]})" if h[7] else ""
                    want = [BH.full(h[1], spec[0]), h[4], h[3], site, BH.FLAG.get(mus, "")]
                    if not c or not all(w in c["note"] for w in want) or c["chips"] != ["Whole muscle"] + [x[1] for x in spec[4]] or (not site and ("Origin:" in c["note"] or "p. " in c["note"])):
                        wrong.append((mus, h[0], c and c["note"][:80]))
                    if c and c["bad"]:
                        cutt.append((mus, h[0], c["bad"][:3]))
            check("G every head's card: the chips, the three names, the origin and its page are the table's own (33 heads)", not wrong, str(wrong[:3]) if wrong else "")
            check("G every head's card: nothing cut, overlapping or past the card's or the screen's edge", not cutt, f"{len(cutt)}: {cutt[:4]}" if cutt else "")
            # D
            pg.evaluate("NMSKQuick.close()"); pg.wait_for_timeout(300)
            typed(pg, "biceps femoris")
            pg.evaluate(f"{ctl}.clear && {ctl}.clear()")
            V.tap(pg, ROW % (BF + "_r#short_head") + " button.item", phone); pg.wait_for_timeout(900)
            s = pg.evaluate("NMSKHeads.state().sel")
            check("D a real press on the head's row selects the head", s.get(BF + "_r", {}).get("h") == ["short_head"], str(s))
            if not phone:
                lit = pg.evaluate("() => [...document.querySelectorAll('#list .item.sel')].map(b => b.parentNode.dataset.q8id)")
                check("D the head's row is lit, not its muscle's", lit == [BF + "_r#short_head"], str(lit))
            pg.evaluate("i => NMSKQuick.open(i)", BF + "_r"); pg.wait_for_timeout(500)
            pr = lambda: pg.evaluate("() => [...document.querySelectorAll('.g3-prow [data-part]')].map(b => b.dataset.part + ':' + b.getAttribute('aria-pressed'))")
            check("D the card shows Whole muscle | Long head | Short head with the short head on", pr() == ["whole:false", "long_head:false", "short_head:true"], str(pr()))
            note = pg.evaluate("() => (document.querySelector('.g3-pnote') || {}).textContent || ''")
            check("D the card names the head in three languages with its origin and the page", all(x in note for x in ("Caput breve", "ראש קצר", "linea aspera", "p. 240")), note[:90])
            if a.shots:
                pg.wait_for_timeout(1200); pg.screenshot(path=f"{a.shots}/{d.name}_{W}_head.png")
            pg.evaluate("() => document.querySelector('.g3-prow [data-part=whole]').click()"); pg.wait_for_timeout(300)
            check("D 'Whole muscle' on the card: no head left", not pg.evaluate("NMSKHeads.state().sel") and pr()[0] == "whole:true", str(pr()))
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            s = pg.evaluate("NMSKHeads.state().sel")
            check("D undo brings the head back", s.get(BF + "_r", {}).get("h") == ["short_head"], str(s))
            pg.evaluate("NMSKQuick.close()"); pg.wait_for_timeout(300); typed(pg, "biceps femoris")
            V.tap(pg, ROW % (BF + "_r") + " button.item", phone); pg.wait_for_timeout(500)
            check("D pressing the muscle's own row: the whole muscle again", not pg.evaluate("NMSKHeads.state().sel"))
            pg.evaluate(f"{ctl}.clear && {ctl}.clear()"); typed(pg, "gastrocnemius")
            # on the phone the floating Selection box of Q474 comes up over the list after the first tick (for every row, not only heads),
            # so the later ticks are clicks sent to the tick itself, not touches at its place
            tick = lambda i: V.tap(pg, ROW % i + " .ss-mk", False) if not phone else pg.eval_on_selector(ROW % i + " .ss-mk", "e => e.click()")
            for k in ("medial_head", "lateral_head"):
                tick(GC + "_l#" + k); pg.wait_for_timeout(300)
            s = pg.evaluate("[NMSKHeads.state().sel, __selState().marks]")
            check("D two ticks: both heads of one muscle", s[0].get(GC + "_l", {}).get("h") == ["medial_head", "lateral_head"] and s[1].count(GC + "_l") == 1, str(s))
            for k in ("medial_head", "lateral_head"):
                tick(GC + "_l#" + k); pg.wait_for_timeout(300)
            check("D unticking both leaves nothing marked", pg.evaluate("__selState().marks.length") == 0)
            typed(pg, "long head"); pg.evaluate("() => document.getElementById('q8-all').click()"); pg.wait_for_timeout(500)
            s = pg.evaluate("[NMSKHeads.state().sel, __selState().marks]")
            check("D 'Select all' on 'long head' takes the long heads only", len(s[1]) == 6 and all(v["h"] == ["long_head"] for v in s[0].values()) and len(s[0]) == 4, str(s))
            pg.context.close()
            # E
            pg = page(strip=True)
            check("E control: without the block the module is off", not pg.evaluate("NMSKHeads.state().on"))
            f = [q for q, want in EXACT.items() if sorted(right(typed(pg, q))) != sorted(want)]
            check("E control: the search checks of A fail there", len(f) >= 12, f"{len(f)} of {len(EXACT)} fail")
            check("E control: no head row anywhere", not [i for i in typed(pg, "biceps femoris") if "#" in i])
            b.close()
    finally:
        srv.terminate()
    check("F no page errors", not perr, "; ".join(perr[:3]))
    print(f"RESULT {d.name} {W}x{H}: {n[0] - len(errs)}/{n[0]} " + ("PASS" if not errs else "FAIL " + "; ".join(errs)))
    return bool(errs)


if __name__ == "__main__":
    sys.exit(main())
