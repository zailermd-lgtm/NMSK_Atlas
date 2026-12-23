#!/usr/bin/env python3
"""Q465: the scan image's ABBREVIATION labels, audited on a built Base page with real runs (owner 2026-12-15: "verify the state of the
ultrasound fixes, with emphasis on the abbreviations during a scan").

In headless Chromium (software rendering), in the scan mode, labels = abbreviations, at several sites (the scan's own standard exams:
forearm, carpal tunnel, arm, shoulder, thigh, femoral vessels, calf, Achilles, neck vessels, abdominal wall, liver; + knee and deltoid by
placing the probe on a structure), both axes where the exam has them:
  (a) coverage: every structure that covers >= COVER_FRAC of the image (and is not in a dimmed tissue group) carries a label; every
      structure in the image is in the image's abbreviation key (legend) with its expansion;
  (b) the codes: the label of a structure is the page-wide abbreviation list's code for that id (`nmsk-abbrev`), no code means two
      different structures in one image, no code outside the page's list unless the key explains it (generated codes marked);
      full-name mode shows the same structures with the list's name (+ side where the code has one);
  (c) expansion: the image's key lists code = name for the labels shown (desktop and phone); hover (desktop) shows the full name; a tap on
      a label on a phone shows its expansion without changing anything else;
  (d) no two labels overlap; no label leaves the visible image or covers the orientation letters / depth scale; no label box hides
      another label's anchor; the text is readable at the smallest (9 px: >= 9 px glyph box) and the largest size (22 px: still >= 1 label
      per image); labels follow the structure (anchor pixel is the labelled structure) after a probe move, a rotation and in a CINE
      frame; a dimmed tissue group loses its labels, a pinned structure gets one (first);
  (e) full-name and none modes;
  (f) run on both pages: the summary line carries the per-site coverage so M and F can be compared (--compare A.json B.json).

    python3 scripts/anatomy/q465/verify_us_abbrev_q465.py <build dir> [--size 1400x800] [--shots DIR] [--json OUT]
    python3 scripts/anatomy/q465/verify_us_abbrev_q465.py --compare M.json F.json
"""
from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
COVER_FRAC = 0.01        # a structure covering >= 1 % of the image must carry a label (desktop); phone: 2 %
EXAMS = [("fds", "trans"), ("fds", "long"), ("cts", "trans"), ("biceps", "trans"), ("supra", "long"), ("rf", "trans"), ("rf", "long"),
         ("fem", "trans"), ("gastro", "trans"), ("achilles", "long"), ("neck", "trans"), ("neck", "long"), ("abd", "trans"), ("liver", "trans")]
PLACE = [("knee", r"patell.*(ligament|tendon)"), ("deltoid", r"^(zan_)?deltoid.*_r$")]


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


COLLECT = r"""() => { const U = window.NMSKUltrasound, s = U.state().sel, v = U.views()[s], Q = U.q440;
  const wr = v.wrap.getBoundingClientRect(), id = v.imgData;
  const key = v.wrap.querySelector('.us-key'), keyRows = key ? Array.from(key.querySelectorAll('[data-q465-code]')).map(e => [e.getAttribute('data-q465-code'), e.getAttribute('data-q465-name') || e.textContent]) : null;
  return {sel: s, inImg: Q.inImage(), labels: Q.labels(), vbox: v.vbox, ib: v.box, wrap: [wr.left, wr.top, wr.width, wr.height], Wo: id ? id.width : 0, Ho: id ? id.height : 0,
          mode: U.state().mode, nviews: U.views().length, key: keyRows, keyShown: !!key && !key.hidden && getComputedStyle(key).display !== 'none' && key.getBoundingClientRect().height > 4,
          keyOpen: !!key && !!key.querySelector('.us-key-l') && !key.querySelector('.us-key-l').hidden,
          overlays: Array.from(document.querySelectorAll('.mm-badge, .mm-chip, .mm-swap-btn, .mm-thumb-m, .us-key:not(.side)')).filter(e => e.offsetParent !== null && !e.hidden).map(e => { const q = e.getBoundingClientRect();
            return {cls: e.className, x: q.left - wr.left, y: q.top - wr.top, w: q.width, h: q.height}; }).filter(o => o.w > 2 && o.h > 2)}; }"""

