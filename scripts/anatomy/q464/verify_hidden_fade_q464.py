#!/usr/bin/env python3
"""Q464: real headless-Chromium check of the two Base pages (1400x800 and 390x844).

A  superseded shapes are REMOVED, not hidden: the page's own table (NMSKSuperseded) names, per page, the shapes replaced by a corrected
   version of the same structure (Base F 13 = 8 replaced + 5 deleted by Q506 and kept deleted by Q508, Base M 0); each replacing id is on the page; none of them is drawn, counted as hidden, found by
   the search (shared matcher and the list box), selectable (markIds), offered to add-ons (geometry null) or brought back by Show
   everything; everything the page still hides at load is in the table's 'withheld' list (deliberate: variant only, since Q506) and
   the chip says so; the pose rig still covers the page (count = page order).
B  the fade is honest: with the others faded at transparency T in {30, 50, 70, 90} %, the opacity the scene gives a bone, a cartilage, a
   muscle, a nerve and an artery (and skin, viscera) is exactly 1 - T/100 (no class floor, no layer cap, no fixed 0.18); the value reaches
   the GPU (uAlpha uniform recorded during a frame); the figure's pixels change monotonically with T; the same after Delete + Insert and
   after the selection changes; a structure faded by itself (F key / the card's Fade) is at the same level; the fade box shows
   'שקיפות האחרים' with slider, number box and output agreeing; the bone floor is off by default.
C  emphasise a system vs keep whole: marked femur + marked femoral nerve; 'emphasise bones' -> femur full, the marked nerve, the unmarked
   tibia, an unmarked nerve and a muscle all at T; 'keep nerves whole' (others faded) -> femur and both nerves full, tibia and muscle at T;
   both -> femur + nerves full, tibia + muscle at T; one Undo step each; carried by the snapshot and a saved set.

    python3 scripts/anatomy/q464/verify_hidden_fade_q464.py PAGE_DIR [PAGE_DIR ...] [--sizes 1400x800,390x844]
Prints OK / FAIL lines and Q464_OK or Q464_FAIL n.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (serve / route / wait_ready)
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
REC = """() => { const P = WebGLRenderingContext.prototype; if (P.__q464) return; P.__q464 = 1; const f = P.uniform1f;
  P.uniform1f = function (loc, v) { if (window.__q464rec) window.__q464rec.push(Math.round(v * 1000) / 1000); return f.call(this, loc, v); }; }"""
CLS = {"bone": "femur_r", "cartilage": "costal_cartilage_r", "muscle": "biceps_brachii_r", "nerve": "sciatic_n_r",
       "artery": "zan_deep_femoral_artery_r", "viscera": "zan_liver", "skin": None}


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def near(a, b, t=0.004):
    return a is not None and b is not None and abs(a - b) <= t


def run(pl, d: Path, w: int, h: int):
    phone = w <= 460
    tag = f"{d.name} {w}x{h}"
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    ctx.add_init_script(REC.replace("() => {", "(() => {", 1) + ")();")
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    html = sorted(d.glob("atlas_viewer*.html"))[0]
    ev = pg.evaluate
    try:
        pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKSelectCtl && window.__q464 && window.__q300dbg && window.NMSKShowAll", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=60000)
            ev("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            pass
        Q.wait_ready(pg)
        ev("() => { try { localStorage.clear(); } catch (e) {} }")

        # ---------------- A ----------------
        A = ev("""() => { const sup = window.__q464.superseded(), ids = Object.keys(sup), api = window.__q339 ? window.__q339.api() : null;
          const man = window.__ANATOMY_MANIFEST__.meshes, have = new Set(man.map(m => m.id)), v = window.__viewerState();
          const hiddenIds = []; const out = {n: ids.length, byOk: ids.every(k => sup[k].by.every(x => have.has(x))), hidden: v.hidden};
          const C = NMSKSelectCtl; out.markable = C.markIds(ids, true, true, true); C.clear && C.clear();
          out.q298 = (window.NMSKQ298 && NMSKQ298.ready()) ? ids.filter(k => NMSKQ298.filter(man.find(m => m.id === k).name.replace(/\\s*\\(.*$/, '')).indexOf(k) >= 0) : [];
          out.alphas = ids.map(k => window.__q464.alpha(k)).filter(x => x !== null).length;
          out.names = ids.map(k => man.find(m => m.id === k).name);
          out.rig = (() => { try { return window.__poseApi.rig().count; } catch (e) { return null; } })(); out.pageN = man.length;
          out.listN = parseInt((document.getElementById('search') || {}).placeholder.replace(/\\D+/g, ' ').trim().split(' ')[0] || '0', 10);
          return out; }""")
        page = "f" if "female" in d.name else "m"
        say(A["n"] == (13 if page == "f" else 0) and A["byOk"], f"[{tag}] A superseded on this page: {A['n']} ({A['names']}); every replacing id present {A['byOk']}")
        say(A["markable"] == 0 and not A["q298"] and A["alphas"] == 0, f"[{tag}] A they cannot be selected ({A['markable']}), searched ({A['q298']}) or reached by id ({A['alphas']})")
        say(A["listN"] == A["pageN"] - A["n"], f"[{tag}] A the search box counts {A['listN']} structures = {A['pageN']} - {A['n']} removed")
        say(A["rig"] in (None, A["pageN"]), f"[{tag}] A the pose rig still covers the page order ({A['rig']} / {A['pageN']})")
        # the list box search for one removed name
        if page == "f":
            ev("() => { const s = document.getElementById('search'); s.value = 'Mammary gland'; s.dispatchEvent(new Event('input', {bubbles: true})); }"); pg.wait_for_timeout(600)
            rows = ev("() => Array.from(document.querySelectorAll('#list li, #list .row, #list [data-id]')).map(e => e.textContent.trim()).slice(0, 20)")
            say(not any("Mammary gland: lobes" in r for r in rows), f"[{tag}] A the list search 'Mammary gland' does not offer the removed HRA lobes ({rows[:4]})")
            ev("() => { const s = document.getElementById('search'); s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); }")
        ad = ev("""() => { const api = window.__q339 ? window.__q339.api() : null; if (!api) return null; const L = api.list();
          const ids = Object.keys(window.__q464.superseded()); return L.filter(r => ids.indexOf(r.id.replace('~superseded~', '')) >= 0 && r.id.indexOf('~superseded~') === 0).map(r => [api.geometry(r.i), api.visible(r.i)]).filter(x => x[0] || x[1]).length; }""")
        say(ad in (None, 0), f"[{tag}] A add-ons get no geometry and no visibility for them ({ad})")
        W = ev("""() => { const v = window.__viewerState(), man = window.__ANATOMY_MANIFEST__.meshes, hd = man.filter(m => window.NMSKVariants ? NMSKVariants.hdAtLoad(m.id, !!m.hd) : m.hd).map(m => m.id), sup = window.__q464.superseded();
          const kept = hd.filter(k => !sup[k]); return {hidden: v.hidden, kept: kept, unexplained: kept.filter(k => !NMSKSuperseded.withheld(k)),
            kinds: kept.map(k => (NMSKSuperseded.withheld(k) || {}).kind)}; }""")
        say(W["hidden"] == len(W["kept"]) and not W["unexplained"], f"[{tag}] A hidden at load {W['hidden']} = only deliberate ones {sorted(set(W['kinds']))} (unexplained {W['unexplained']})")
        chip = ev("() => { const c = document.querySelector('#sa-bar .sa-chip[data-sa=hideone] .sa-t'); return c ? {t: c.textContent, title: c.title} : null; }")
        if W["hidden"]:
            say(chip is not None and "בטעינה" in chip["t"] and "לא את/ה" in chip["title"] and ("rule-based" in chip["title"]) and (page == "m" or "נמחקו מהעמוד 13" in chip["title"]),
                f"[{tag}] A the chip names the page's own reasons ({chip and chip['title'][:150]})")
        ev("() => NMSKShowAll.clearAll()"); pg.wait_for_timeout(400)
        back = ev("() => ({hidden: window.__viewerState().hidden, drawn: Object.keys(window.__q464.superseded()).map(k => window.__q464.alpha('~superseded~' + k)).filter(x => x && x.a > 0).length})")
        say(back["hidden"] == 0 and back["drawn"] == 0, f"[{tag}] A Show everything brings back the withheld ones only, never a removed shape ({back})")

        # ---------------- B ----------------
        ev("() => { window.__q300dbg.allOn(); }"); pg.wait_for_timeout(500)
        skin = ev("() => { const m = window.__ANATOMY_MANIFEST__.meshes.find(x => x.sys === 'skin' && /thigh|abdomen|pectoral/i.test(x.id)); return m ? m.id : null; }")
        vis_id = ev("() => { const m = window.__ANATOMY_MANIFEST__.meshes.find(x => x.id === 'zan_liver' || /liver/.test(x.id)); return m ? m.id : null; }")
        cls = dict(CLS); cls["skin"] = skin; cls["viscera"] = vis_id
        fb = ev("""() => { const C = NMSKSelectCtl; return {floor: C.state().floor, fade: C.state().fade}; }""")
        say(near(fb["floor"], 0) and near(fb["fade"], 0.30), f"[{tag}] B defaults: bone floor off ({fb['floor']}), others at 70 % transparency (opacity {fb['fade']})")
        ev("() => { const C = NMSKSelectCtl; C.clear(); C.markIds(['rectus_femoris_r'], true, true, true); C.setGroup('oth', 'fade', true); NMSKHistory.commit(); }")
        pg.wait_for_timeout(500)
        lum = []
        for T in (30, 50, 70, 90):
            ev(f"() => NMSKSelectCtl.setTransparency({T / 100}, true)"); pg.wait_for_timeout(250)
            al = ev("(ids) => Object.fromEntries(Object.entries(ids).map(([k, id]) => [k, id ? window.__q464.alpha(id) : null]))", cls)
            want = round(1 - T / 100, 3)
            okc = {k: (v and near(v["a"], want)) for k, v in al.items() if v}
            say(all(okc.values()) and len(okc) >= 5, f"[{tag}] B T={T} %: every class at opacity {want}: " + ", ".join(f"{k} {v['a'] if v else None}" for k, v in al.items()))
            g = ev("() => { window.__q464rec = []; const px = window.__q300px(8).luma; const u = window.__q464rec; window.__q464rec = null; let s = 0; for (const x of px) s += x; return {m: s / px.length, u: Array.from(new Set(u))}; }")
            lum.append(g["m"])
            say(want in g["u"], f"[{tag}] B T={T} %: the GPU received alpha {want} in a frame (uniforms {sorted(g['u'])[:12]})")
        mono = all(lum[i] < lum[i + 1] for i in range(3)) or all(lum[i] > lum[i + 1] for i in range(3))
        say(mono, f"[{tag}] B the figure's mean luminance moves one way with T: {[round(x, 2) for x in lum]}")
        ev("() => NMSKSelectCtl.setTransparency(0.7, true)")
        box = ev("""() => { NMSKSelectCtl.openPanel && NMSKSelectCtl.openPanel(); const b = document.getElementById('ssp-fade'); if (!b) return null; const q = s => b.querySelector(s);
          return {txt: b.textContent, sl: q('[data-fb="fade"]').value, num: q('[data-fb="fadeN"]').value, out: q('[data-fb="v"]').textContent}; }""")
        say(box is not None and "שקיפות האחרים" in box["txt"] and box["sl"] == "70" and box["num"] == "70" and box["out"].startswith("70"),
            f"[{tag}] B the fade box reads 'שקיפות האחרים' and slider / number / output agree ({box and {k: box[k] for k in ('sl', 'num', 'out')}})")
        # Delete + Insert and a selection change
        ev("() => { NMSKSelectCtl.deleteSelected(); }"); pg.wait_for_timeout(300)
        ev("() => { NMSKSelectCtl.insertBack(); }"); pg.wait_for_timeout(300)
        lv = ev("() => NMSKSelectCtl.state().fade")      # Delete clears the selection by design (Q460); the level must survive it
        ev("() => { const C = NMSKSelectCtl; C.markIds(['rectus_femoris_r'], true, true, true); C.setGroup('oth', 'fade', true); }"); pg.wait_for_timeout(300)
        a1 = ev("(ids) => Object.values(ids).filter(Boolean).map(id => (window.__q464.alpha(id) || {}).a)", cls)
        ev("() => { NMSKSelectCtl.markIds(['gracilis_r'], true, false, true); }"); pg.wait_for_timeout(300)
        a2 = ev("(ids) => Object.values(ids).filter(Boolean).map(id => (window.__q464.alpha(id) || {}).a)", cls)
        say(near(lv, 0.3) and all(near(x, 0.3) for x in a1) and all(near(x, 0.3) for x in a2), f"[{tag}] B after Delete + Insert (level kept {lv}, faded again {a1}) and a selection change {a2}: still 0.3")
        # a structure faded by itself (F key / the card's Fade)
        ev("() => { NMSKSelectCtl.clear(); }"); pg.wait_for_timeout(300)
        ev("() => window.__q300dbg.pick('tibia_r')"); pg.wait_for_timeout(300)
        pg.keyboard.press("f"); pg.wait_for_timeout(300)
        ev("() => window.__q300dbg.pick('femur_r')"); pg.wait_for_timeout(300)
        fk = ev("() => window.__q464.alpha('tibia_r')")
        say(fk is not None and fk["why"] == "faded" and near(fk["a"], 0.3), f"[{tag}] B a structure faded by itself (F key) sits at the same level ({fk})")
        ev("() => window.__q300dbg.pick('tibia_r')"); pg.keyboard.press("f"); pg.wait_for_timeout(200)
        ev("() => window.__q300dbg.pick(null)")

        # ---------------- C ----------------
        def al(ids):
            return ev("(ids) => Object.fromEntries(ids.map(id => [id, ((window.__q464.alpha(id) || {}).a)]))", ids)
        IDS = ["femur_r", "femoral_n_r", "tibia_r", "sciatic_n_r", "biceps_brachii_r"]
        ev("""() => { const C = NMSKSelectCtl; C.clear(); C.keepPreset('none'); C.focusPreset('none'); C.markIds(['femur_r', 'femoral_n_r'], true, true, true); C.setGroup('oth', 'fade', true); NMSKHistory.commit(); }""")
        pg.wait_for_timeout(300)
        h0 = ev("() => NMSKHistory.state ? NMSKHistory.state().undo : null")
        vis = ev("() => { const b = document.getElementById('ssp-focus'); return !!b && !b.hidden && b.tagName === 'DETAILS' && !b.open && b.getClientRects().length > 0; }")
        say(vis, f"[{tag}] C the 'הדגש מערכת' box appears folded once the others are faded ({vis})")
        ev("() => { const b = document.getElementById('ssp-focus'); if (b) b.querySelector('summary').click(); }"); pg.wait_for_timeout(200)
        pressed = ev("() => { const e = document.querySelector('#ssp-focus [data-fpre=\"bones\"]'); if (!e || e.disabled) return false; e.click(); return true; }"); pg.wait_for_timeout(400)
        c1 = al(IDS)
        say(pressed and near(c1["femur_r"], 1) and all(near(c1[k], 0.3) for k in ("femoral_n_r", "tibia_r", "sciatic_n_r", "biceps_brachii_r")),
            f"[{tag}] C 'רק עצמות מסומנות' (pressed {pressed}): marked femur full, marked nerve / unmarked tibia / other nerve / muscle at 0.3 {c1}")
        snap = ev("() => NMSKSelectCtl.snapshot().foc")
        say(snap == ["skeletal"], f"[{tag}] C the undo snapshot carries it ({snap})")
        ev("() => NMSKSelectCtl.save('q464 test')"); ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(300)
        u = ev("() => NMSKSelectCtl.state().foc")
        say(u == [], f"[{tag}] C one Undo step takes it back ({u})")
        ev("() => NMSKSelectCtl.load('q464 test')"); pg.wait_for_timeout(300)
        ld = ev("() => NMSKSelectCtl.state().foc")
        say(ld == ["skeletal"], f"[{tag}] C a saved set brings it back ({ld})")
        ev("() => { const C = NMSKSelectCtl; C.focusPreset('none'); C.setGroup('oth', 'fade', true); C.setKeep('nervous', true); }"); pg.wait_for_timeout(300)
        c2 = al(IDS)
        say(near(c2["femur_r"], 1) and near(c2["femoral_n_r"], 1) and near(c2["sciatic_n_r"], 1) and near(c2["tibia_r"], 0.3) and near(c2["biceps_brachii_r"], 0.3),
            f"[{tag}] C 'keep nerves whole' (others faded): femur + both nerves full, tibia + muscle at 0.3 {c2}")
        ev("() => NMSKSelectCtl.setFocus('skeletal', true)"); pg.wait_for_timeout(300)
        c3 = al(IDS)
        say(near(c3["femur_r"], 1) and near(c3["femoral_n_r"], 1) and near(c3["sciatic_n_r"], 1) and near(c3["tibia_r"], 0.3) and near(c3["biceps_brachii_r"], 0.3),
            f"[{tag}] C both: femur + nerves (kept whole) full, unmarked tibia + muscle at 0.3 {c3}")
        ui = ev("""() => { const b = document.getElementById('ssp-focus'), k = document.getElementById('ssp-keep');
          return {f: !!b && !b.hidden && b.getClientRects().length > 0, chips: b ? b.querySelectorAll('[data-foc]').length : 0, tipF: !!(b && b.querySelector('.nmsk-tip, .sskp-n')),
                  k: !!k && !k.hidden, tipK: !!(k && k.querySelector('.nmsk-tip, .sskp-n'))}; }""")
        say(ui["f"] and ui["chips"] >= 8 and ui["tipF"] and ui["k"] and ui["tipK"], f"[{tag}] C both boxes shown, each with its one-line explanation ({ui})")
        ev("() => { const C = NMSKSelectCtl; C.keepPreset('none'); C.focusPreset('none'); C.clear(); }")
        say(not errs, f"[{tag}] no page errors ({errs[:2]})")
    except Exception as e:  # noqa: BLE001
        say(False, f"[{tag}] exception {type(e).__name__}: {str(e)[:300]}")
    finally:
        try:
            b.close()
        finally:
            srv.terminate()


def main():
    dirs = [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
    sizes = [(1400, 800), (390, 844)]
    for a in sys.argv[1:]:
        if a.startswith("--sizes="):
            sizes = [tuple(int(v) for v in s.split("x")) for s in a.split("=", 1)[1].split(",")]
    with sync_playwright() as pl:
        for d in dirs:
            for w, h in sizes:
                run(pl, d, w, h)
    print("Q464_OK" if not BAD else f"Q464_FAIL {len(BAD)}", flush=True)
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
