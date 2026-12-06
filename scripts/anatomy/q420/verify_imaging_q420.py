"""Q420: the imaging cluster on the Base pages -- the X-ray soft-tissue film, the CT / MRI cine, one combined Imaging + CT / MRI window.

Owner, 2026-12-04 (translated): (1) "In X-RAY mode the soft-tissue state must be improved: with the existing values the bones still hide
too much." (2) "In CT/MRI, when CINE is switched on there are jumps. Check and fix." (3) "If I expanded IMAGING and opened CT/MRI there is no
reason to open 2 different windows at the same time that block a large part of the screen."

  A  X-ray (1400 x 1000, whole figure, front): the Soft tissue film at its default bone cancellation against the same film with none (= the
     film's bone cancellation set to 0 (reported). Measured on the screenshot, figure pixels only, bone mask from the Bone film
     (the film before Q420 measured on the q414 pages, M: 28 % of the figure burnt out, chest band 67 %):
       * burnt-out share (grey >= 245) of the figure <= 5 %, in the chest band <= 10 %;
       * bone still visible: median(bone) - median(soft) >= 15 grey levels in chest, pelvis, thigh and forearm bands;
       * the soft tissue keeps a grey spread (p90 - p10 inside the figure, off bone) >= 100;
       * per class (the page's own attenuation through the film): cortical bone's per-shell opacity <= 0.45 and >= 1.5 x muscle's
         (the muscle / fat contrast per shell is reported, not asserted: a dual-energy subtraction lowers it, as a real one does);
       * the slider is shown on the Soft tissue film only; Reset puts it back to the default.
  B  cine (CT and MRI; Cut-plane view and axial view active; 1400 x 800 and 390 x 844): every frame the active view draws is logged with the
     point it was drawn for, and the screen geometry is sampled every ~60 ms. Asserted: no step between two consecutive drawn frames larger
     than one cine step (2 mm); the pane, the panes' boxes, the 3-D canvas and the figure box do not change during the run; no frame of the
     active view is blank; the window / level and the modality do not change; the views the plane does not move through draw the same image
     throughout; with the Cut-plane view active the page's cut plane moves with it (2 mm per frame); at the end of the body the run turns
     without a standing frame.
  C  combined window (1400x800, 1100x700, 820x1180, 390x844, 844x390): the Imaging sheet opened, then CT / MRI from it: the sheet is closed,
     the model-style box sits in the pane, at most one large box (> 8 % of the screen) is open, the figure window is intact (Q410 measure:
     no box reaches into it, figure <= 5 % outside / covered); a style button pressed in the pane works; closing the pane reopens the sheet
     with the box in it.
  python3 scripts/anatomy/q420/verify_imaging_q420.py PAGE_DIR [PAGE_DIR ...] [--parts abc] [--sizes WxH ...] [--shots DIR]
      -> Q420_IMAGING_OK / Q420_IMAGING_FAIL n            (run behind `flock /tmp/nmsk_browser.lock`)
"""
import io, sys, json, math, time, shutil
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q321")); sys.path.insert(0, str(HERE.parent / "q410"))
import verify_quickcard_q321 as Q
import verify_figure_window_q410 as F
from playwright.sync_api import sync_playwright

FAILS = []
STEP_MM = 2.0


def say(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)


def boot(pg):
    pg.wait_for_function("window.NMSKModes && window.NMSKRenderStyle && window.NMSKImaging", timeout=240000)
    pg.wait_for_function("NMSKRenderStyle.state().tissue", timeout=120000)
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { const c = document.getElementById('mw-close'); if (c && c.offsetParent) c.click(); }"); pg.wait_for_timeout(600)


def grey(pg):
    return np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert("L")).astype(np.float32)


BANDS = {"chest": (0.17, 0.30, 0.25, 0.75), "pelvis": (0.44, 0.54, 0.25, 0.75), "thigh": (0.56, 0.72, 0.2, 0.8), "forearm": (0.40, 0.55, 0.0, 0.18)}


def metrics(a, bone, bg):
    fig = a > bg + 6; soft = fig & ~bone; bn = fig & bone
    gm = np.hypot(*np.gradient(a))
    o = {"sat": float((a[fig] >= 245).mean()), "grad_bone": float(gm[bn].mean()), "soft_spread": float(np.percentile(a[soft], 90) - np.percentile(a[soft], 10))}
    H, W = a.shape
    for k, (y0, y1, x0, x1) in BANDS.items():
        sl = (slice(int(y0 * H), int(y1 * H)), slice(int(x0 * W), int(x1 * W)))
        A, Fm, Bm = a[sl], fig[sl], bone[sl]
        s2, b2 = Fm & ~Bm, Fm & Bm
        o[k] = {"sat": float((A[Fm] >= 245).mean()) if Fm.any() else 0.0,
                "bone_minus_soft": float(np.median(A[b2]) - np.median(A[s2])) if (s2.sum() > 50 and b2.sum() > 50) else None}
    return o


