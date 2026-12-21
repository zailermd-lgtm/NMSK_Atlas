#!/usr/bin/env python3
"""Q474: "show the patient the knee MCL" in three taps, on the two Base pages (real headless Chromium, real clicks / taps).

Owner (2026-12-21, translated): "Yesterday I tried to show a patient the MCL of the knee -- and I could not. It must be easy and accessible:
go up in Search, mark the tissue, click 'Highlight, the other tissues half-transparent' -- and that's it. When needed let me emphasise the
bony structure of the whole knee, and if I want also the sartorius (from the list of adjacent structures)."

Per page and size (1400x800, 390x844; a phone context has touch, taps are real taps), from a FRESH load (new browser context, empty storage):
  0  baseline: the pre-Q474 path with the controls that still exist (mode wall, Search + type, the row's name = fly, the row's tick = select,
     'עמעם אחרים', the 50 % tap of the fade box), counted, reaching the same state -- the number reported as "before";
  1  the Search aliases MCL / LCL / ACL / PCL each return their ligament FIRST (shared matcher and the list row);
  2  <= 3 taps (mode wall, Search + typing "MCL" = one, the row's "הדגש"): exactly one MCL (the row's side) is selected and drawn opaque,
     the Search sheet is closed, the selection box with the Q474 strip is on screen, N other structures are at the faded level 0.5 (read
     from the page's own per-structure alpha), the fade level is 50 % transparency, the camera moved onto the ligament;
  3  1 tap: + knee skeleton (femur, patella, tibia, fibula, knee articular cartilage of the same side -- whichever the page has) all opaque,
     the fade unchanged, the MCL still the only one in the selection colour;
  4  1 tap: + sartorius from the strip's adjacency list (it must be in the page's own measured adjacency); the fade unchanged; one tap on
     its chip x removes it again (and the knee stays);
  5  the optional 'בלי עור ושומן' tap hides the skin / fat envelope (engine hidden count up) and a second tap brings it back;
  6  1 tap: '↺ הצג הכל' -> nothing selected, the others drawn normally, the user's earlier fade level (70 %) back; Undo (one tap) brings the
     highlight back;
  7  phone: every Q474 tap target >= 40 x 40 px; no page errors.

    python3 scripts/anatomy/q474/verify_highlight_flow_q474.py PAGE_DIR [PAGE_DIR ...] [--sizes=1400x800,390x844] [--shots DIR]
Prints OK / FAIL lines, the tap counts, and Q474_HIGHLIGHT_FLOW_OK or Q474_HIGHLIGHT_FLOW_FAIL n.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (Q.V = serve / route / ARGS; Q.wait_ready)
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
COUNTS: dict[str, dict] = {}
ALIASES = {"MCL": r"^tibial_collateral_ligament_[lr]$", "LCL": r"^fibular_collateral_ligament_[lr]$",
           "ACL": r"^anterior_cruciate_ligament_[lr]$", "PCL": r"^posterior_cruciate_ligament_[lr]$"}
ALPHAS = """() => { const man = window.__ANATOMY_MANIFEST__.meshes, seen = {}, out = {}; const A = window.__q464.alpha;
  man.forEach(m => { if (seen[m.id]) return; seen[m.id] = 1; const a = A(m.id); if (a) out[m.id] = [Math.round(a.a * 1000) / 1000, a.why]; }); return out; }"""


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def near(a, b, t=0.004):
    return a is not None and b is not None and abs(a - b) <= t


def fresh(pl, d: Path, w: int, h: int, errs: list):
    phone = w <= 460
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    html = sorted(d.glob("atlas_viewer*.html"))[0]
    pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKSelectCtl && window.NMSKQ298", timeout=240000)
    return srv, b, pg


class Taps:
    def __init__(self, pg, phone):
        self.pg, self.phone, self.n, self.log = pg, phone, 0, []

    def tap(self, sel, what):
        loc = self.pg.locator(sel).first
        loc.wait_for(state="visible", timeout=30000)
        if self.phone:
            loc.tap()
        else:
            loc.click()
        self.n += 1; self.log.append(what)
        self.pg.wait_for_timeout(900)

    def search(self, q):
        self.tap("#qg-mark", f"Search + type {q!r}")
        self.pg.evaluate("() => { const s = document.getElementById('search'); if (s && s.value) { s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); } }")
        self.pg.keyboard.type(q, delay=25); self.pg.wait_for_timeout(1000)


def wall(t: Taps):
    try:
        t.pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=60000)
        t.tap('.mw-tile[data-mode="anat"]', "mode wall: Anatomy"); t.pg.wait_for_timeout(2500)
    except Exception:  # noqa: BLE001
        pass
    Q.wait_ready(t.pg)
    t.pg.wait_for_function("window.__q464 && window.__q464.alpha && NMSKQ298.ready() && NMSKQ298.adjacent('tibial_collateral_ligament_l') !== null", timeout=180000)


def cam(pg):
    return pg.evaluate("() => window.__viewerState().cam")


def moved(c0, c1):
    return abs(c0["dist"] - c1["dist"]) > 1 or sum((a - b) ** 2 for a, b in zip(c0["tgt"], c1["tgt"])) ** 0.5 > 1


def baseline(pl, d, w, h, tag):
    """the pre-Q474 path, with the controls that still exist; returns the number of taps it took"""
    errs: list[str] = []
    srv, b, pg = fresh(pl, d, w, h, errs)
    phone = w <= 460
    t = Taps(pg, phone)
    try:
        wall(t)
        c0 = cam(pg)
        t.search("MCL")
        rid = pg.evaluate("() => document.querySelector('#list .ss-lrow').getAttribute('data-q8id')")
        t.tap("#list .ss-lrow button.item", "row name (fly to it)")
        if not pg.locator("#list .ss-lrow .ss-mk").first.is_visible():
            t.search("MCL")                       # the phone closed the sheet: back to Search to select it
        t.tap("#list .ss-lrow .ss-mk", "row tick (select)")
        if not pg.locator('#ss-panel [data-a="e-fade"]').first.is_visible():
            t.tap("#qg-close" if pg.locator("#qg-close").first.is_visible() else "#ssp-open", "close Search / open the box")
        t.tap('#ss-panel [data-a="e-fade"]', "'עמעם אחרים'")
        t.tap('#ss-panel #ssp-fade [data-fa="50"]', "fade box: 50 %")
        st = pg.evaluate("() => NMSKSelectCtl.state()")
        ok = st["marks"] == [rid] and st["oth"] == "fade" and near(st["fade"], 0.5) and moved(c0, cam(pg))
        say(ok, f"[{tag}] 0 baseline (pre-Q474 controls) reaches the state in {t.n} taps: {' > '.join(t.log)}")
        return t.n
    except Exception as e:  # noqa: BLE001
        say(False, f"[{tag}] 0 baseline exception {type(e).__name__}: {str(e)[:240]}")
        return None
    finally:
        b.close(); srv.terminate()


def run(pl, d: Path, w: int, h: int, shots: Path | None):
    phone = w <= 460
    tag = f"{d.name} {w}x{h}"
    rec = COUNTS.setdefault(tag, {})
    rec["before"] = baseline(pl, d, w, h, tag)
    errs: list[str] = []
    srv, b, pg = fresh(pl, d, w, h, errs)
    t = Taps(pg, phone)
    ev = pg.evaluate

    def shot(n):
        if shots:
            shots.mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_{n}.png"))
    try:
        # ---------------- 1 aliases ----------------
        al = ev("(qs) => Object.fromEntries(qs.map(q => [q, NMSKQ298.filter(q.toLowerCase()).slice(0, 3)]))", list(ALIASES))
        for q, rx in ALIASES.items():
            say(bool(al[q]) and re.match(rx, al[q][0]) is not None, f"[{tag}] 1 Search alias {q!r} -> first {al[q][:2]}")

        # ---------------- 2 three taps ----------------
        wall(t)
        c0 = cam(pg)
        t.search("MCL")
        rows = ev("() => Array.from(document.querySelectorAll('#list .ss-lrow')).map(r => ({id: r.getAttribute('data-q8id'), hl: !!r.querySelector('.ss-q4b')}))")
        say(len(rows) >= 2 and re.match(ALIASES["MCL"], rows[0]["id"]) and re.match(ALIASES["MCL"], rows[1]["id"]) and rows[0]["id"] != rows[1]["id"]
            and all(r["hl"] for r in rows[:2]), f"[{tag}] 2 the list offers both sides as their own rows, each with a 'הדגש' button ({rows[:2]})")
        shot("1_search")
        rid = rows[0]["id"]; side = rid[-1]
        t.tap("#list .ss-lrow .ss-q4b", "row 'הדגש'")
        pg.wait_for_timeout(1200)
        shot("2_highlight")
        rec["after"] = t.n
        hs = ev("() => NMSKSelectCtl.highlightState()"); st = ev("() => NMSKSelectCtl.state()")
        A = ev(ALPHAS)
        others = {k: v for k, v in A.items() if k != rid}
        fadedN = sum(1 for v in others.values() if near(v[0], 0.5))
        drawn = [k for k, v in others.items() if v[0] > 0]
        notFaded = [k for k in drawn if not near(others[k][0], 0.5)]
        say(t.n <= 3, f"[{tag}] 2 taps from a fresh load: {t.n} ({' > '.join(t.log)}); before: {rec['before']}")
        say(st["marks"] == [rid] and hs["on"] and hs["base"] == [rid] and st["sel"] == "show" and st["oth"] == "fade",
            f"[{tag}] 2 exactly the row's side is selected ({st['marks']}), highlight on {hs['on']}, others '{st['oth']}'")
        say(near(st["fade"], 0.5) and hs["level"] == 50, f"[{tag}] 2 the others' level is 50 % transparency (opacity {st['fade']}, action level {hs['level']})")
        say(A.get(rid, [0])[0] >= 0.99 and fadedN >= 100 and not notFaded,
            f"[{tag}] 2 MCL opaque ({A.get(rid)}); {fadedN} other structures at the faded level 0.5; drawn but not faded: {notFaded[:5]}")
        c1 = cam(pg)
        say(moved(c0, c1) and c1["dist"] < c0["dist"] * 0.5, f"[{tag}] 2 the camera moved onto it (dist {c0['dist']:.0f} -> {c1['dist']:.0f}, target {[round(x) for x in c1['tgt']]})")
        ui = ev("""() => { const sh = document.getElementById('q301-sheet'), s = document.getElementById('ssp-q474'), r = s ? s.getBoundingClientRect() : null;
          return {sheet: !!sh && !sh.hidden && sh.getClientRects().length > 0, strip: !!s && !s.hidden && r.width > 100 && r.bottom > 0 && r.top < innerHeight, txt: s ? s.innerText.slice(0, 120) : ''}; }""")
        say(not ui["sheet"] and ui["strip"], f"[{tag}] 2 the Search sheet closed, the selection box with the highlight strip on screen ({ui['txt'][:80]!r})")

        # ---------------- 3 knee skeleton ----------------
        knee = [f"{x}_{side}" for x in ("femur", "patella", "tibia", "fibula", "knee_articular_cartilage")]
        knee = [k for k in knee if k in A]
        t.tap('#ssp-q474 [data-q4="knee"]', "+ knee skeleton")
        st = ev("() => NMSKSelectCtl.state()"); hs = ev("() => NMSKSelectCtl.highlightState()"); A2 = ev(ALPHAS)
        tint = ev("(ids) => ids.map(id => [id, (window.NMSKSelectCtl.snapshot().q474 || {}).plain.indexOf(id) >= 0])", knee)
        say(sorted(hs["knee"]) == sorted(knee) and all(k in st["marks"] for k in knee) and all(A2[k][0] >= 0.99 for k in knee),
            f"[{tag}] 3 one tap adds the knee skeleton {knee}, all opaque ({[A2[k][0] for k in knee]})")
        say(near(st["fade"], 0.5) and st["oth"] == "fade" and all(t_[1] for t_ in tint) and A2[rid][0] >= 0.99,
            f"[{tag}] 3 the fade is untouched ({st['fade']}), the bones keep their own colours, the MCL stays the highlighted one")
        shot("3_knee")

        # ---------------- 4 sartorius ----------------
        sart = f"sartorius_{side}"
        inAdj = sart in ((hs.get("near") or {}).get("ids") or [])
        say(inAdj, f"[{tag}] 4 sartorius is in the page's own measured adjacency of the MCL ({inAdj})")
        t.tap(f'#ssp-q474 [data-q4="adj"][data-q4id="{sart}"]', "+ sartorius (adjacent)")
        st = ev("() => NMSKSelectCtl.state()"); A3 = ev(ALPHAS)
        say(sart in st["marks"] and A3[sart][0] >= 0.99 and near(st["fade"], 0.5) and all(k in st["marks"] for k in knee),
            f"[{tag}] 4 one tap adds the sartorius (opaque {A3[sart]}), the knee stays, the fade stays {st['fade']}")
        shot("4_sartorius")
        nT = t.n
        t.tap(f'#ss-panel .ss-chip button[data-id="{sart}"]', "chip x: sartorius")
        st = ev("() => NMSKSelectCtl.state()")
        say(sart not in st["marks"] and all(k in st["marks"] for k in knee) and rid in st["marks"] and near(st["fade"], 0.5) and t.n - nT == 1,
            f"[{tag}] 4 one tap on its chip x removes it; MCL + knee stay, fade {st['fade']}")
        t.tap(f'#ssp-q474 [data-q4="adj"][data-q4id="{sart}"]', "+ sartorius again")

        # ---------------- 5 skin / fat envelope (optional) ----------------
        h0 = ev("() => window.__viewerState().hidden")
        t.tap('#ssp-q474 [data-q4="env"]', "'בלי עור ושומן'")
        h1 = ev("() => window.__viewerState().hidden"); shot("5_envelope")
        t.tap('#ssp-q474 [data-q4="env"]', "'בלי עור ושומן' again")
        h2 = ev("() => window.__viewerState().hidden")
        say(h1 > h0 + 20 and h2 == h0, f"[{tag}] 5 the optional skin / fat tap hides the envelope (hidden {h0} -> {h1}) and a second tap brings it back ({h2})")

        # ---------------- 6 restore + undo ----------------
        nT = t.n
        t.tap('#ssp-q474 [data-q4="off"]', "'↺ הצג הכל'")
        st = ev("() => NMSKSelectCtl.state()"); A4 = ev(ALPHAS)
        mus = "biceps_brachii_r" if "biceps_brachii_r" in A4 else next(k for k in A4 if "gracilis" in k)
        say(t.n - nT == 1 and not st["marks"] and st["oth"] == "show" and near(st["fade"], 0.3) and A4[mus][0] > 0.9,
            f"[{tag}] 6 one tap restores: nothing selected, others '{st['oth']}', the earlier level back (opacity {st['fade']}), {mus} drawn {A4[mus]}")
        t.tap("#q301-undo", "Undo")
        hs = ev("() => NMSKSelectCtl.highlightState()"); st = ev("() => NMSKSelectCtl.state()")
        say(hs["on"] and rid in st["marks"] and near(st["fade"], 0.5), f"[{tag}] 6 one Undo brings the highlight back ({hs['on']}, {len(st['marks'])} selected, fade {st['fade']})")
        ev("() => NMSKSelectCtl.highlightOff()")

        # ---------------- 7 phone tap targets ----------------
        if phone:
            ev("() => NMSKSelectCtl.highlight(['%s'])" % rid); pg.wait_for_timeout(800)
            sz = ev("""() => Array.from(document.querySelectorAll('#ssp-q474 button')).filter(b => b.getClientRects().length).map(b => { const r = b.getBoundingClientRect(); return [b.getAttribute('data-q4'), Math.round(r.width), Math.round(r.height)]; })""")
            small = [s for s in sz if s[1] < 40 or s[2] < 40]
            say(sz and not small, f"[{tag}] 7 every strip button >= 40 x 40 px ({len(sz)} buttons; too small: {small[:4]})")
            ev("() => NMSKSelectCtl.highlightOff()"); pg.wait_for_timeout(300)
            t.search("MCL")
            rb = ev("() => Array.from(document.querySelectorAll('#list .ss-q4b')).slice(0, 2).map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })")
            say(rb and all(x[0] >= 40 and x[1] >= 40 for x in rb), f"[{tag}] 7 the row's 'הדגש' button is >= 40 x 40 px ({rb})")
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
    shots = None
    for a in sys.argv[1:]:
        if a.startswith("--sizes="):
            sizes = [tuple(int(v) for v in s.split("x")) for s in a.split("=", 1)[1].split(",")]
        if a.startswith("--shots="):
            shots = Path(a.split("=", 1)[1])
    with sync_playwright() as pl:
        for d in dirs:
            for w, h in sizes:
                run(pl, d, w, h, shots)
    print("taps (before -> after): " + json.dumps(COUNTS), flush=True)
    print("Q474_HIGHLIGHT_FLOW_OK" if not BAD else f"Q474_HIGHLIGHT_FLOW_FAIL {len(BAD)}", flush=True)
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