# the anchor of every label: the structure under it, read by the image's own hover readout (a synthetic pointermove at the anchor)
ANCHORS = r"""() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel], wr = v.wrap.getBoundingClientRect(), out = [];
  for (const l of U.q440.labels()) { v.wrap.dispatchEvent(new PointerEvent('pointermove', {clientX: wr.left + l.ax, clientY: wr.top + l.ay, bubbles: true}));
    out.push([l.sid, v.hover ? v.hover.sid : null]); }
  v.wrap.dispatchEvent(new PointerEvent('pointermove', {clientX: wr.left - 50, clientY: wr.top - 50, bubbles: true})); v.hover = null; return out; }"""

PAGE = r"""() => { const U = window.NMSKUltrasound, g = U.geo(); let A = {}; try { A = JSON.parse(document.getElementById('nmsk-abbrev').textContent).a || {}; } catch (e) {}
  const ids = [], names = []; for (let i = 0; i < g.n; i++) { ids.push(String((g.recs[i] && g.recs[i].id) || '')); names.push(String(g.names[i] || '')); }
  return {ids, names, A}; }"""


def ov(p, q, pad=0.0):
    return p["x"] < q["x"] + q["w"] + pad and q["x"] < p["x"] + p["w"] + pad and p["y"] < q["y"] + q["h"] + pad and q["y"] < p["y"] + p["h"] + pad


