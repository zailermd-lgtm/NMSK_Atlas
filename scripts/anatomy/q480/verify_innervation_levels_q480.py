#!/usr/bin/env python3
"""Q480: muscles with two nerves in the colours of both, the myotome by root only, the plexus level selector -- measured on the drawn PIXELS.

Owner, 2026-12-23 (translated): "In peripheral innervation some muscles are supplied by 2 nerves, in fixed parts or as very common variants.
This has to be represented in colours. Myotome: necessarily by root. Plexus varies [add an option to divide by cord, trunk and so on], and
then we arrive at peripheral innervation."

    python3 scripts/anatomy/q480/verify_innervation_levels_q480.py <Base page dir> [<another>] [--size WxH ...] [--shots DIR] [--expect-old]

Checks per page and size:
  nerve    FDP, FPB, lumbricals, adductor magnus, biceps femoris, pectoralis major, subscapularis selected as a user does (search / list):
           BOTH nerve colours of the legend are on the model, each on a real share of the muscle's pixels; the variants (abductor pollicis
           brevis, opponens pollicis, brachialis, pectineus) show the second colour as a smaller share; the card says which part, the rule,
           "rule-based", and a percentage only where the data has one ("variant reported" otherwise)
  which    FDP: the point of the 5th-finger tendon is ulnar, of the index tendon median (by the geometry's own sides)
  root     biceps brachii: C5 and C6 bands both drawn, C5 above C6; no colour of a nerve trunk in any muscle's row; every spinal muscle
           has one value per adopted root
  plexus   the level row appears only under Plexus; Trunk / Division / Cord / Nerve re-colour (deltoid = posterior cord; biceps = lateral
           cord; FDP = medial cord in ONE colour; flexor carpi radialis has two or more trunks); the chip of the posterior cord selects its muscles; the
           lumbar muscles say "no trunks / cords"
  state    Undo puts the level back; leaving the mode clears the splits; no page errors; the controls are inside the viewport, no new
           fixed box over the figure
--expect-old: the negative control (a page before Q480): the FDP pixel check must FAIL there, and the script then prints Q480_CONTROL_OK.
Prints OK / FAIL lines and Q480_INNERV_OK / Q480_INNERV_FAIL n.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V            # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

check, ERRS = V.check, V.ERRS
ULN, MED, OBT, SCI, FIB, LPN, MPN, USS, LSS = "#8e5bc9", "#e8892b", "#2bb0d8", "#6b4f2a", "#c9a227", "#e36fa6", "#8e2f66", "#b5651d", "#e8b36a"
TWO = [("flexor_digitorum_profundus", ULN, MED, "half"), ("flexor_pollicis_brevis", ULN, MED, "head"), ("lumbricals_hand", ULN, MED, "lumbrical"),
       ("adductor_magnus", OBT, SCI, "part"), ("biceps_femoris", SCI, FIB, "head"), ("pectoralis_major", LPN, MPN, "head"), ("subscapularis", USS, LSS, "part")]
VARS = [("abductor_pollicis_brevis", MED, ULN, "80 %"), ("opponens_pollicis", MED, ULN, "82.5 %"), ("brachialis", "#2a9d8f", "#3f7fd6", "81.6 %"), ("pectineus", "#d64545", OBT, "variant reported")]
# azimuth (rad): 0 = front, pi = back; the short head of biceps femoris is seen from the lateral side
BACK = {"biceps_femoris": 1.571, "adductor_magnus": 3.1416}
AIM = """([k, back]) => { const D = NMSKInnervation.data(), api = __q339.api(), L = api.list(); let lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  const ids = D.muscles[k].structures.filter(s => s.endsWith('_r')), rs = L.filter(r => ids.includes(r.id));
  rs.forEach(r => { for (let i=0;i<3;i++){ lo[i]=Math.min(lo[i],r.bmin[i]); hi[i]=Math.max(hi[i],r.bmax[i]); } });
  const c=[0,1,2].map(i=>(lo[i]+hi[i])/2), s=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
  const want = back, az = __q339.cam().az; api.orbit(az - want); api.focus(c, s*1.7+40); return ids; }"""


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def shares(pg, cols):
    """Share of the canvas' pixels in each colour, by direction (the shading only scales a colour)."""
    r = pg.evaluate("() => { const r = __q339.api().canvas.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    im = Image.open(io.BytesIO(pg.screenshot(clip={"x": max(0, r[0]), "y": max(0, r[1]), "width": r[2], "height": r[3]}))).convert("RGB")
    A = np.asarray(im, float).reshape(-1, 3)
    n = np.linalg.norm(A, axis=1) + 1e-6
    out = []
    for h in cols:
        c = rgb(h); out.append(int(((A @ c) / (n * np.linalg.norm(c)) > 0.9985).sum()))
    return out, im


def show(pg, k, back=0.0, alone=True):
    ok = pg.evaluate("k => NMSKInnervation.choose('m', k)", k)
    pg.evaluate(AIM, [k, back]); pg.evaluate("a => NMSKSelectCtl.setGroup('oth', a ? 'hide' : 'fade', true)", alone); pg.wait_for_timeout(900)      # the rest hidden for the count: only this muscle's own pixels
    return ok


def run(pw, d, size, shots, old):
    w, h = size; tag = f"{d.name} {w}x{h}"
    srv, b, pg = V.open_page(pw, d, w, h)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    try:
        pg.wait_for_function("() => window.__innState && __innState().loaded && window.__q339 && window.NMSKModes", timeout=240000); pg.wait_for_timeout(2500)
        nfix = "() => [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.position === 'fixed' && s.display !== 'none' && s.visibility !== 'hidden' && r.width * r.height > 900 && !e.closest('#mode-shell'); }).map(e => e.id || e.className)"
        pg.evaluate("() => NMSKModes.enter('inn')"); pg.wait_for_function("() => __innState().on", timeout=30000); pg.wait_for_timeout(2500)
        pg.evaluate("() => NMSKInnervation.setBy('nerve')"); pg.wait_for_timeout(500)
        st = lambda: pg.evaluate("() => __innState()")      # noqa: E731
        lev = lambda k: pg.evaluate("k => NMSKInnervation.levelOf ? NMSKInnervation.levelOf(k) : null", k)      # noqa: E731
        card = lambda: pg.inner_text(".inn-panel")      # noqa: E731

        def shot(im, name):
            if shots:
                im.save(shots / f"{d.name}_{w}_{name}.png")
        show(pg, "flexor_digitorum_profundus"); s, im = shares(pg, [ULN, MED]); shot(im, "fdp_nerve")
        both = min(s) > 150 and min(s) / max(1, sum(s)) > 0.12
        if old:
            print(f"  {tag}: control: FDP pixels ulnar / median = {s} -> both colours: {both}")
            return 0 if not both else 1
        fixed0 = pg.evaluate(nfix)
        check(f"{tag} FDP selected: both nerve colours on the model, pixels ulnar {s[0]} / median {s[1]}", both)
        for k, a, c, word in TWO:
            show(pg, k, back=BACK.get(k, 0.0))
            s, im = shares(pg, [a, c]); t = card(); shot(im, k)
            check(f"{tag} {k}: {a} {s[0]} px, {c} {s[1]} px", min(s) > 60 and min(s) / max(1, sum(s)) > 0.08)
            # Q483: on a phone the card's explanations start folded behind an arrow row. The parts and the badge must read with everything
            # folded; the rule and its error one tap away (the boxes are opened by their own arrow, read, and folded again)
            check(f"{tag} {k}: the parts and the rule-based badge read without opening anything", all(x in t.lower() for x in (word, "rule-based")))
            n = pg.evaluate("() => { const a = [...document.querySelectorAll('.inn-side .ibx-a[aria-expanded=false]')]; window.__q480 = a; a.forEach(x => x.click()); return a.length; }")
            t = card()
            pg.evaluate("() => window.__q480.forEach(x => x.click())")
            check(f"{tag} {k}: the card names the parts, the rule, its error and the badge ({n} folded boxes opened to read them)", all(x in t.lower() for x in (word, "rule-based", "rule.", "error.")))
        for k, a, c, pct in VARS:
            show(pg, k); s, im = shares(pg, [a, c]); t = card(); shot(im, k)
            check(f"{tag} variant {k}: main {s[0]} px, variant {s[1]} px (smaller), card says '{pct}'", s[1] > 25 and s[0] > s[1] and pct in t)
        two = pg.evaluate("() => [...document.querySelectorAll('.inn-legend [data-two]')].map(e => e.getAttribute('data-two') + ': ' + e.innerText.replace(/\\s+/g, ' '))")
        check(f"{tag} the legend lists the muscles with two nerves ({len(two)}) and the key", len(two) >= 18 and pg.evaluate("() => !!document.querySelector('[data-inn=key]')"))
        # every trunk-pair of the data is in the list
        miss = pg.evaluate("() => { const D = NMSKInnervation.data(); return Object.keys(D.muscles).filter(k => D.muscles[k].trunks.length > 1 && !D.q480.muscles[k]); }")
        check(f"{tag} no muscle with two trunks without a drawing rule: {miss}", not miss)
        # which side is which: the geometry's own evidence
        side = pg.evaluate("""() => { const D = NMSKInnervation.data(), api = __q339.api(), r = api.list().find(x => x.id === 'flexor_digitorum_profundus_r'), g = D.q480.structures[r.id], P = api.geometry(r.i).pos;
          let y0 = 1e9; for (let i=1;i<P.length;i+=3) y0 = Math.min(y0, P[i]); let med=null, lat=null; const n = g.c.length - 1;
          const part = p => { const u = Math.max(0, Math.min(1, (p[0]*g.a[0]+p[1]*g.a[1]+p[2]*g.a[2]-g.lo)/(g.hi-g.lo))), f=u*n, k=Math.min(n-1,Math.floor(f)); return (p[0]*g.T[0]+p[1]*g.T[1]+p[2]*g.T[2]) - (g.c[k]+(g.c[k+1]-g.c[k])*(f-k)) < 0 ? 0 : 1; };
          for (let i=0;i<P.length;i+=3) if (P[i+1] < y0 + 60){ const p=[P[i],P[i+1],P[i+2]]; if (!med || p[0] < med[0]) med = p; if (!lat || p[0] > lat[0]) lat = p; }
          const e = D.q480.muscles.flexor_digitorum_profundus.parts; return [e[part(med)].nerves[0].key, e[part(lat)].nerves[0].key]; }""")
        check(f"{tag} FDP: little-finger tendon = {side[0]}, index tendon = {side[1]}", side == ["ulnar", "median"])

        # ---- root
        pg.click(".inn-ctl [data-by=root]"); pg.wait_for_timeout(700)
        show(pg, "biceps_brachii"); C5, C6 = pg.evaluate("() => { const c = NMSKInnervation.data().q450.root_colours; return [c.C5, c.C6]; }")
        s, im = shares(pg, [C5, C6]); shot(im, "root_biceps")
        A = np.asarray(im, float); n = np.linalg.norm(A, axis=2) + 1e-6
        ym = [float(np.mean(np.nonzero((A @ rgb(h_)) / (n * np.linalg.norm(rgb(h_))) > 0.9985)[0])) if s[i] else -1 for i, h_ in enumerate((C5, C6))]
        check(f"{tag} root: biceps brachii C5 {s[0]} px above C6 {s[1]} px (mean y {ym[0]:.0f} < {ym[1]:.0f})", min(s) > 100 and ym[0] < ym[1])
        bad = pg.evaluate("""() => { const D = NMSKInnervation.data(), out = []; Object.keys(D.muscles).forEach(k => { const m = D.muscles[k], L = NMSKInnervation.levelOf(k);
          const v = [...new Set(L.flatMap(r => r.vals.map(x => x[0])))];
          if (L.some(r => r.alt) || v.some(x => !/^(C|T|L|S)\\d+$|^CN |^autonomic$|^none$/.test(x))) out.push(k + ' ' + v);
          else if (m.roots.adopted.length && m.roots.adopted.some(r => !v.includes(r))) out.push(k + ' misses a root: ' + v + ' / ' + m.roots.adopted); }); return out; }""")
        check(f"{tag} root: every muscle carries roots only, and all its adopted roots: {bad[:4]}", not bad)
        check(f"{tag} root: the plexus-level row is hidden", pg.evaluate("() => document.querySelector('.inn-lvrow').hidden"))

        # ---- plexus
        pg.click(".inn-ctl [data-by=plexus]"); pg.wait_for_timeout(700)
        box = pg.evaluate("() => [...document.querySelectorAll('.inn-lvrow [data-plv]')].map(e => { const r = e.getBoundingClientRect(); return [e.dataset.plv, r.left >= 0 && r.right <= innerWidth + 1 && r.height >= 28]; })")
        check(f"{tag} plexus: the level row root / trunk / division / cord / nerve is shown whole: {box}", [x[0] for x in box] == ["root", "trunk", "division", "cord", "nerve"] and all(x[1] for x in box))
        node = pg.evaluate("() => { const o = {}; NMSKInnervation.data().q450.plexus.forEach(p => p.nodes.forEach(n => o[n.id] = n.colour)); return o; }")
        seen = {}
        for lv in ("trunk", "division", "cord", "nerve"):
            pg.click(f".inn-lvrow [data-plv={lv}]"); pg.wait_for_timeout(700)
            seen[lv] = {k: [x[0] for r in lev(k) for x in r["vals"]] for k in ("deltoid", "biceps_brachii", "flexor_digitorum_profundus", "flexor_carpi_radialis", "iliacus", "soleus", "triceps_brachii")}
            seen[lv]["st"] = [st()["lv"], st()["splits"]]
        print("   ", seen)
        check(f"{tag} plexus cord: deltoid = posterior, biceps = lateral, FDP = medial only",
              set(seen["cord"]["deltoid"]) == {"brachial_cord_posterior"} and set(seen["cord"]["biceps_brachii"]) == {"brachial_cord_lateral"} and set(seen["cord"]["flexor_digitorum_profundus"]) == {"brachial_cord_medial"})
        check(f"{tag} plexus trunk: deltoid = upper trunk; flexor carpi radialis = {seen['trunk']['flexor_carpi_radialis']}", set(seen["trunk"]["deltoid"]) == {"brachial_trunk_superior"} and len(seen["trunk"]["flexor_carpi_radialis"]) >= 2)
        check(f"{tag} plexus: a lumbar muscle is not given a trunk or cord; anterior / posterior at the division level", seen["cord"]["iliacus"] == ["grp:lumbar"] and seen["division"]["iliacus"] == ["grp:ls_post"] and seen["division"]["soleus"] == ["grp:ls_ant"])
        check(f"{tag} plexus nerve: FDP = both terminal nerves", set(seen["nerve"]["flexor_digitorum_profundus"]) == {"ulnar_n", "anterior_interosseous_n"})
        pg.click(".inn-lvrow [data-plv=cord]"); pg.wait_for_timeout(600)
        show(pg, "flexor_digitorum_profundus"); s, im = shares(pg, [node["brachial_cord_medial"], node["brachial_cord_lateral"]]); shot(im, "cord_fdp")
        check(f"{tag} cord: FDP drawn in the medial cord's colour only: {s}", s[0] > 200 and s[1] < s[0] * 0.03)
        pg.evaluate("() => document.querySelector('.inn-lvl [data-key=brachial_cord_posterior]').click()"); pg.wait_for_timeout(700)
        p = st()["pick"]; check(f"{tag} cord chip: posterior cord selects its muscles: {p}", bool(p) and p["kind"] == "lvl" and p["n"] >= 12)
        t = pg.inner_text(".inn-lvl"); check(f"{tag} cord legend: three cords, and the plexuses without cords say so", all(x in t for x in ("Lateral cord", "Posterior cord", "Medial cord", "no trunks / cords")))
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_{w}_ui_cord.png"))

        # ---- state
        pg.wait_for_timeout(900); pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit()")
        pg.click(".inn-lvrow [data-plv=trunk]"); pg.wait_for_timeout(1200); pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit()"); a = st()["lv"]
        pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(900)
        check(f"{tag} Undo puts the plexus level back: {a} -> {st()['lv']}", a == "trunk" and st()["lv"] == "cord")
        fixed1 = pg.evaluate(nfix); new = [x for x in fixed1 if x not in fixed0 and x != "hist-msg"]      # hist-msg = the page's own Undo toast
        check(f"{tag} no new fixed box over the figure: {new}", not new)
        check(f"{tag} no horizontal scroll", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1 && document.querySelector('.inn-side').scrollWidth <= document.querySelector('.inn-side').clientWidth + 1"))
        pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
        check(f"{tag} leaving the mode clears the colours", pg.evaluate("() => __q339.api().modeSplitN() === 0 && !Object.keys(NMSKSelectCtl.colourState().ids || {}).length"))
        check(f"{tag} no page errors: {errs[:3]}", not errs)
        return 0
    finally:
        b.close(); srv.terminate()


def main() -> int:
    a = sys.argv[1:]; sizes, dirs, shots, old = [], [], None, False
    while a:
        x = a.pop(0)
        if x == "--size":
            sizes.append(tuple(int(v) for v in a.pop(0).split("x")))
        elif x == "--shots":
            shots = Path(a.pop(0)); shots.mkdir(parents=True, exist_ok=True)
        elif x == "--expect-old":
            old = True
        else:
            dirs.append(Path(x))
    if not dirs:
        print(__doc__); return 2
    bad = 0
    with sync_playwright() as pw:
        for d in dirs:
            for z in sizes or [(1400, 800), (390, 844)]:
                bad += run(pw, d, z, shots, old)
    if old:
        print("Q480_CONTROL_OK (the page before Q480 fails the two-colour check)" if not bad else f"Q480_CONTROL_FAIL {bad}"); return 1 if bad else 0
    print("Q480_INNERV_OK" if not ERRS else f"Q480_INNERV_FAIL {len(ERRS)}")
    for e in ERRS:
        print("   -", e)
    return 1 if ERRS else 0


if __name__ == "__main__":
    raise SystemExit(main())
