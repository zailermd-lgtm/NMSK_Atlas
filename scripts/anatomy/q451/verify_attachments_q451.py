#!/usr/bin/env python3
"""Q451: origins and insertions on the skeleton (the Attachments panel) -- browser check on one Base page at one size.

Owner, 2026-12-11 (translated): "Allow ORIGIN and INSERTION of tendons, muscles and ligaments, and also fascia, according to the skeleton
[different colours for each group, and clicking one end of a tissue gives the location of its other end]."

  A  the page's sidecar (attachments_q451.json) is loaded; the coverage per group is printed (the same numbers as the audit); the panel opens
     from its entry (Settings row), lies in the viewport, no horizontal page scroll, does not reach into the Q410 figure window;
  B  for one structure of each group (muscle, tendon, ligament, fascia -- chosen from the sidecar: the first by name with a placed point),
     picked from the panel's list with real clicks: its markers exist, each sits ON a bone mesh of the page (projection shift <= 3 mm; the
     sidecar's points are already snapped to bone), the structure is marked and the rest faded (selection controller);
  C  the four group colours differ (data) and each group's colour is on the screen at one of its markers (screenshot pixels);
  D  a real click on a muscle's insertion marker gives the card with BOTH ends (bone + landmark each) and the span; a real click on
     "show the other end" moves the camera target onto the origin point, pulses it and draws the line between the two ends;
  E  bone side: a real click on a bone lists what attaches there (grouped, near the click first); a row picks that structure;
  F  filters: origins only / insertions only change the drawn markers to that role; a bone filter keeps only that bone's markers;
  G  (wide only) state: the pick and the filters are an NMSKHistory provider (Undo restores the pick), a Q432 library provider, kept in
     the browser across a reload (the group filter); the pose: one joint moved, the insertion marker follows its bone (on the posed surface);
  H  no page errors.

  python3 scripts/anatomy/q451/verify_attachments_q451.py <page dir> [--size 1400x800] [--shots DIR]
      -> Q451_ATTACH_OK / Q451_ATTACH_FAIL n
"""
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (page copy, wait_ready, reload; Q.V = serve / route / open_page)
from playwright.sync_api import sync_playwright  # noqa: E402
import numpy as np                          # noqa: E402
from PIL import Image                       # noqa: E402

ST = "() => __att451State()"
MK = "() => NMSKAttach.markers()"
RECT = """(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); let fw = null;
  try { fw = NMSKLayout.figureWindow(); } catch (err) {}
  return {l: r.left, t: r.top, r: r.right, b: r.bottom, shown: !e.hidden && r.width > 20 && r.height > 20, vw: innerWidth, vh: innerHeight, fw,
          hscroll: document.documentElement.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1}; }"""
SELST = "() => { const s = NMSKSelectCtl.state(); return {n: s.marks.length, marks: s.marks.slice(), oth: s.oth}; }"
BONE_OF = "(i) => { const r = NMSKAttach.data() && __q339.api().list()[i]; return r ? {id: r.id, cat: r.cat, name: r.name} : null; }"


def hexrgb(h):
    n = int(h[1:], 16)
    return np.array([(n >> 16) & 255, (n >> 8) & 255, n & 255], dtype=np.int16)