def part_a(pg, T, shots):
    fb = pg.evaluate("() => { const b = NMSKQuick.box(); return [b.l, b.t, b.r, b.b].map(Math.round); }")
    l, t, r, b = fb
    pg.evaluate("() => { NMSKRenderStyle.set('xray'); NMSKRenderStyle.setStep(2); }"); pg.wait_for_timeout(2500)
    g2 = grey(pg)[t:b, l:r]
    bone = g2 > (np.percentile(g2, 99) * 0.35 + 8)
    pg.evaluate("() => NMSKRenderStyle.setStep(0)"); pg.wait_for_timeout(2500)
    d0 = pg.evaluate("() => NMSKRenderStyle.bone()")
    full = grey(pg)
    bg = float(np.median(full[max(0, t):t + 20, max(0, l - 30):max(1, l - 5)])) if l > 40 else 0.0
    new = metrics(full[t:b, l:r], bone, bg)
    if shots: Image.fromarray(full.astype(np.uint8)).save(shots / ("q420_xray_soft_default_%s.png" % T.replace(" ", "_")))
    vis = pg.evaluate("() => { const r = document.getElementById('rs-bone'); return !!(r && r.closest('.rs-bone') && !r.closest('.rs-bone').hidden); }")
    pg.evaluate("() => NMSKRenderStyle.setBone(0)"); pg.wait_for_timeout(2500)
    old = metrics(grey(pg)[t:b, l:r], bone, bg)
    cls = pg.evaluate("""() => { const o = {}; ['fat','muscle','skin','bone_cortical','bone_cancellous','lung'].forEach(c => o[c] = NMSKRenderStyle.muFor(c)); return o; }""")
    pg.evaluate("() => NMSKRenderStyle.setBone(%s)" % d0); pg.wait_for_timeout(300)
    cls_new = pg.evaluate("""() => { const o = {}; ['fat','muscle','skin','bone_cortical','bone_cancellous','lung'].forEach(c => o[c] = NMSKRenderStyle.muFor(c)); return o; }""")
    pg.evaluate("() => NMSKRenderStyle.setStep(1)"); pg.wait_for_timeout(400)
    hid1 = pg.evaluate("() => { const r = document.getElementById('rs-bone'); return !r || !!r.closest('.rs-bone').hidden; }")
    pg.evaluate("() => { NMSKRenderStyle.setStep(0); NMSKRenderStyle.setBone(0.2); NMSKRenderStyle.resetAdj(); }"); pg.wait_for_timeout(400)
    after_reset = pg.evaluate("() => NMSKRenderStyle.bone()")
    pg.evaluate("() => NMSKRenderStyle.set('colour')"); pg.wait_for_timeout(800)
    al = lambda m: 1 - math.exp(-(m or 0) * 0.1)
    say(0.3 <= d0 <= 0.9, "%s A default bone cancellation %.2f (soft tissue film)" % (T, d0))
    say(new["sat"] <= 0.05, "%s A burnt-out share of the figure %.3f (cancellation 0: %.3f)" % (T, new["sat"], old["sat"]))
    say(new["chest"]["sat"] <= 0.10, "%s A chest band burnt out %.3f (cancellation 0: %.3f)" % (T, new["chest"]["sat"], old["chest"]["sat"]))
    for k in BANDS:
        v = new[k]["bone_minus_soft"]
        say(v is not None and v >= 15, "%s A bone still visible in the %s band: median bone - soft = %s grey levels (cancellation 0: %s)" % (T, k, v, old[k]["bone_minus_soft"]))
    say(new["soft_spread"] >= 100, "%s A soft-tissue grey spread p90-p10 %.0f (cancellation 0: %.0f); detail over bone %.1f (%.1f)" % (T, new["soft_spread"], old["soft_spread"], new["grad_bone"], old["grad_bone"]))
    ab, am, af = al(cls_new["bone_cortical"]), al(cls_new["muscle"]), al(cls_new["fat"])
    say(ab <= 0.45 and ab >= 1.5 * am, "%s A per-shell opacity: cortical bone %.3f (was %.3f), muscle %.3f, fat %.3f (was %.3f / %.3f); muscle-fat %.3f (was %.3f)"
        % (T, ab, al(cls["bone_cortical"]), am, af, al(cls["muscle"]), al(cls["fat"]), am - af, al(cls["muscle"]) - al(cls["fat"])))
    say(vis and hid1, "%s A the bone slider shows on the Soft tissue film only (soft %s, combined hidden %s)" % (T, vis, hid1))
    say(abs(after_reset - d0) < 1e-9, "%s A Reset puts the cancellation back to %.2f (%.2f)" % (T, d0, after_reset))