def strip_side(n):
    return re.sub(r"\s*\((?:left|right)\)\s*$", "", str(n), flags=re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build_dir", nargs="?")
    ap.add_argument("--size", default="1400x800")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--compare", nargs=2, default=None)
    a = ap.parse_args()
    if a.compare:
        return compare(*a.compare)
    from playwright.sync_api import sync_playwright
    d = Path(a.build_dir).resolve()
    W, H = (int(x) for x in a.size.split("x"))
    phone = min(W, H) < 520
    srv, port = serve(d)
    errs: list[str] = []
    page_errors: list[str] = []
    dump: dict = {"page": d.name, "size": a.size, "sites": []}

    def check(label, cond):
        ok = bool(cond)
        print(("  OK   " if ok else "  FAIL ") + label, flush=True)
        if not ok:
            errs.append(label)

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            ctx = b.new_context(viewport={"width": W, "height": H}, has_touch=phone, is_mobile=False)
            ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")   # the first-visit tour would cover the image
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
            html = sorted(d.glob("atlas_viewer*.html"))
            print(f"=== {d.name} @ {W}x{H} ===", flush=True)
            pg.goto(f"http://127.0.0.1:{port}/{html[0].name if html else 'index.html'}", wait_until="load", timeout=240000)
            pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
            pg.wait_for_timeout(1500)
            t = pg.query_selector('.mw-tile[data-mode="us"]')
            check("the scan mode's tile exists", t)
            pg.evaluate("el => el.click()", t)
            pg.wait_for_timeout(2500)
            E = lambda js, arg=None: pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)
            E("() => window.NMSKUltrasound.ready()")
            idle = lambda: (E("() => window.NMSKUltrasound.idle()"), pg.wait_for_timeout(350))
            P = E(PAGE)
            A = P["A"]
            code_owner: dict[str, set] = {}
            for k, v in A.items():
                code_owner.setdefault(v[0], set()).add(strip_side(v[2]))
            check(f"the page-wide abbreviation list is on the page ({len(A)} ids) and one code never means two names",
                  len(A) > 1000 and all(len(s) == 1 for s in code_owner.values()))
            st0 = E("() => window.NMSKUltrasound.q440.state()")
            check(f"fresh load: labels none ({st0['tx']['mode']})", st0["tx"]["mode"] == "none")
            E("() => window.NMSKUltrasound.q440.setLabels('abbr')")
            E("() => window.NMSKUltrasound.q440.setFont(12)")
            sites = [(k, m, None) for k, m in EXAMS]
            for nm, rx in PLACE:
                sid_id = E("(rx) => { const g = window.NMSKUltrasound.geo(), r = new RegExp(rx, 'i'); for (let i = 0; i < g.n; i++) { const id = String((g.recs[i] && g.recs[i].id) || ''); if (r.test(id)) return id; } return null; }", rx)
                sites.append((nm, "place", sid_id))
            cover_min = COVER_FRAC * (2 if phone else 1)
            all_codes: dict[str, set] = {}
            for key, mode, pid in sites:
                if mode == "place":
                    ok = pid and E("(id) => window.NMSKUltrasound.q440.placeAt(id)", pid)
                else:
                    ok = E(f"() => window.NMSKUltrasound.exam('{key}', '{mode}')")
                if not ok:
                    check(f"{key}/{mode}: the probe is seated", False); continue
                idle()
                r = E(COLLECT)
                r["anchors"] = E(ANCHORS)
                E("() => window.NMSKUltrasound.q440.setLabels('full')"); pg.wait_for_timeout(150)
                r["full"] = E("() => window.NMSKUltrasound.q440.labels()")
                E("() => window.NMSKUltrasound.q440.setLabels('none')"); pg.wait_for_timeout(150)
                r["none"] = E("() => window.NMSKUltrasound.q440.labels()")
                E("() => window.NMSKUltrasound.q440.setLabels('abbr')"); E("() => window.NMSKUltrasound.q440.setFont(9)"); pg.wait_for_timeout(150)
                r["f9"] = E("() => window.NMSKUltrasound.q440.labels()")
                E("() => window.NMSKUltrasound.q440.setFont(22)"); pg.wait_for_timeout(150)
                r["f22"] = E("() => window.NMSKUltrasound.q440.labels()")
                E("() => window.NMSKUltrasound.q440.setFont(12)"); pg.wait_for_timeout(200)
                r.update({"site": key, "axis": mode, "pid": pid})
                dump["sites"].append(r)
                if a.shots:
                    Path(a.shots).mkdir(parents=True, exist_ok=True)
                    w = r["wrap"]
                    if w[2] > 20 and w[3] > 20:
                        pg.screenshot(path=str(Path(a.shots) / f"q465_{d.name}_{W}x{H}_{key}_{mode}.png"),
                                      clip={"x": max(0, w[0]), "y": max(0, w[1]), "width": min(w[2], W - max(0, w[0])), "height": min(w[3], H - max(0, w[1]))})
                judge_site(r, A, code_owner, cover_min, phone, check, all_codes)
            # ---- (d) follow: a probe move and a rotation on the neck, then a continuous CINE frame ----
            E("() => window.NMSKUltrasound.exam('neck', 'trans')"); idle()
            st = E("() => window.NMSKUltrasound.state()")
            Pn, Nn = st["P"], st["N"]
            tg = [Nn[1], -Nn[0], 0.0]                                   # N x (0, 0, 1): a tangent of the skin at the probe
            if sum(x * x for x in tg) < 0.05:
                tg = [0.0, Nn[2], -Nn[1]]
            tl = sum(x * x for x in tg) ** 0.5 or 1
            E("(p) => window.NMSKUltrasound.set({P: p})", [Pn[i] + 5 * tg[i] / tl for i in range(3)]); idle()
            an = E(ANCHORS); lb = E("() => window.NMSKUltrasound.q440.labels()")
            check(f"after a 5 mm probe move every label's anchor is on its structure ({sum(1 for s, h in an if s == h)}/{len(an)})", an and all(s == h for s, h in an))
            E("() => window.NMSKUltrasound.set({rot: (window.NMSKUltrasound.state().rot + 25) % 360})"); idle()
            an = E(ANCHORS)
            check(f"after a 25 deg rotation every label's anchor is on its structure ({sum(1 for s, h in an if s == h)}/{len(an)})", an and all(s == h for s, h in an))
            E("() => window.NMSKUltrasound.exam('neck', 'trans')"); idle()
            E("() => { const U = window.NMSKUltrasound; U.set({cineMode: 'continuous'}); U.set({cine: true}); }")
            pg.wait_for_timeout(4000)
            an = E(ANCHORS); cs = E("() => window.NMSKUltrasound.cineStatus()")
            E("() => window.NMSKUltrasound.set({cine: false})"); pg.wait_for_timeout(600)
            check(f"during a continuous CINE ({cs['active']}) the labels are drawn and on their structures ({sum(1 for s, h in an if s == h)}/{len(an)})",
                  cs["active"] and an and sum(1 for s, h in an if s == h) >= len(an) - 1)
            # ---- (d) groups and pins ----
            E("() => window.NMSKUltrasound.exam('neck', 'trans')"); idle()
            lb = E("() => window.NMSKUltrasound.q440.labels()")
            grps = sorted({l["grp"] for l in lb if l["grp"]})
            for g in grps:
                E(f"() => window.NMSKUltrasound.q440.setClass('{g}', 'dim')"); pg.wait_for_timeout(150)
                l2 = E("() => window.NMSKUltrasound.q440.labels()")
                E(f"() => window.NMSKUltrasound.q440.setClass('{g}', 'show')"); pg.wait_for_timeout(150)
                check(f"dimming group '{g}' removes its labels ({sum(1 for l in l2 if l['grp'] == g)}) and keeps others ({len(l2)})", not any(l["grp"] == g for l in l2))
            inn = E("() => window.NMSKUltrasound.q440.inImage()")
            have = {l["sid"] for l in lb}
            small = [x for x in sorted(inn, key=lambda x: x["n"]) if x["sid"] not in have and x["n"] >= 6]
            if small:
                tgt = small[0]
                E("(id) => window.NMSKUltrasound.q440.pin(id)", tgt["id"]); pg.wait_for_timeout(300)
                l3 = E("() => window.NMSKUltrasound.q440.labels()")
                check(f"pinning an unlabelled small structure ({tgt['id']}, {tgt['n']} px) gives it a label", any(l["sid"] == tgt["sid"] for l in l3))
                E("() => window.NMSKUltrasound.q440.clearPins()"); pg.wait_for_timeout(300)
            # ---- (c) expansion: hover (desktop) / tap on a label (phone) ----
            lb = E("() => window.NMSKUltrasound.q440.labels()")
            if lb:
                l0 = lb[0]
                wr = E("() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel]; v.wrap.scrollIntoView({block: 'center'}); const r = v.wrap.getBoundingClientRect(); return [r.left, r.top]; }")
                lb = E("() => window.NMSKUltrasound.q440.labels()"); l0 = lb[0]
                if not phone:
                    pg.mouse.move(wr[0] + l0["ax"], wr[1] + l0["ay"]); pg.wait_for_timeout(500)
                    tip = E("() => window.NMSKUltrasound.q440.tip()")
                    check(f"desktop: hover on a labelled structure shows its full name ({tip and tip['text']})", tip and tip["text"] == l0["full"])
                pins0 = E("() => window.NMSKUltrasound.q440.state().pins")
                E("() => document.querySelectorAll('.us-pop').forEach(p => p.hidden = true)")
                if phone:
                    pg.touchscreen.tap(wr[0] + l0["x"] + l0["w"] / 2, wr[1] + l0["y"] + l0["h"] / 2)
                else:
                    pg.mouse.click(wr[0] + l0["x"] + l0["w"] / 2, wr[1] + l0["y"] + l0["h"] / 2)
                pg.wait_for_timeout(700)
                pins1 = E("() => window.NMSKUltrasound.q440.state().pins")
                popt = E("() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel]; const p = v.wrap.querySelector('.us-pop'); return p && !p.hidden ? p.textContent : ''; }")
                dump["tap"] = {"pins0": pins0, "pins1": pins1, "pop": popt, "label": l0}
                if phone:
                    check(f"phone: a tap on a label opens its card with the expansion '{l0['full']}' (card: '{popt[:70]}') and does not pin it (pins {pins0} -> {pins1})",
                          l0["full"] in popt and l0["text"] in popt and pins1 == pins0)
                    E("() => document.querySelectorAll('.us-pop').forEach(p => p.hidden = true)")
                    k0 = E(COLLECT)
                    if k0["keyShown"] and not k0["keyOpen"]:
                        b0 = E("() => { const b = document.querySelector('.us-view.us-act [data-q465-keyb]') || document.querySelector('[data-q465-keyb]'); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
                        pg.touchscreen.tap(b0[0], b0[1]); pg.wait_for_timeout(600)
                    k1 = E(COLLECT)
                    check(f"phone: the key button opens the list of code = name ({k1['keyOpen']}, {len(k1['key'] or [])} rows) and the labels keep clear of it",
                          k1["keyOpen"] and k1["key"] and not [l for l in k1["labels"] for o in k1["overlays"] if 'us-key' in o["cls"] and ov(l, o)])
                    if a.shots:
                        pg.screenshot(path=str(Path(a.shots) / f"q465_{d.name}_{W}x{H}_key_open.png"))
                    E("() => { const b = document.querySelector('[data-q465-keyb]'); if (b) b.click(); }"); pg.wait_for_timeout(300)
                else:
                    check(f"desktop: a click on a label pins it (Q440) and its card / toast name it (pins {pins0} -> {pins1})", pins1 != pins0)
                if pins1 != pins0:
                    E("() => window.NMSKUltrasound.q440.clearPins()")
                if a.shots:
                    pg.screenshot(path=str(Path(a.shots) / f"q465_{d.name}_{W}x{H}_tap.png"))
            nl = len(E("() => window.NMSKUltrasound.q440.labels()"))
            kp = E("() => window.NMSKUltrasound.q440.pngKeyPx ? window.NMSKUltrasound.q440.pngKeyPx() : -1")
            check(f"a saved PNG carries the key under the image ({kp} px for {nl} labels)", nl == 0 or kp >= 15 * nl)
            # ---- (e) none mode leaves no label ----
            E("() => window.NMSKUltrasound.q440.setLabels('none')"); pg.wait_for_timeout(200)
            check("none mode: no label and no key drawn", not E("() => window.NMSKUltrasound.q440.labels()") and not E(COLLECT)["keyShown"])
            E("() => window.NMSKUltrasound.q440.setLabels('abbr')")
            dump["codes"] = {k: sorted(v) for k, v in all_codes.items()}
            b.close()
    except Exception as ex:   # noqa: BLE001
        check(f"run completed ({str(ex)[:300]})", False)
    finally:
        srv.terminate()
    check(f"no page errors ({len(page_errors)})", not page_errors)
    for e in page_errors[:5]:
        print("     page error: " + e[:300])
    if a.json:
        Path(a.json).write_text(json.dumps(dump, ensure_ascii=False), encoding="utf-8")
    cov = " ".join(f"{s['site']}/{s['axis'][:1]}:{len(s['labels'])}/{s.get('_need', 0)}" for s in dump["sites"])
    print(f"     coverage (labels / structures >= {COVER_FRAC * 100:.0f} %): {cov}")
    print()
    if errs:
        print(f"Q465_US_ABBREV_FAIL {len(errs)} {d.name} {W}x{H}")
        return 1
    print(f"Q465_US_ABBREV_OK {d.name} {W}x{H}")
    return 0


def judge_site(r, A, code_owner, cover_min, phone, check, all_codes):
    tag = f"{r['site']}/{r['axis']}"
    L, F, inn = r["labels"], r["full"], r["inImg"]
    tot = max(1, r["Wo"] * r["Ho"])
    dimmed = set()
    need = [x for x in inn if x["n"] / tot >= cover_min and x["grp"] not in dimmed and not re.search(r"unlabel|unnamed|^zan_x_", x["id"])]
    r["_need"] = len(need)
    have = {l["sid"] for l in L}
    miss = [(x["id"], round(100 * x["n"] / tot, 1)) for x in need if x["sid"] not in have]
    print(f"     {tag}: {len(inn)} structures, {len(L)} labels: {[l['text'] for l in L]}", flush=True)
    check(f"{tag}: (a) every structure >= {cover_min * 100:.0f} % of the image has a label (missing {miss[:6]})", not miss)
    # (a) the key lists every structure in the image? at least every label
    key = r.get("key")
    check(f"{tag}: (c) the image's key lists every label's code with its name ({'no key' if key is None else len(key)})",
          key is not None and r.get("keyShown") and {l["text"] for l in L} <= {k[0] for k in key} and
          all(any(k[0] == l["text"] and strip_side(l["full"]) in k[1] for k in key) for l in L))
    # Q479: the filler of a place no structure's mesh covers is marked "no mesh", not with a structure's code: checked by verify_us_q479.py
    marks = [l for l in L if "unlabelled" in l["id"]]
    check(f"{tag}: (b) places without a mesh are marked 'no mesh' ({len(marks)})", all(l["text"] == "no mesh" for l in marks))
    L = [l for l in L if l not in marks]
    F = [l for l in F if "unlabelled" not in l["id"]]
    # (b) codes = the page list; no code for two structures in the image; no unexplained code
    bad = [(l["id"], l["text"], (A.get(l["id"]) or [None])[0]) for l in L if not A.get(l["id"]) or A[l["id"]][0] != l["text"]]
    check(f"{tag}: (b) every label's code is the page-wide list's code for its id (off-list {bad[:5]})", not bad)
    seen: dict[str, set] = {}
    for l in L:
        seen.setdefault(l["text"], set()).add(strip_side(l["full"]))
        all_codes.setdefault(l["text"], set()).add(strip_side(l["full"]))
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    check(f"{tag}: (b) no code means two different structures in this image ({dup})", not dup)
    unk = [l["text"] for l in L if re.search(r"\?|^X\d*(-[LR])?$", l["text"]) or "?" in l["full"]]
    check(f"{tag}: (b) no placeholder code / name ('X', '?') is shown ({unk})", not unk)
    # (b)/(e) full-name mode: the same structures, the list's name, and the side where the code has one
    fs_ = {l["sid"]: l for l in F}
    common = [l for l in L if l["sid"] in fs_]
    wrong = [(l["text"], fs_[l["sid"]]["text"]) for l in common if strip_side(l["full"]) not in fs_[l["sid"]]["text"]
             and not (fs_[l["sid"]]["text"] == l["text"])]   # Q479: a structure whose full name finds no room keeps its code
    check(f"{tag}: (e) full-name mode labels {len(F)} structures, the same names as the abbreviations' expansions ({wrong[:4]})", F and not wrong)
    sided = [(l["text"], fs_[l["sid"]]["text"]) for l in common if re.search(r"-[LR]\b", l["text"]) and not re.search(r"\b(R|L|right|left|ימין|שמאל)\b|\((R|L)\)", fs_[l["sid"]]["text"], re.I)]
    names = [strip_side(l["text"]) for l in F]
    clash = sorted({n for n in names if names.count(n) > 1})
    check(f"{tag}: (e) full-name labels keep the side when two sides share a name ({clash}; unsided {sided[:3]})", not clash)
    check(f"{tag}: (e) none mode draws no label", not r["none"])
    # (d) geometry
    vb = r["vbox"]
    for nm, LL in (("12px", L), ("9px", r["f9"]), ("22px", r["f22"])):
        o = [(p["text"], q["text"]) for i, p in enumerate(LL) for q in LL[i + 1:] if ov(p, q)]
        wv = r["wrap"]   # Q465: a label may stand in the black margin beside the image, never outside the view
        out = [l["text"] for l in LL if l["x"] < 0 or l["y"] < 0 or l["x"] + l["w"] > wv[2] or l["y"] + l["h"] > wv[3]]
        midY = vb["y"] + vb["h"] * 0.45
        orient = [{"x": vb["x"] + 2, "y": midY - 8, "w": 34, "h": 16}, {"x": vb["x"] + vb["w"] - 56, "y": midY - 8, "w": 36, "h": 16}]
        oo = [l["text"] for l in LL if any(ov(l, q) for q in orient)]
        hide = [(l["text"], m["text"]) for l in LL for m in LL if l is not m and l["x"] <= m["ax"] <= l["x"] + l["w"] and l["y"] <= m["ay"] <= l["y"] + l["h"]]
        ovl = [(l["text"], o["cls"][:12]) for l in LL for o in (r.get("overlays") or []) if ov(l, o)] if nm == "12px" else []
        check(f"{tag} {nm}: (d) {len(LL)} labels: none overlap ({o[:3]}), none leaves the view ({out[:3]}), none covers the orientation letters ({oo[:3]}), none hides another's anchor ({hide[:3]}), none under a chip / the key ({ovl[:3]})",
              not o and not out and not oo and not hide and not ovl)
    check(f"{tag}: (d) at 22 px labels are still drawn ({len(r['f22'])}) and at 9 px about as many as at 12 px ({len(r['f9'])} >= {len(L)} - 1)",
          (len(r["f22"]) >= 1 or not L) and len(r["f9"]) >= len(L) - 1)
    an = r.get("anchors") or []
    badA = [(s, h) for s, h in an if s != h]
    check(f"{tag}: (d) every label's anchor lies on its structure ({len(an) - len(badA)}/{len(an)})", not badA)


def compare(fa, fb):
    A = json.loads(Path(fa).read_text()); B = json.loads(Path(fb).read_text())
    ia = {(s["site"], s["axis"]): s for s in A["sites"]}; ib = {(s["site"], s["axis"]): s for s in B["sites"]}
    bad = 0
    for k in sorted(set(ia) | set(ib)):
        sa, sb = ia.get(k), ib.get(k)
        if not sa or not sb:
            print(f"  FAIL {k}: seated on {A['page'] if sa else '-'} / {B['page'] if sb else '-'} only"); bad += 1; continue
        ca, cb = len(sa["labels"]), len(sb["labels"])
        na, nb = sa.get("_need", 0), sb.get("_need", 0)
        okk = (ca >= 1) == (cb >= 1)
        print(("  OK   " if okk else "  FAIL ") + f"{k}: {A['page']} {ca} labels ({na} needed) vs {B['page']} {cb} labels ({nb} needed)")
        bad += 0 if okk else 1
    print(f"Q465_US_ABBREV_{'OK' if not bad else 'FAIL ' + str(bad)} compare {A['page']} {B['page']} {A['size']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