def main():
    a = sys.argv[1:]
    src = Path(a[0]); w, h = 1400, 800
    if "--size" in a:
        w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    wide = w > 560
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
        bad += 0 if ok else 1
        return ok

    print("===", src.name, f"@ {w}x{h}", "===", flush=True)
    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, Q.page_copy(src, False), w, h)
        try:
            Q.wait_ready(pg)
            pg.evaluate("() => { try { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); } catch (e) {} }")
            pg.wait_for_function("() => window.__att451State && __att451State().loaded", timeout=60000)
            s0 = pg.evaluate(ST)
            D = pg.evaluate("() => { const d = NMSKAttach.data(); return {groups: d.groups, items: d.items.map(it => ({k: it.k, g: it.g, n: it.n, bony: !!it.bony, "
                            "pl: it.ends.map(e => ({r: e.r, s: Object.keys(e.pts || {})}))}))}; }")
            cov = s0["coverage"]
            say(s0["loaded"] and cov is not None, "A sidecar loaded: " + ", ".join(f"{g}: {c['structures']} structures, origin placed {c['o_placed']}, insertion placed "
                                                                                    f"{c['i_placed']}, both {c['both_placed']}, no point {c['no_point']}" for g, c in cov.items()))
            # A. the entry and the panel
            pg.evaluate("() => { try { NMSKLayout.open(); } catch (e) {} }"); pg.wait_for_timeout(1500)
            try:        # Q561: on a loaded machine the panel is filled later; the row itself must still come
                pg.wait_for_selector("#att-set-open", state="attached", timeout=20000)
            except Exception:
                pass
            has_row = pg.evaluate("() => !!document.getElementById('att-set-open')")
            if has_row:
                pg.evaluate("() => document.getElementById('att-set-open').scrollIntoView({block: 'center'})"); pg.wait_for_timeout(300)
                try:
                    pg.click("#att-set-open", timeout=5000)
                except Exception:
                    pg.evaluate("() => document.getElementById('att-set-open').click()")
            else:
                pg.evaluate("() => NMSKAttach.open()")
            pg.wait_for_timeout(3500)
            r = pg.evaluate(RECT, "#nm-att")
            say(has_row, "A the Settings panel has the entry row (Open)")
            say(r and r["shown"] and r["l"] >= -1 and r["r"] <= r["vw"] + 1 and r["t"] >= -1 and r["b"] <= r["vh"] + 1 and not r["hscroll"],
                f"A the panel is open inside the viewport, no horizontal scroll: {r and [round(r[k]) for k in ('l', 't', 'r', 'b')]}")
            fw = r and r["fw"]
            ov = 0 if not fw else max(0, min(r["r"], fw["r"]) - max(r["l"], fw["l"])) * max(0, min(r["b"], fw["b"]) - max(r["t"], fw["t"]))
            say(fw is not None and ov <= 36, f"A Q410: the panel does not reach into the figure window (overlap {ov:.0f} px2, window {fw and [round(fw[k]) for k in ('l', 't', 'r', 'b')]})")
            s1 = pg.evaluate(ST)
            say(s1["open"] and s1["drawn"]["markers"] > 100, f"A markers drawn with every group on: {s1['drawn']['markers']} ({json.dumps(s1['drawn']['byGroup'])}), footprint triangles {s1['drawn'].get('tris')}")

            # B. one structure per group, picked from the list by real clicks
            def first(g, need_both):
                for it in sorted(D["items"], key=lambda x: x["n"].lower()):
                    if it["g"] != g:
                        continue
                    roles = {e["r"] for e in it["pl"] if "r" in e["s"]}
                    if (need_both and {"o", "i"} <= roles) or (not need_both and roles):
                        return it
                return None
            pref = {"mus": "biceps_brachii", "lig": "anterior_cruciate_ligament"}
            chosen = {}
            for g in ("mus", "ten", "lig", "fas"):
                it = next((x for x in D["items"] if x["k"] == pref.get(g)), None) or first(g, g != "ten") or first(g, False)
                chosen[g] = it
            print("     chosen:", json.dumps({g: it and it["k"] for g, it in chosen.items()}), flush=True)
            for g, it in chosen.items():
                if not say(it is not None, f"B a {g} structure with a placed point exists"):
                    continue
                pg.fill("#att-q", it["n"]); pg.wait_for_timeout(700)
                sel = f'#nm-att .att-res button[data-pick="{it["k"]}"]'
                pg.evaluate("(s) => { const e = document.querySelector(s); if (e) { e.closest('details') && (e.closest('details').open = true); e.scrollIntoView({block: 'center'}); } }", sel)
                try:
                    pg.wait_for_selector(sel, state="visible", timeout=20000)
                    pg.evaluate("(s) => { const e = document.querySelector(s); e.closest('details') && (e.closest('details').open = true); e.scrollIntoView({block: 'center'}); }", sel)
                    pg.wait_for_timeout(400)
                    pg.click(sel, timeout=60000)      # Q561: 15 s was too short with four browsers on the machine
                except Exception as ex:
                    diag = pg.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return {exists: false, n: document.querySelectorAll('#nm-att .att-res button[data-pick]').length,
                      q: (document.getElementById('att-q') || {}).value, st: __att451State().st};
                      const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, top = document.elementFromPoint(x, y);
                      return {exists: true, rect: [r.left, r.top, r.right, r.bottom].map(Math.round), top: top ? (top.id || top.className || top.tagName) : null, minimized: document.getElementById('nm-att').className}; }""", sel)
                    say(False, f"B {g}: list row not clickable ({str(ex).splitlines()[0][:80]}; {json.dumps(diag)[:300]})"); continue
                pg.wait_for_timeout(1800)
                s = pg.evaluate(ST); mks = [m for m in pg.evaluate(MK) if m["k"] == it["k"] and s["pick"] and m["s"] == s["pick"]["s"]]
                on_bone = [pg.evaluate(BONE_OF, m["bi"]) for m in mks]
                # Q535: a point whose target is a fascia / ligament / tendon sits on that target's own mesh (m.tm), every other one on bone
                ok_b = bool(mks) and all(o and (o["id"] in m["tm"] if m.get("tm") else o["cat"] == "bone") for m, o in zip(mks, on_bone)) and all(m["shift"] <= 3.0 for m in mks)
                say(s["pick"] and s["pick"]["k"] == it["k"] and ok_b,
                    f"B {g} '{it['n']}' ({s['pick'] and s['pick']['s']}): {len(mks)} marker(s) on bone " +
                    "; ".join(f"{m['role']} on {o and o['id']} shift {m['shift']:.2f} mm, footprint r {m['R']} mm" for m, o in zip(mks, on_bone)))
                ss = pg.evaluate(SELST)
                say(ss["n"] >= 1 and ss["oth"] == "fade", f"B {g}: the structure is marked ({ss['n']} mesh(es): {ss['marks'][:3]}), the rest faded ({ss['oth']})")
                chosen[g] = dict(it, side=s["pick"]["s"], mks=mks)
            pg.fill("#att-q", ""); pg.wait_for_timeout(600)

            # C. colours: four different, each on the screen at one of its markers (the whole set shown, camera framed on the marker)
            cols = s1["colours"]
            say(len(set(cols)) == 4, f"C four different group colours: {cols}")
            pg.evaluate("() => NMSKAttach.unpick()"); pg.wait_for_timeout(600)
            for g, it in chosen.items():
                if not it or not it.get("mks"):
                    continue
                m = it["mks"][0]
                pg.evaluate("(a) => { NMSKAttach.pick(a[0], a[1], null); __q339.api().focus(a[2], 260); }", [it["k"], m["s"], m["xyz"]]); pg.wait_for_timeout(1600)
                mm = [x for x in pg.evaluate(MK) if x["k"] == it["k"] and x["role"] == m["role"] and x["s"] == m["s"]]
                if not mm or not mm[0]["screen"]:
                    say(False, f"C {g}: marker not on screen"); continue
                x, y = mm[0]["screen"]
                png = pg.screenshot(clip={"x": max(0, x - 16), "y": max(0, y - 16), "width": 32, "height": 32})
                if shots:
                    (shots / f"c_{g}_{src.name}_{w}x{h}.png").write_bytes(png)
                img = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.int16)
                gc = hexrgb([G["col"] for G in D["groups"] if G["k"] == g][0])
                dmin = float(np.abs(img - gc).sum(axis=2).min())
                say(dmin <= 60, f"C {g}: its colour is drawn at its marker (closest pixel |dRGB| {dmin:.0f})")

            # D. real click on the muscle's insertion marker -> card with both ends; "show the other end"
            mu = chosen["mus"]
            pg.evaluate("() => NMSKAttach.unpick()")
            ins = [m for m in mu["mks"] if m["role"] == "i"][0]
            pg.evaluate("(p) => { __q339.api().focus(p, 300); }", ins["xyz"]); pg.wait_for_timeout(1500)
            mm = [x for x in pg.evaluate(MK) if x["k"] == mu["k"] and x["role"] == "i" and x["s"] == ins["s"]][0]
            x, y = mm["screen"]
            say(Q.free(pg, x, y), f"D the insertion marker is on the canvas at ({x:.0f}, {y:.0f})")
            pg.mouse.click(x, y); pg.wait_for_timeout(1500)
            s = pg.evaluate(ST)
            card = pg.evaluate("""() => { const c = document.querySelector('#nm-att .att-card'); if (!c) return null;
              const q = s => [...c.querySelectorAll(s)].map(e => e.innerText.trim());
              return {name: q('[data-att=name]')[0], org: q('[data-att=org] > li'), ins: q('[data-att=ins] > li'), span: (c.querySelector('[data-att=span]') || {}).innerText,
                      mm: (c.querySelector('[data-att=span]') || {getAttribute: () => null}).getAttribute('data-mm'), joints: q('[data-att=joints]')[0] || '', shown: !c.hidden}; }""")
            say(s["pick"] and s["pick"]["k"] == mu["k"] and s["pick"]["end"] == "i", f"D the click picked '{mu['n']}' at its insertion: {s['pick']}")
            say(card and card["shown"] and card["org"] and card["ins"] and card["mm"],
                f"D the card has both ends and the span: origin '{card and card['org'][0][:70]}' | insertion '{card and card['ins'][0][:70]}' | span {card and card['mm']} mm | {card and card['joints'][:80]}")
            ss = pg.evaluate(SELST)
            say(ss["n"] >= 1 and ss["oth"] == "fade", f"D the structure is highlighted (marked {ss['n']}), the rest faded")
            v0 = pg.evaluate("() => __q339.cam()")
            n0 = (s["fly"] or {}).get("n", 0)
            # Q561: the pulse lives 2.4 s; what was drawn is recorded in the page, not sampled once from outside
            pg.evaluate("() => { window.__pmax = 0; clearInterval(window.__pt); window.__pt = setInterval(() => { window.__pmax = Math.max(window.__pmax, __att451State().drawn.pulse || 0); }, 30); }")
            pg.click("#att-other"); pg.wait_for_timeout(250)
            sp = pg.evaluate(ST)
            pg.wait_for_timeout(1200)
            s2 = pg.evaluate(ST); v1 = pg.evaluate("() => __q339.cam()")
            org = [x for x in pg.evaluate(MK) if x["k"] == mu["k"] and x["role"] == "o" and x["s"] == ins["s"]]
            dt = float(np.linalg.norm(np.array(v1["tgt"]) - np.array(org[0]["xyz"]))) if org else 1e9
            moved = float(np.linalg.norm(np.array(v1["tgt"]) - np.array(v0["tgt"])))
            say(s2["fly"] and s2["fly"]["n"] == n0 + 1 and dt <= 1.0 and moved > 20,
                f"D 'show the other end': the camera target moved {moved:.0f} mm onto the origin (|target - origin| {dt:.2f} mm)")
            pmax = pg.evaluate("() => { clearInterval(window.__pt); return window.__pmax; }")
            say(pmax == 1, f"D the origin pulses (pulse drawn {pmax})")
            say(s2["line"] and s2["drawn"]["line"] == 1 and s2["pick"]["end"] == "o", f"D the line between the two ends is drawn ({s2['drawn']['line']}), the card now sits on the origin")
            if shots:
                pg.screenshot(path=str(shots / f"d_other_{src.name}_{w}x{h}.png"))

            # E. bone side: a real click on a bone (the right femur, the soft tissue layers off for the click) lists what attaches there
            pg.evaluate("() => NMSKAttach.unpick()")
            bone_id = "femur_r"
            pts = pg.evaluate("""(id) => { const A = __q339.api(); window.__q451cats = {};
              ['muscle', 'skin', 'fascia', 'joint', 'insertion', 'fat', 'vessel', 'nerve', 'cartilage', 'bursa', 'lymph', 'viscera', 'cns'].forEach(k => {
                const v = A.categoryOn(k); if (v) { __q451cats[k] = 1; A.setCategoryOn(k, false); } });
              const r = A.list().filter(x => x.id === id)[0]; if (!r) return null;
              A.focus([(r.bmin[0] + r.bmax[0]) / 2, (r.bmin[1] + r.bmax[1]) / 2, (r.bmin[2] + r.bmax[2]) / 2], innerWidth <= 560 ? 1100 : 700); return r.i; }""", bone_id)
            pg.wait_for_timeout(1600)
            cand = pg.evaluate("""(i) => { const A = __q339.api(), g = A.geometry(i), v = A.view(), P = g.pos, out = [];
              for (let k = 0; k < P.length; k += 3) { const p = [P[k], P[k + 1], P[k + 2]], d = Math.hypot(p[0] - v.eye[0], p[1] - v.eye[1], p[2] - v.eye[2]); out.push([d, p]); }
              out.sort((a, b) => a[0] - b[0]); return out.slice(0, 600).filter((x, n) => n % 12 === 0).map(x => A.toScreen(x[1])); }""", pts) if pts is not None else []
            got = None; tried = 0
            pg.click('#nm-att [data-sc="sel"]'); pg.wait_for_timeout(800)   # "only the picked one": no markers on the screen to take the tap (the bone list still lists all)
            scr = [m["screen"] for m in pg.evaluate(MK) if m["screen"]]
            cand = [c for c in cand if c and all((c[0] - q[0]) ** 2 + (c[1] - q[1]) ** 2 > 26 ** 2 for q in scr)]   # a tap within the hit radius of a marker is the marker's
            for c in cand:
                if not c or not Q.free(pg, c[0], c[1]):
                    continue
                tried += 1
                if tried > 12:
                    break
                pg.mouse.click(c[0], c[1]); pg.wait_for_timeout(1200)
                s = pg.evaluate(ST)
                if s["bone"] and s["bone"]["id"] == bone_id:
                    got = s; break
            rows = pg.evaluate("() => [...document.querySelectorAll('#nm-att .att-card .att-list button[data-pick]')].map(b => ({k: b.getAttribute('data-pick'), near: b.classList.contains('att-near'), t: b.innerText.slice(0, 60)}))")
            say(got is not None and got["bone"]["p"] is not None and len(rows) >= 1,
                f"E a real click on the bone ({got and got['bone']['id']}, expected {bone_id}; {tried} click(s) of {len(cand)} candidates) lists {len(rows)} attachment(s), {sum(r['near'] for r in rows)} near the click: {[r['t'] for r in rows[:3]]}")
            if rows:
                k = rows[0]["k"]
                pg.click(f'#nm-att .att-card .att-list button[data-pick="{k}"]'); pg.wait_for_timeout(1200)
                s = pg.evaluate(ST); ss = pg.evaluate(SELST)
                say(s["pick"] and s["pick"]["k"] == k and ss["n"] >= 1, f"E a row of the bone list picks and highlights it: {s['pick']} (marked {ss['n']})")
            pg.evaluate("() => { const A = __q339.api(); Object.keys(window.__q451cats || {}).forEach(k => A.setCategoryOn(k, true)); }")
            pg.evaluate("() => document.querySelector('#nm-att [data-sc=\"all\"]').click()"); pg.wait_for_timeout(600)
            pg.evaluate("() => NMSKAttach.unpick()"); pg.wait_for_timeout(500)

            # F. filters
            pg.click('#nm-att [data-ro="o"]'); pg.wait_for_timeout(900)
            ro = {m["role"] for m in pg.evaluate(MK)}
            pg.click('#nm-att [data-ro="i"]'); pg.wait_for_timeout(900)
            ri = {m["role"] for m in pg.evaluate(MK)}
            pg.click('#nm-att [data-ro="both"]'); pg.wait_for_timeout(600)
            say(ro == {"o"} and ri == {"i"}, f"F origins only -> {sorted(ro)}, insertions only -> {sorted(ri)}")
            pg.select_option("#att-b", "femur"); pg.wait_for_timeout(900)
            fb = pg.evaluate(MK)
            say(fb and all(m["bone"] == "femur" for m in fb), f"F the bone filter (femur) keeps {len(fb)} marker(s), all on the femur")
            pg.select_option("#att-b", ""); pg.wait_for_timeout(600)
            pg.click('#nm-att [data-g="mus"]'); pg.wait_for_timeout(900)
            fg = {m["g"] for m in pg.evaluate(MK)}
            pg.click('#nm-att [data-g="mus"]'); pg.wait_for_timeout(600)
            say("mus" not in fg and fg, f"F a group off (muscles) leaves {sorted(fg)}")

            if wide:
                # G. history, library, preferences, pose
                pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(300)
                pg.evaluate("(k) => NMSKAttach.pick(k, 'r', null)", mu["k"]); pg.wait_for_timeout(900)
                pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(300)
                snap = pg.evaluate("() => NMSKHistory.snapshot()")
                snap = json.loads(snap) if isinstance(snap, str) else snap
                say("att451" in snap and snap["att451"]["pk"].startswith(mu["k"]), f"G the history snapshot carries the pick: {snap.get('att451')}")
                pg.evaluate("(k) => NMSKAttach.pick(k, 'r', null)", chosen["lig"]["k"]); pg.wait_for_timeout(900)
                pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(300)
                pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1200)
                s = pg.evaluate(ST)
                say(s["pick"] and s["pick"]["k"] == mu["k"], f"G Undo brings the earlier pick back: {s['pick']}")
                lib = pg.evaluate("() => ({p: NMSKLibrary.providers(), sum: (NMSKLibrary.snapshot ? 1 : 0)})")
                ls = pg.evaluate("() => { try { const s = NMSKLibrary.snapshot(); return JSON.stringify(s).indexOf('att451') >= 0; } catch (e) { return String(e); } }")
                say("att451" in lib["p"] and ls is True, f"G the Q432 library has the provider ({'att451' in lib['p']}) and its snapshot carries the state ({ls})")
                # pose: one joint moved, the insertion marker follows the radius
                joints = pg.evaluate("() => { try { return (__poseApi.rig().joints || []).map(j => j.id).filter(id => /elbow/.test(id)); } catch (e) { return String(e); } }")
                jid = (joints or [None])[0] if isinstance(joints, list) else None
                pg.evaluate("(k) => NMSKAttach.pick(k, 'r', null)", mu["k"]); pg.wait_for_timeout(600)
                before = [x for x in pg.evaluate(MK) if x["k"] == mu["k"] and x["role"] == "i" and x["s"] == "r"]
                ok_set = pg.evaluate("(j) => { try { const r = __poseApi.rig().joints.filter(x => x.id === j)[0]; const k = r.dof[0].k; return [__poseApi.set(j, k, 70), k]; } catch (e) { return String(e); } }", jid) if jid else None
                pg.wait_for_timeout(1500)
                after = [x for x in pg.evaluate(MK) if x["k"] == mu["k"] and x["role"] == "i" and x["s"] == "r"]
                surf = pg.evaluate("""(a) => { const L = window.__poseLive(a.bi); if (!L) return null; let best = 1e9;
                  for (let i = 0; i < L.length; i += 3) best = Math.min(best, Math.hypot(L[i] - a.xyz[0], L[i + 1] - a.xyz[1], L[i + 2] - a.xyz[2])); return best; }""", after[0]) if after else None
                mv = float(np.linalg.norm(np.array(after[0]["xyz"]) - np.array(before[0]["xyz"]))) if before and after else 0
                span = pg.evaluate("() => { const e = document.querySelector('#nm-att [data-att=span]'); return e ? [e.getAttribute('data-mm'), e.innerText.slice(0, 90)] : null; }")
                say(jid and mv > 5 and surf is not None and surf <= 15, f"G pose ({jid} {ok_set}): the insertion marker moved {mv:.0f} mm with its bone; nearest posed bone vertex {surf if surf is None else round(surf, 1)} mm; card: {span}")
                pg.evaluate("() => { try { __poseApi.reset(); } catch (e) {} }"); pg.wait_for_timeout(1200)
                # preferences across a reload: one group off
                pg.click('#nm-att [data-g="fas"]'); pg.wait_for_timeout(500)
                Q.reload(pg)
                pg.wait_for_function("() => window.__att451State && __att451State().loaded", timeout=60000)
                s = pg.evaluate(ST)
                say(s["st"]["g"] == "mus,ten,lig", f"G the group filter is kept across a reload: {s['st']['g']}")
                pg.evaluate("() => { NMSKAttach.open(); }"); pg.wait_for_timeout(1200)
                pg.click('#nm-att [data-g="fas"]'); pg.wait_for_timeout(400)
            if shots:
                pg.screenshot(path=str(shots / f"end_{src.name}_{w}x{h}.png"))
            errs = [e for e in Q.V.ERRS]
            say(not errs, f"H no page errors ({errs[:3]})")
        finally:
            b.close(); srv.kill()
    print("Q451_ATTACH_OK" if bad == 0 else f"Q451_ATTACH_FAIL {bad}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