CINE_HOOK = r"""() => { const I = NMSKImaging, vs = I.views(); window.__q420 = {ev: [], t0: performance.now()};
  Object.values(vs).forEach(v => { if (!v.ctx) return; if (!v.ctx.__q420o) v.ctx.__q420o = v.ctx.putImageData.bind(v.ctx); const o = v.ctx.__q420o;
    v.ctx.putImageData = function (d, x, y) { let h = 0; const a = d.data; for (let i = 0; i < a.length; i += 4 * 97) h = (h * 31 + a[i]) | 0;
      let nz = 0, n = 0; for (let i = 0; i < a.length; i += 4 * 13) { n++; if (a[i] > 24) nz++; }
      const s = I.state(); __q420.ev.push({t: performance.now() - __q420.t0, k: v.key, P: s.P.slice(), h, nz: nz / n}); return o(d, x, y); }; }); }"""
SAMPLE = r"""() => { const r = e => { if (!e) return null; const q = e.getBoundingClientRect(); return [q.left, q.top, q.width, q.height].map(x => Math.round(x)); };
  const s = NMSKImaging.state(), vs = NMSKImaging.views(), cp = document.getElementById('cut-pos');
  let fig = null; try { const b = NMSKQuick.box(); fig = [b.l, b.t, b.r, b.b].map(Math.round); } catch (e) {}
  return {P: s.P.slice(), g: JSON.stringify([r(document.getElementById('img-root')), r(document.getElementById('view')), Object.values(vs).map(v => r(v.wrap))]), fig: fig,
          cut: cp ? +cp.value : null, w: JSON.stringify([s.modality, s.seq, s.win])}; }"""


FIG = "() => { let b = null; try { const q = NMSKQuick.box(); b = [q.l, q.t, q.r, q.b].map(Math.round); } catch (e) {} return {fig: b}; }"


def fig_drift(sm):
    f = [s["fig"] for s in sm if s["fig"]]
    return max((max(abs(a - b) for a, b in zip(x, f[0])) for x in f), default=0)


def run_cine(pg, secs):
    pre = []
    for _ in range(40):
        pre.append(pg.evaluate(FIG)); pg.wait_for_timeout(100)
    run_cine.pre = fig_drift(pre)
    pg.evaluate(CINE_HOOK); pg.evaluate("() => NMSKImaging.set({cine: true})")
    sm, t_end = [], time.time() + secs
    while time.time() < t_end:
        sm.append(pg.evaluate(SAMPLE)); pg.wait_for_timeout(60)
    pg.evaluate("() => NMSKImaging.set({cine: false})")
    return pg.evaluate("() => __q420.ev"), sm, pg.evaluate("() => NMSKImaging.cineStats ? NMSKImaging.cineStats() : null")


def open_pane(pg, via_sheet):
    if via_sheet:
        pg.evaluate(F.grp("imaging")); pg.wait_for_timeout(900)
    if not pg.evaluate("() => { const b = document.getElementById('t-imaging'); if (b && b.offsetParent) { b.click(); return true; } return false; }"):
        pg.evaluate("() => NMSKImaging.open()")
    pg.wait_for_function("NMSKImaging.state().open && NMSKImaging.views().cut.labels.length > 0", timeout=240000)
    pg.wait_for_timeout(1500)


