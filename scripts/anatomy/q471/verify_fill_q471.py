"""Q471: CT / MRI -- fill the organs or leave them empty (outline only), like the Cut panel's Fill cross-section.

Owner, 2026-12-18 (translated): "In MRI/CT mode and the like -- it must be possible, like in CUT, to have fill, and to leave the organs
'empty'." Checked on each page at 1400x800 and 390x844, CT and MRI, on the active view's own pixels (the image canvas, before scaling):
  * default: the Fill button reads on, nothing is emptied (no mask), the image is the computed one;
  * Fill off (the button, a real click): for every structure, the pixels with all four neighbours in the same structure (interior) equal
    the image's empty value (what the window shows outside the body), its contour pixels and everything else equal the filled image;
    a big organ / muscle of the slice has an interior of >= 50 px and keeps its contour;
  * by group: everything outline except Bone -> every bone pixel equals the filled image, a muscle's interior is empty;
  * one structure: "One structure: tap it" + a tap on the big structure switches it alone;
  * Fill on again -> every pixel equals the original exactly;
  * Undo / Redo (NMSKHistory) put the outline state back and forth; the saved PNG (NMSKSave intercepted) shows the empty interior and
    the state is unchanged by saving; the library provider's get() carries the fill state;
  * phone: the fill buttons are >= 40 px when the controls are shown; no page errors.
  python3 scripts/anatomy/q471/verify_fill_q471.py PAGE_DIR [PAGE_DIR ...] [--sizes WxH ...]  -> Q471_FILL_OK / Q471_FILL_FAIL n
  (run behind `flock /tmp/nmsk_browser.lock`)
"""
import sys, shutil
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q321")); sys.path.insert(0, str(HERE.parent / "q410")); sys.path.insert(0, str(HERE.parent / "q420"))
import verify_quickcard_q321 as Q
import verify_imaging_q420 as I
from playwright.sync_api import sync_playwright

FAILS = []


def say(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)