def part_b(pg, T, secs=16):
    open_pane(pg, False)
    vis = pg.evaluate("() => { const s = NMSKImaging.state(); return s.layout === 'mpr' ? ['cut','ax','co','sa'] : [s.active]; }")
    for mod, act in (("ct", "cut"), ("ct", "ax"), ("mr", "ax"), ("mr", "cut")):
        pg.evaluate("([m, a]) => NMSKImaging.set({modality: m, active: a})", [mod, act]); pg.wait_for_timeout(1500)
        pg.evaluate("() => NMSKImaging.idle()")
        vis = pg.evaluate("() => { const s = NMSKImaging.state(); return s.layout === 'mpr' ? ['cut','ax','co','sa'] : [s.active]; }")
        ev, sm, st = run_cine(pg, secs)
        a = [e for e in ev if e["k"] == act]
        a = [e for i, e in enumerate(a) if i == 0 or e["h"] != a[i - 1]["h"]]          # the same frame put twice (end of slab + done) is one frame
        steps = [math.dist(a[i]["P"], a[i - 1]["P"]) for i in range(1, len(a))]
        L = "%s B cine %s, %s view active" % (T, mod.upper(), act)
        say(len(a) >= 2, "%s: %d frames drawn in %d s (the rate is this machine's software rendering, ~0.45 s per sub-slice)" % (L, len(a), secs))
        say(not steps or max(steps) <= STEP_MM + 0.05, "%s: largest step between drawn frames %.2f mm (one step %.0f mm); steps %s" % (L, max(steps) if steps else 0, STEP_MM, sorted(set(round(x, 1) for x in steps))))
        say(len(set(s["g"] for s in sm)) == 1, "%s: pane / panes / 3-D canvas unchanged over %d samples (%d distinct)" % (L, len(sm), len(set(s["g"] for s in sm))))
        fd = fig_drift(sm)
        say(fd <= max(2, run_cine.pre + 1), "%s: figure box drift %d px during the run (%d px in 4 s before it, cine off)" % (L, fd, run_cine.pre))
        say(not [e for e in a if e["nz"] < 0.01], "%s: no blank frame (%d of %d)" % (L, len([e for e in a if e["nz"] < 0.01]), len(a)))
        say(len(set(s["w"] for s in sm)) == 1, "%s: modality / window unchanged" % L)
        moved = {k: len(set(e["h"] for e in ev if e["k"] == k)) for k in vis if k != act}
        # a view whose plane the point does not move through draws the same image (or is not redrawn at all)
        n_act = pg.evaluate("(a) => NMSKImaging.views()[a].spec ? NMSKImaging.views()[a].spec.n : null", act)
        fixed = [k for k in vis if k != act and (k == "cut" or abs(sum(x * y for x, y in zip(pg.evaluate("(k) => NMSKImaging.views()[k].spec ? NMSKImaging.views()[k].spec.n : [0,0,0]", k), n_act or [0, 0, 0]))) < 1e-3)]
        say(all(moved.get(k, 0) <= 1 for k in fixed), "%s: views the plane does not move through keep their image %s (distinct images %s)" % (L, fixed, moved))
        if act == "cut":
            cuts = [s["cut"] for s in sm if s["cut"] is not None]
            d = sorted(set(round(abs(cuts[i] - cuts[i - 1]), 1) for i in range(1, len(cuts))) - {0.0})
            say(bool(d) and max(d) <= STEP_MM + 0.51, "%s: the 3-D cut plane moves with the view, per sample %s mm" % (L, d))
        if st:
            say(st["maxStep"] <= STEP_MM + 1e-6, "%s: cine stats %s" % (L, json.dumps(st)))
    part_t(pg, T, opened=True)


def part_t(pg, T, opened=False):
    if not opened:
        open_pane(pg, False)
    # the turn at the end of the body: start 6 mm from the lower end (the axial view's normal points down), axial view
    pg.evaluate("""() => { const g = NMSKImaging.geo().bodyBox, s = NMSKImaging.state(); NMSKImaging.set({modality: 'ct', active: 'ax'});
        NMSKImaging.set({P: [s.P[0], g.lo[1] - 15 + 3, s.P[2]]}); }""")
    pg.wait_for_timeout(1500); pg.evaluate("() => NMSKImaging.idle()")
    ev, sm, st = run_cine(pg, 18)
    a = [e for e in ev if e["k"] == "ax"]
    a = [e for i, e in enumerate(a) if i == 0 or e["h"] != a[i - 1]["h"] or e["P"] != a[i - 1]["P"]]   # beyond the feet every slice is air: same picture, new position
    ys = [e["P"][1] for e in a]
    dif = [round(ys[i] - ys[i - 1], 2) for i in range(1, len(ys))]
    stand = sum(1 for x in dif if abs(x) < 1e-6)
    say(st is not None and st["turns"] >= 1 and stand == 0 and dif and max(abs(x) for x in dif) <= STEP_MM + 0.05,
        "%s B cine turn at the end of the body: turns %s, standing frames %d, y steps %s" % (T, st and st["turns"], stand, dif[:14]))
    pg.evaluate("() => NMSKImaging.close()"); pg.wait_for_timeout(1200)