JS = r"""
window.__q471 = {
  grp(k) {
    if (/^bone_|^marrow|^cartilage$|^tooth$|^disc$/.test(k)) return 'bone';
    if (k === 'muscle') return 'mus';
    return 'x';
  },
  v() { const s = NMSKImaging.state(); return NMSKImaging.views()[s.active]; },
  snap() { const v = this.v(), d = v.imgData.data, g = new Uint8Array(v.W * v.H); for (let k = 0; k < g.length; k++) g[k] = d[k * 4]; return g; },
  keep(name) { (window.__q471o = window.__q471o || {})[name] = this.snap(); },
  bg(name) {
    const v = this.v(), o = window.__q471o[name], C = NMSKImaging.C(), lab = v.labels[v.mid], cnt = {};
    for (let k = 0; k < o.length; k++) if (v.sid[k] === 65535 && lab[k] === C.ids.air) cnt[o[k]] = (cnt[o[k]] || 0) + 1;
    let best = null, bn = 0; Object.keys(cnt).forEach(function (g) { if (cnt[g] > bn) { bn = cnt[g]; best = +g; } });
    return {bg: best, n: bn};
  },
  interior(v, k) { const s = v.sid[k], W = v.W, H = v.H, x = k % W, y = (k - x) / W;
    return !((x > 0 && v.sid[k - 1] !== s) || (x < W - 1 && v.sid[k + 1] !== s) || (y > 0 && v.sid[k - W] !== s) || (y < H - 1 && v.sid[k + W] !== s)); },
  big() {   // the largest organ / muscle structure of the slice by interior pixels
    const v = this.v(), geo = NMSKImaging.geo(), area = {}, inn = {};
    for (let k = 0; k < v.sid.length; k++) { const s = v.sid[k]; if (s >= geo.n) continue; area[s] = (area[s] || 0) + 1; if (this.interior(v, k)) inn[s] = (inn[s] || 0) + 1; }
    let best = -1, bn = 0;
    Object.keys(inn).forEach(function (s) { const c = NMSKImaging.classOf(+s); if (/^(liver|kidney|spleen|muscle|heart|gi_tract|solid_organ)$/.test(c) && inn[s] > bn) { bn = inn[s]; best = +s; } });
    if (best < 0) return null;
    let deep = -1, dd = -1; const W = v.W;
    for (let k = 0; k < v.sid.length; k++) if (v.sid[k] === best) {   // deepest interior pixel (Chebyshev distance to another label, capped)
      const x = k % W, y = (k - x) / W; let r = 0;
      for (r = 1; r < 40; r++) { let ok = true; for (let t = -r; t <= r && ok; t++) { const a = [[x + t, y - r], [x + t, y + r], [x - r, y + t], [x + r, y + t]];
        for (const p of a) { if (p[0] < 0 || p[1] < 0 || p[0] >= W || p[1] >= v.H || v.sid[p[1] * W + p[0]] !== best) { ok = false; break; } } } if (!ok) break; }
      if (r > dd) { dd = r; deep = k; } }
    return {sid: best, rec: geo.recs[best].id, name: geo.names[best], cls: NMSKImaging.classOf(best), interior: bn, area: area[best], deep: deep, depth: dd, W: v.W};
  },
  // emptyFn(sid) -> should this structure's interior be empty
  check(name, mode, keepSid) {
    const v = this.v(), o = window.__q471o[name], g = this.snap(), geo = NMSKImaging.geo(), bgv = this.bg(name).bg, self = this, memo = {};
    function emp(s) { if (s >= geo.n) return false; if (memo[s] !== undefined) return memo[s];
      const c = NMSKImaging.classOf(s) || ''; let e = mode === 'all' ? true : mode === 'none' ? false : mode === 'nobone' ? self.grp(c) !== 'bone' : mode === 'one' ? s === keepSid : false;
      return (memo[s] = e); }
    let badIn = 0, badOut = 0, nIn = 0, boneSame = 0, boneN = 0, contour = 0;
    for (let k = 0; k < g.length; k++) {
      const s = v.sid[k], e = emp(s) && this.interior(v, k);
      if (e) { nIn++; if (g[k] !== bgv) badIn++; } else { if (g[k] !== o[k]) badOut++; if (s < geo.n && emp(s)) contour++; }
      if (s < geo.n && this.grp(NMSKImaging.classOf(s) || '') === 'bone') { boneN++; if (g[k] === o[k]) boneSame++; }
    }
    return {nIn: nIn, badIn: badIn, badOut: badOut, contour: contour, bg: bgv, boneN: boneN, boneSame: boneSame, emptyN: v.emptyN || 0, mask: !!v.empty};
  },
  bigCheck(name, b) { const v = this.v(), o = window.__q471o[name], g = this.snap(), bgv = this.bg(name).bg; let inn = 0, innBg = 0, ct = 0, ctSame = 0;
    for (let k = 0; k < g.length; k++) if (v.sid[k] === b.sid) { if (this.interior(v, k)) { inn++; if (g[k] === bgv) innBg++; } else { ct++; if (g[k] === o[k]) ctSame++; } }
    return {inn: inn, innBg: innBg, ct: ct, ctSame: ctSame, deepWas: o[b.deep], deepNow: g[b.deep], bg: bgv}; },
  same(name) { const o = window.__q471o[name], g = this.snap(); let d = 0; for (let k = 0; k < g.length; k++) if (g[k] !== o[k]) d++; return d; },
  screenOf(k) { const v = this.v(), r = v.wrap.getBoundingClientRect(), b = v.box, x = k % v.W, y = (k - x) / v.W;
    return [r.left + b.x + (x + 0.5) / v.W * b.s, r.top + b.y + (y + 0.5) / v.H * b.s]; },
  png(k) { return new Promise(function (res) {
    const old = window.NMSKSave; window.NMSKSave = function (blob, nm) { window.NMSKSave = old;
      createImageBitmap(blob).then(function (bm) { const c = document.createElement('canvas'); c.width = bm.width; c.height = bm.height; const x = c.getContext('2d'); x.drawImage(bm, 0, 0);
        const v = __q471.v(), px = k % v.W, py = (k - px) / v.W, sx = Math.floor((px + 0.5) / v.W * bm.width), sy = Math.floor((py + 0.5) / v.H * bm.height);
        res({name: nm, w: bm.width, val: x.getImageData(sx, sy, 1, 1).data[0]}); }); };
    const b = Array.from(document.querySelectorAll('#img-root button')).filter(function (q) { return q.textContent === 'PNG'; })[0]; if (b) b.click(); else res(null); }); }
};
"""


def idle(pg, ms=900):
    pg.wait_for_timeout(ms); pg.evaluate("() => NMSKImaging.idle()"); pg.wait_for_timeout(300)


def run(pg, T, w, h):
    I.open_pane(pg, False)
    pg.evaluate(JS)
    phone = w < 520
    if pg.evaluate("() => document.getElementById('img-root').classList.contains('ctl-off')"):
        pg.click("#img-ctlbtn"); pg.wait_for_timeout(600)
    pg.evaluate("() => { const s = document.getElementById('img-fill-sec'); if (s) s.open = true; }"); pg.wait_for_timeout(500)
    sz = pg.evaluate("""() => Array.from(document.querySelectorAll('#img-root button.img-fb')).map(b => { const r = b.getBoundingClientRect(); return [b.textContent, Math.round(r.width), Math.round(r.height)]; })""")
    say(len(sz) == 9, "%s: 9 fill buttons (all, 7 groups, one structure): %s" % (T, [s[0] for s in sz]))
    if phone:
        small = [s for s in sz if s[1] < 40 or s[2] < 40]
        say(not small, "%s: phone fill buttons >= 40 px %s" % (T, small[:3]))
    for mod in ("ct", "mr"):
        L = "%s %s" % (T, mod.upper())
        pg.evaluate("(m) => NMSKImaging.set({modality: m})", mod); idle(pg, 1500)
        pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit()"); pg.wait_for_timeout(800)   # the modality is its own step
        st = pg.evaluate("() => ({fill: NMSKImaging.state().fill, pressed: document.getElementById('img-fill').getAttribute('aria-pressed'), mask: !!__q471.v().empty})")
        say(st["pressed"] == "true" and not st["mask"] and all(v == 1 for v in st["fill"]["groups"].values()), "%s: default = filled (button %s, no empty mask)" % (L, st["pressed"]))
        pg.evaluate("() => __q471.keep('o')")
        b = pg.evaluate("() => __q471.big()")
        say(b is not None and b["interior"] >= 50, "%s: big structure of the slice %s" % (L, b and {k: b[k] for k in ("name", "cls", "interior", "area", "depth")}))
        bg = pg.evaluate("() => __q471.bg('o')")
        say(bg["n"] > 100, "%s: outside-the-body value of this window %s (%d px)" % (L, bg["bg"], bg["n"]))
        pg.click("#img-fill"); idle(pg, 400)
        c = pg.evaluate("() => __q471.check('o', 'all')")
        say(c["mask"] and c["nIn"] > 500 and c["badIn"] == 0 and c["badOut"] == 0 and c["contour"] > 100,
            "%s: Fill off -> %d interior px = empty value %s (bad %d), %d contour px and the rest unchanged (bad %d)" % (L, c["nIn"], c["bg"], c["badIn"], c["contour"], c["badOut"]))
        if b:
            bc = pg.evaluate("(b) => __q471.bigCheck('o', b)", b)
            say(bc["inn"] == b["interior"] and bc["innBg"] == bc["inn"] and bc["ct"] > 0 and bc["ctSame"] == bc["ct"] and (bc["deepWas"] != bc["bg"]),
                "%s: %s interior %d/%d px empty, contour %d/%d px as filled; deep pixel %s -> %s" % (L, b["name"], bc["innBg"], bc["inn"], bc["ctSame"], bc["ct"], bc["deepWas"], bc["deepNow"]))
            pn = pg.evaluate("(k) => __q471.png(k)", b["deep"])
            st2 = pg.evaluate("() => NMSKImaging.state().fill")
            say(pn is not None and abs(pn["val"] - bc["bg"]) <= 3 and all(v == 0 for v in st2["groups"].values()),
                "%s: saved PNG %s shows the empty interior (%s vs %s) and the state is kept" % (L, pn and pn["name"], pn and pn["val"], bc["bg"]))
        lib = pg.evaluate("() => NMSKImaging.state().fill")
        say(lib and all(v == 0 for v in lib["groups"].values()), "%s: state carries the outline choice" % L)
        # Undo / Redo
        pg.wait_for_timeout(1200)
        pg.evaluate("() => NMSKHistory.commit && NMSKHistory.commit()"); pg.wait_for_timeout(600)
        pg.evaluate("() => NMSKHistory.undo()"); idle(pg, 600)
        u = pg.evaluate("() => ({pressed: document.getElementById('img-fill').getAttribute('aria-pressed'), diff: __q471.same('o')})")
        say(u["pressed"] == "true" and u["diff"] == 0, "%s: Undo -> filled again, %d px differ from the original" % (L, u["diff"]))
        pg.evaluate("() => NMSKHistory.redo()"); idle(pg, 600)
        r = pg.evaluate("() => __q471.check('o', 'all')")
        say(r["badIn"] == 0 and r["badOut"] == 0 and r["nIn"] > 500, "%s: Redo -> outline only again (interior %d, bad %d/%d)" % (L, r["nIn"], r["badIn"], r["badOut"]))
        # by group: bone filled, all else outline
        pg.click("[data-fg=bone]"); idle(pg, 400)
        g = pg.evaluate("() => __q471.check('o', 'nobone')")
        say(g["badIn"] == 0 and g["badOut"] == 0 and g["boneN"] > 0 and g["boneSame"] == g["boneN"] and g["nIn"] > 300,
            "%s: Bone filled, the rest outline -> bone %d/%d px as filled, %d interior px empty (bad %d/%d)" % (L, g["boneSame"], g["boneN"], g["nIn"], g["badIn"], g["badOut"]))
        # back to filled (mixed -> on)
        pg.click("#img-fill"); idle(pg, 400)
        d = pg.evaluate("() => ({pressed: document.getElementById('img-fill').getAttribute('aria-pressed'), diff: __q471.same('o'), mask: !!__q471.v().empty})")
        say(d["pressed"] == "true" and d["diff"] == 0 and not d["mask"], "%s: Fill on again -> exactly the original pixels (%d differ)" % (L, d["diff"]))
        # one structure, picked in the image
        if b:
            pg.click("#img-root .img-fb:has-text('One structure')"); pg.wait_for_timeout(300)
            xy = pg.evaluate("(k) => __q471.screenOf(k)", b["deep"])
            P0 = pg.evaluate("() => NMSKImaging.state().P")
            pg.mouse.click(xy[0], xy[1]); idle(pg, 500)
            o1 = pg.evaluate("(s) => __q471.check('o', 'one', s)", b["sid"])
            P1 = pg.evaluate("() => NMSKImaging.state().P")
            say(o1["badIn"] == 0 and o1["badOut"] == 0 and o1["nIn"] == b["interior"] and P0 == P1,
                "%s: tap on %s -> only it is outline (%d px empty, bad %d/%d), crosshair kept %s" % (L, b["name"], o1["nIn"], o1["badIn"], o1["badOut"], P0 == P1))
            pg.click("#img-fill"); idle(pg, 300)
            if pg.evaluate("() => document.getElementById('img-fill').getAttribute('aria-pressed')") != "true":
                pg.click("#img-fill"); idle(pg, 300)
            say(pg.evaluate("() => __q471.same('o')") == 0, "%s: reset to filled -> original pixels" % L)


def main():
    a = sys.argv[1:]
    sizes = []
    if "--sizes" in a:
        i = a.index("--sizes") + 1
        while i < len(a) and not a[i].startswith("--"):
            sizes.append(tuple(map(int, a[i].split("x")))); i += 1
    pages = [Path(x) for x in a if Path(x).is_dir()]
    with sync_playwright() as pl:
        for src in pages:
            d = Q.page_copy(src, False)
            for (w, h) in (sizes or [(1400, 800), (390, 844)]):
                T = "%s %dx%d" % (src.name, w, h)
                n0 = len(Q.V.ERRS)
                srv, b, pg = Q.V.open_page(pl, d, w, h)
                try:
                    I.boot(pg)
                    run(pg, T, w, h)
                    errs = [e for e in Q.V.ERRS[n0:] if e.startswith("page error")]
                    say(not errs, "%s no page errors %s" % (T, errs[:2]))
                except Exception as e:
                    say(False, "%s crashed: %s" % (T, str(e)[:300]))
                finally:
                    b.close(); srv.terminate()
            shutil.rmtree(d, ignore_errors=True)
    print("Q471_FILL_FAIL %d" % len(FAILS) if FAILS else "Q471_FILL_OK")
    for f in FAILS:
        print("   ", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