def part_c(pg, T, shots, w, h):
    pg.evaluate(F.CLOSE); pg.wait_for_timeout(600)
    open_pane(pg, True)
    st = pg.evaluate("""() => { const rs = document.getElementById('rs-box'), root = document.getElementById('img-root');
        return {sheet: NMSKGroups.isOpen(), inPane: !!(rs && root && root.contains(rs))}; }""")
    m = pg.evaluate(F.MEASURE, F.ALLOW)
    if shots: open(shots / ("q420_combo_%s_%dx%d.png" % (T.split()[0], w, h)), "wb").write(pg.screenshot())
    vw, vh = m["vw"], m["vh"]
    ar = lambda p: max(0, min(p["r"], vw) - max(p["l"], 0)) * max(0, min(p["b"], vh) - max(p["t"], 0))
    big = [p["s"] for p in m["ps"] if not p["allow"] and ar(p) > 0.08 * vw * vh]
    area = sum(ar(p) for p in m["ps"] if not p["allow"]) / (vw * vh)
    L = "%s C Imaging sheet + CT/MRI" % T
    say(not st["sheet"], "%s: the sheet closed when the pane opened (open sheet: %s)" % (L, st["sheet"]))
    say(st["inPane"], "%s: the model-style box is in the pane" % L)
    say(len(big) <= 1, "%s: large boxes open %s (box area %.0f %% of the screen)" % (L, big, 100 * area))
    hits = [p["s"] for p in m["ps"] if p["hit"]]
    say(not hits and (m["figOut"] is None or m["figOut"] <= 0.05), "%s: figure window intact (boxes in it %s, figure outside / covered %s)" % (L, hits, m["figOut"]))
    ok = pg.evaluate("""() => { const sec = document.getElementById('img-model-sec'); if (sec) sec.open = true;
        const b = document.querySelector('#img-root #rs-xray'); if (!b) return 'no button'; b.click(); return NMSKRenderStyle.mode(); }""")
    pg.wait_for_timeout(1200)
    say(ok == "xray", "%s: X-ray pressed in the pane draws the model as %s" % (L, ok))
    pg.evaluate("() => NMSKRenderStyle.set('colour')"); pg.wait_for_timeout(600)
    pg.evaluate("() => NMSKImaging.close()"); pg.wait_for_timeout(1200)
    back = pg.evaluate("""() => { const rs = document.getElementById('rs-box'), sh = document.getElementById('q301-sheet');
        return {sheet: NMSKGroups.isOpen(), inSheet: !!(rs && sh && !sh.hidden && sh.contains(rs))}; }""")
    say(back["sheet"] == "imaging" and back["inSheet"], "%s: closing the pane reopens the Imaging sheet with the box in it %s" % (L, back))
    pg.evaluate(F.CLOSE); pg.wait_for_timeout(400)


def main():
    a = sys.argv[1:]
    parts = a[a.index("--parts") + 1] if "--parts" in a else "abc"
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    sizes = []
    if "--sizes" in a:
        i = a.index("--sizes") + 1
        while i < len(a) and not a[i].startswith("--"):
            sizes.append(tuple(map(int, a[i].split("x")))); i += 1
    skip = {a[a.index(k) + 1] for k in ("--parts", "--shots") if k in a}
    pages = [Path(x) for x in a if x not in skip and Path(x).is_dir()]
    with sync_playwright() as pl:
        for src in pages:
            d = Q.page_copy(src, False)
            runs = []
            if "a" in parts: runs.append(("a", (1400, 1000)))
            if "b" in parts: runs += [("b", s) for s in (sizes or [(1400, 800), (390, 844)])]
            if "t" in parts and "b" not in parts: runs += [("t", s) for s in (sizes or [(1400, 800)])]
            if "c" in parts: runs += [("c", s) for s in (sizes or [(1400, 800), (1100, 700), (820, 1180), (390, 844), (844, 390)])]
            for part, (w, h) in runs:
                T = "%s %dx%d" % (src.name, w, h)
                n0 = len(Q.V.ERRS)
                srv, b, pg = Q.V.open_page(pl, d, w, h)
                try:
                    boot(pg)
                    {"a": lambda: part_a(pg, T, shots), "b": lambda: part_b(pg, T), "c": lambda: part_c(pg, T, shots, w, h), "t": lambda: part_t(pg, T)}[part]()
                    errs = [e for e in Q.V.ERRS[n0:] if e.startswith("page error")]
                    say(not errs, "%s %s no page errors %s" % (T, part.upper(), errs[:2]))
                except Exception as e:
                    say(False, "%s %s crashed: %s" % (T, part.upper(), str(e)[:300]))
                finally:
                    b.close(); srv.terminate()
            shutil.rmtree(d, ignore_errors=True)
    print("Q420_IMAGING_FAIL %d" % len(FAILS) if FAILS else "Q420_IMAGING_OK")
    for f in FAILS:
        print("   ", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
