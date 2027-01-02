#!/usr/bin/env python3
"""Q535: several origins / insertions and fascial attachments in the Attachments panel -- browser check on one Base page.

Owner, 2026-12-31 (translated): "Many tissues have several origins and/or several insertions ... e.g. the multiple insertion points of
semimembranosus, the ITB's attachment in several places. Also handle attachments to fascia, e.g. gluteus medius and gluteus maximus
attaching to the ITB."

  A  semimembranosus (right): the card lists its insertions numbered 1/N..N/N in the curated order, each with a status badge and a source;
     every drawn marker of a soft-tissue row sits ON its target mesh (popliteus, tibial collateral ligament, medial meniscus ...), the
     others on bone (projection shift <= 3 mm);
  B  "show the other end" from the origin steps through the placed insertions (1st press -> first, 3rd press -> second) and the line
     follows the current pair; a card row click flies to that exact point;
  C  gluteus maximus and tensor fasciae latae: an insertion marker on the iliotibial tract mesh; the gluteus maximus one is badged contested;
  D  biceps brachii: the bicipital-aponeurosis insertion sits on the antebrachial fascia mesh; the card names it rule-based (contact rule);
  E  the on-model tags read "insertion k/N · <target>"; no page errors;
  F  (Q540) every forearm / hand structure of data/anatomy/attachments_q535.json that is drawn on the right side: each marker is numbered,
     and sits on the very bone or soft-tissue mesh its curated row names (projection shift <= 3 mm); the lumbricals have an item; the two
     mesh heads of flexor digitorum superficialis, the septal / membrane / retinacular targets and the contested rows are among them;
  G  (Q558) the same for the leg, ankle and foot structures; extensor digitorum longus ends on eight phalanges, flexor digitorum longus and
     brevis on four each, tibialis posterior on seven foot bones or more; the foot lumbricals and the two extensor retinacula have items;
     (Q566) the same for hip, thigh, pelvic floor and knee ligaments; the superior fibular retinaculum, which has no mesh, lists its rows and
     draws nothing, and no mesh carries its name: the sheets the source labels so are named inferior extensor retinaculum;
     (Q571) the same for shoulder, arm, elbow, chest wall, abdominal wall, diaphragm and back; the midline structures on their one side;
     the two structures without a mesh list their rows and draw nothing; the crura reach L1-L3 on the right and L1-L2 on the left; the cuff
     tendons, the two intermuscular septa and the layers of the thoracolumbar fascia are among the soft targets;
  H  (Q577) the same for neck and head, both sides and the midline structures; the soft targets that matter (zygomatic arch, disc of the jaw
     joint, tendinous ring, sclera, tarsus, lip skin, tongue ...) carry a marker; skin, sclera and organ are named in Hebrew on the card; the
     structures whose source mesh lies off its bones list their rows; a real click on the stylohyoid ligament opens the ligament's record;
  T  (Q540) tags at 1400x800, 820x1180 and 390x844 (with --size: at that size only): for semimembranosus, four hand / forearm structures and (Q558) tibialis posterior
     no two visible tags overlap (DOM rectangles), at rest and in 12 steps of an orbit; every visible tag has a leader line that starts at
     its point and ends at its tag; from step to step hardly any tag jumps against its point; a still camera keeps the layout;
  P  (Q540) a structure picked in the panel leaves the panel open (it folded to its tab on a phone and an upright tablet, under the Selected
     window) and its card is in sight; the Selected window is on screen or one tap away in its tab;
     the search box is in sight when the panel opens; x after a search and a pick closes without the keep / discard question.

  python3 scripts/anatomy/q535/verify_multi_q535.py <page dir> [--size 1400x800] [--shots DIR]   -> Q535_MULTI_OK / Q535_MULTI_FAIL n
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import numpy as np                          # noqa: E402

ST = "() => __att451State()"
MK = "() => NMSKAttach.markers()"
ON = "(i) => { const r = __q339.api().list()[i]; return r ? {id: r.id, cat: r.cat} : null; }"
CARD = """() => { const c = document.querySelector('#nm-att .att-card'); if (!c) return null;
  const rows = s => [...c.querySelectorAll(s)].map(li => ({num: (li.querySelector('.att-num') || {}).innerText || '', t: li.innerText.slice(0, 160),
     st: li.querySelector('.att-ok') ? 'verified' : li.querySelector('.att-ctd') ? 'contested' : li.querySelector('.att-unv') ? 'unverified' : '',
     cite: !!li.querySelector('.att-cite'), doi: !!li.querySelector('.att-cite a[href^="https://doi.org/"]'), mn: li.getAttribute('data-mn'), detail: li.classList.contains('att-detail')}));
  return {org: rows('[data-att=org] > li'), ins: rows('[data-att=ins] > li'), msg: (c.querySelector('[data-att=msg]') || {}).innerText || ''}; }"""


RECTS = """() => ({v: [innerWidth, innerHeight], tags: [...document.querySelectorAll('.att-tag')].filter(e => !e.hidden && e.checkVisibility()).map(e => { const r = e.getBoundingClientRect();
   return {t: e.textContent, x: r.left, y: r.top, X: r.right, Y: r.bottom, cov: ((document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2) || {}).tagName !== "CANVAS")}; }).filter(r => r.X > 0 && r.Y > 0 && r.x < innerWidth && r.y < innerHeight),
  leads: [...document.querySelectorAll('.att-lead')].map(p => ({n: +p.getAttribute('data-n'), d: p.getAttribute('d').match(/-?[0-9.]+/g).map(Number)}))})"""
FIRST27 = """semimembranosus iliotibial_tract tensor_fasciae_latae gluteus_maximus gluteus_medius biceps_femoris sartorius gracilis semitendinosus plantaris
 tibialis_posterior fibularis_longus extensor_digitorum_longus flexor_digitorum_longus pectoralis_major latissimus_dorsi deltoid biceps_brachii triceps_brachii trapezius
 serratus_anterior rectus_abdominis external_oblique gastrocnemius soleus vastus_lateralis vastus_medialis""".split()
LEG7 = ["plantaris", "tibialis_posterior", "fibularis_longus", "extensor_digitorum_longus", "flexor_digitorum_longus", "gastrocnemius", "soleus"]
NO_MESH, MIDLINE = "peroneal_retinaculum", "external_anal_sphincter"      # Q566
THIGH_NEW = {("tensor_fasciae_latae", "o", 1), ("gluteus_medius", "o", 2), ("gracilis", "o", 1), ("vastus_lateralis", "i", 1), ("vastus_medialis", "i", 1)}      # rows Q566 added to Q535 structures
Q571_AT = 132          # the first Q571 structure in the data file (order of the file)
TRUNK_MID = ["diaphragm", "linea_alba", "supraspinous_ligament", "interspinous_ligament", "nuchal_ligament", "intertransverse_ligament", "anterior_longitudinal_ligament",
             "posterior_longitudinal_ligament", "ligamenta_flava", "interclavicular_ligament"]
TRUNK_NO_MESH = ["superior_transverse_scapular_ligament", "central_tendon_diaphragm"]
TRUNK_Q535 = ["pectoralis_major", "latissimus_dorsi", "deltoid", "biceps_brachii", "triceps_brachii", "trapezius", "serratus_anterior", "rectus_abdominis", "external_oblique"]
Q577_AT = 203          # the first Q577 structure
NECK_MID = ["procerus", "transverse_arytenoid", "median_cricothyroid_ligament", "median_thyrohyoid_ligament"]
NECK_NO_MESH = ["omohyoid_intermediate_tendon", "temporalis_tendon"]      # tendon records without a mesh of their own, measured from the muscle
NECK_EMPTY = ["lateral_thyrohyoid_ligament", "posterior_cricoarytenoid"]  # the source mesh lies off its bones on these bodies: rows listed (one point at most)
SIZES = [(1400, 800), (820, 1180), (390, 844)]
TAG_KEYS = [("semimembranosus", "i", 260), ("flexor_digitorum_superficialis", "i", 260), ("adductor_pollicis", None, 180), ("dorsal_interossei_hand", None, 220), ("lumbricals_hand", None, 220),
            ("tibialis_posterior", "i", 200), ("flexor_digitorum_brevis", "i", 200)]      # the last one: tags below the shortened canvas at 820x1180 (Q558)


def overlaps(tags):
    out = []
    for i, a in enumerate(tags):
        for b in tags[i + 1:]:
            if min(a["X"], b["X"]) - max(a["x"], b["x"]) > 0.5 and min(a["Y"], b["Y"]) - max(a["y"], b["y"]) > 0.5:
                out.append((a["t"], b["t"]))
    return out


def tags_at(pl, src, w, h, say, shots):
    """T: the tag layout at one screen size."""
    srv, b, pg = Q.V.open_page(pl, Q.page_copy(src, False), w, h)
    try:
        Q.wait_ready(pg)
        pg.wait_for_function("() => window.__att451State && __att451State().loaded", timeout=60000)
        pg.evaluate("() => NMSKAttach.open()"); pg.wait_for_timeout(2000)
        q = pg.evaluate("""() => { const e = document.getElementById('att-q'), r = e.getBoundingClientRect(), t = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2); return !!t && e === t; }""")
        say(q, f"P {w}x{h} the search box is in sight, and nothing lies on it, when the panel opens: {q}")
        # a search and a pick are not changes to keep: x closes at once; a changed filter still asks
        try:
            ans = []
            for act in ("pick", "filter"):
                pg.fill("#att-q", "semimem"); pg.wait_for_timeout(500)
                pg.click('#nm-att .att-res button[data-pick="semimembranosus"]', timeout=60000); pg.wait_for_timeout(900)
                if act == "filter":
                    pg.click('#nm-att [data-ro="i"]'); pg.wait_for_timeout(600)
                pg.click("#nm-att-x", timeout=60000); pg.wait_for_timeout(700)
                ans.append(pg.evaluate("() => ({asked: !!document.getElementById('nm-wq'), open: !document.getElementById('nm-att').hidden})"))
                if act == "pick":
                    pg.evaluate("() => NMSKAttach.open()"); pg.wait_for_timeout(1500)
            if ans[1]["asked"]:
                pg.click("#nm-wq [data-a=discard]"); pg.wait_for_timeout(700)
            say(not ans[0]["asked"] and not ans[0]["open"] and ans[1]["asked"], f"P {w}x{h} x after a search and a pick closes without a question {ans[0]}; after a changed filter it asks {ans[1]}")
        except Exception as ex:
            say(False, f"P {w}x{h} a search, a pick and x by real clicks: {str(ex).splitlines()[0][:90]}; the panel folded away: " + str(pg.evaluate("() => document.getElementById('nm-att').classList.contains('q406-fold')")))
        pg.evaluate("() => { NMSKAttach.unpick(); NMSKAttach.open(); }"); pg.wait_for_timeout(1500)
        pg.fill("#att-q", ""); pg.wait_for_timeout(300)
        for k, role, dist in TAG_KEYS:
            pg.evaluate("(k) => NMSKAttach.pick(k, 'r', 'o')", k); pg.wait_for_timeout(900)
            if k == TAG_KEYS[0][0]:
                p = pg.evaluate("""() => { const a = document.getElementById('nm-att'), c = a.querySelector('.att-card'), s = document.getElementById('ss-panel'), r = c.getBoundingClientRect(), b = a.getBoundingClientRect();
                  const y = Math.max(r.top, b.top) + 14, t = document.elementFromPoint((r.left + r.right) / 2, y);
                  return {fold: a.classList.contains('q406-fold'), card: !!t && c.contains(t), sel: !!s && !s.hidden && (!s.classList.contains('q406-fold') || !!document.querySelector('#q406-tabs button[data-s="#ss-panel"]'))}; }""")
                say(not p["fold"] and (p["card"] or w > 900) and p["sel"], f"P {w}x{h} after a pick: panel folded away {p['fold']}, its card in sight {p['card']}, the Selected window reachable {p['sel']}")
            mk = [m for m in pg.evaluate(MK) if m["k"] == k and m["s"] == "r" and (role is None or m["role"] == role)]
            if not mk:
                say(False, f"T {w}x{h} {k}: no marker on this page"); continue
            c = np.mean([m["xyz"] for m in mk], axis=0).tolist()
            pg.evaluate("(a) => __q339.api().focus(a[0], a[1])", [c, dist]); pg.wait_for_timeout(1100)
            if shots:
                pg.screenshot(path=str(shots / f"q540_tags_{k}_{w}x{h}_{src.name}.png"))
            rest = pg.evaluate(RECTS)
            for _ in range(12):                      # Q558: a slow machine may still show the frame before the flight: read until two reads agree
                pg.wait_for_timeout(400); again = pg.evaluate(RECTS)
                if again == rest:
                    break
                rest = again
            inside = pg.evaluate("""(k) => { const c = [...document.querySelectorAll('canvas')].map(e => e.getBoundingClientRect()).sort((a, b) => b.width * b.height - a.width * a.height)[0];
              return NMSKAttach.markers().filter(m => m.k === k && m.s === 'r' && m.screen && m.screen[0] > c.left && m.screen[0] < Math.min(c.right, innerWidth) && m.screen[1] > c.top && m.screen[1] < Math.min(c.bottom, innerHeight)).length; }""", k)
            bad, seen, jumps, moves, prev, lead_bad = overlaps(rest["tags"]), len(rest["tags"]), 0, 0, None, 0
            steps = [rest]
            pg.mouse.move(w * 0.42, h * 0.30); pg.mouse.down()
            for q in range(1, 13):
                pg.mouse.move(w * 0.42 + 6 * q, h * 0.30 + 2 * q); pg.wait_for_timeout(90)
                steps.append(pg.evaluate(RECTS))
            pg.mouse.up(); pg.wait_for_timeout(300)
            a1 = pg.evaluate(RECTS); pg.wait_for_timeout(500); a2 = pg.evaluate(RECTS)
            for s in steps[1:]:
                bad += overlaps(s["tags"]); seen = min(seen, len(s["tags"]))
            for s in steps:
                T = {}
                lead_bad += len(s["leads"]) != len(s["tags"])
                for L, t in zip(s["leads"], s["tags"]):
                    x0, y0, x1, y1 = L["d"]
                    lead_bad += not (t["x"] - 1.5 <= x1 <= t["X"] + 1.5 and t["y"] - 1.5 <= y1 <= t["Y"] + 1.5)
                    T[L["n"]] = (t["x"] - x0, t["y"] - y0)
                if prev:
                    for n in T:
                        if n in prev:
                            moves += 1; jumps += abs(T[n][0] - prev[n][0]) + abs(T[n][1] - prev[n][1]) > 2
                prev = T
            cov = [t["t"] for t in rest["tags"] if t["cov"]]
            say(len(rest["tags"]) == inside and not cov, f"T {w}x{h} {k}: every point on the canvas has a tag ({len(rest['tags'])} of {inside}), none under a panel {cov[:3]}")
            say(seen >= 2 and not bad, f"T {w}x{h} {k}: {len(rest['tags'])} tags at rest for {inside} points on the canvas, {len(bad)} overlapping pair(s) over {len(steps)} camera positions {bad[:2]}")
            say(steps[0]["leads"] and not lead_bad, f"T {w}x{h} {k}: every visible tag has its leader line, ending at the tag ({lead_bad} wrong)")
            say(moves and jumps <= 0.12 * moves and a1 == a2, f"T {w}x{h} {k}: {jumps} of {moves} tag steps changed place against their point; a still camera keeps the layout: {a1 == a2}")
    finally:
        b.close(); srv.kill()


def main():
    a = sys.argv[1:]
    src = Path(a[0]); w, h = 1400, 800
    if "--size" in a:
        w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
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
            pg.wait_for_function("() => window.__att451State && __att451State().loaded", timeout=60000)
            pg.evaluate("() => NMSKAttach.open()"); pg.wait_for_timeout(2500)

            def picked(k, s="r"):
                pg.evaluate("(a) => NMSKAttach.pick(a[0], a[1], 'o')", [k, s]); pg.wait_for_timeout(1200)
                return [m for m in pg.evaluate(MK) if m["k"] == k and m["s"] == s]

            def on_target(mks):
                out = []
                for m in mks:
                    o = pg.evaluate(ON, m["bi"])
                    ok = o is not None and m["shift"] <= 3.0 and (o["id"] in m["tm"] if m.get("tm") else o["cat"] == "bone")
                    out.append((ok, m, o))
                return out

            # A. semimembranosus
            mks = picked("semimembranosus")
            card = pg.evaluate(CARD)
            ins = [r for r in (card or {}).get("ins", []) if not r["detail"]]
            nums = [r["num"] for r in ins]
            N = len(ins)
            say(N >= 5 and nums == [f"{k}/{N}" for k in range(1, N + 1)], f"A semimembranosus: {N} numbered insertions in order {nums}")
            say(all(r["st"] and r["cite"] for r in ins) and any(r["doi"] for r in ins), f"A every insertion row has a status badge and a source; DOI links present ({sum(r['doi'] for r in ins)})")
            for r in ins:
                print("       ", r["num"], r["st"], r["t"].split("\n")[0][:110], flush=True)
            ot = on_target(mks)
            soft = [x for x in ot if x[1].get("tm")]
            say(ot and all(x[0] for x in ot) and len(soft) >= 2, f"A {len(mks)} marker(s), each on its target ({len(soft)} on soft tissue): " +
                "; ".join(f"{m['role']}{m['num'] or ''} on {o and o['id']} ({m['shift']:.1f} mm)" for _, m, o in ot))
            if shots:
                ii = [m for m in mks if m["role"] == "i"]
                if ii:
                    c = np.mean([m["xyz"] for m in ii], axis=0).tolist()
                    pg.evaluate("(p) => __q339.api().focus(p, 260)", c); pg.wait_for_timeout(1200)
                    pg.screenshot(path=str(shots / f"q535_sm_{src.name}.png"))

            # B. other end steps through the insertions; the line follows; a row click flies to that point
            pins = [m for m in mks if m["role"] == "i"]
            seen = []
            for k in range(2 * len(pins)):
                pg.click("#att-other"); pg.wait_for_timeout(900)
                s = pg.evaluate(ST)
                if s["pick"]["end"] == "i":
                    seen.append(s["pick"]["ix"]["i"])
            say(len(pins) >= 2 and sorted(set(seen)) == list(range(len(pins))), f"B 'show the other end' visited insertions {seen} of {len(pins)} placed")
            s = pg.evaluate(ST)
            say(s["line"] and s["drawn"]["line"] == 1, f"B the line between the current pair is drawn ({s['drawn']['line']})")
            card = pg.evaluate(CARD)
            tgt = next((r for r in card["ins"] if r["mn"] and r["num"] and r["num"] != "1/" + r["num"].split("/")[1]), None)
            if tgt:
                n0 = (s["fly"] or {}).get("n", 0)
                pg.click(f'#nm-att [data-att=ins] > li[data-mn="{tgt["mn"]}"] b'); pg.wait_for_timeout(1300)
                s2 = pg.evaluate(ST); cam = pg.evaluate("() => __q339.cam()")
                mm = [m for m in pg.evaluate(MK) if m["n"] == int(tgt["mn"])]
                dt = float(np.linalg.norm(np.array(cam["tgt"]) - np.array(mm[0]["xyz"]))) if mm else 1e9
                say(s2["fly"]["n"] == n0 + 1 and dt <= 1.0, f"B a card row ({tgt['num']}) flies to that exact point (|target - point| {dt:.2f} mm)")
                tags = pg.evaluate(ST)["tags"]
                say(any("/" in t and "·" in t for t in tags), f"E the tags carry the number and the target: {tags[:4]}")
            else:
                say(False, "B no second placed insertion row to click")

            # C. gluteus maximus / TFL -> iliotibial tract
            for k, want_ct in (("gluteus_maximus", True), ("tensor_fasciae_latae", False)):
                mks = picked(k)
                itb = [m for m in mks if m["role"] == "i" and m.get("tm") and any("iliotibial_tract" in t for t in m["tm"])]
                ot = on_target(itb)
                st_ok = (itb and itb[0]["st"] == "contested") if want_ct else (itb and itb[0]["st"] == "verified")
                say(itb and all(x[0] for x in ot) and st_ok, f"C {k}: insertion on the iliotibial tract mesh " +
                    "; ".join(f"{o and o['id']} ({m['shift']:.1f} mm, {m['st']})" for _, m, o in ot))
                if shots and itb:
                    pg.evaluate("(p) => __q339.api().focus(p, 420)", itb[0]["xyz"]); pg.wait_for_timeout(1200)
                    pg.screenshot(path=str(shots / f"q535_{k}_{src.name}.png"))

            # D. biceps brachii aponeurosis
            mks = picked("biceps_brachii")
            ap = [m for m in mks if m["role"] == "i" and m.get("tm") and any("antebrachial_fascia" in t for t in m["tm"])]
            ot = on_target(ap)
            card = pg.evaluate(CARD)
            row = next((r for r in card["ins"] if "aponeurosis" in r["t"].lower()), None)
            say(ap and all(x[0] for x in ot) and row and ("Mesh contact" in row["t"] or "mesh contact" in row["t"].lower()),
                f"D biceps brachii: the aponeurosis insertion on {[o and o['id'] for _, _, o in ot]}; card row: {row and row['t'][:140]!r}")
            if shots and ap:
                pg.evaluate("(p) => __q339.api().focus(p, 260)", ap[0]["xyz"]); pg.wait_for_timeout(1200)
                pg.screenshot(path=str(shots / f"q535_biceps_{src.name}.png"))

            # F. forearm and hand: every drawn row on the mesh its curated row names
            data = json.loads((Path(__file__).resolve().parents[3] / "data" / "anatomy" / "attachments_q535.json").read_text(encoding="utf-8"))["structures"]

            def on_rows(keys, sides="r", only=None):
                """Pick each structure; every marker of these sides against the curated row it is numbered by. bones = the insertion bones, right."""
                tot = soft = ct = 0; wrong = []; none = []; bones = {}
                for k, sd in [(k, sd) for k in keys for sd in sides]:
                    pg.evaluate("(a) => NMSKAttach.pick(a[0], a[1], 'o')", [k, sd]); pg.wait_for_timeout(350)
                    mks = [m for m in pg.evaluate(MK) if m["k"] == k and m["s"] == sd]
                    if not mks:
                        none.append(f"{k} {sd}" if len(sides) > 1 else k)
                    for ok, m, o in on_target(mks):
                        rows = [r for r in data[k]["rows"] if r["r"] == m["role"]]
                        j = int(str(m["num"]).split("/")[0]) - 1 if m.get("num") else 0
                        if only and (k, m["role"], j) not in only:
                            continue
                        tg = (rows[j].get("tg") or {}) if j < len(rows) else {}
                        want = tg.get("mesh") or tg.get("bone") or []
                        hit = o is not None and any(w in o["id"] for w in want)
                        tot += 1; soft += bool(m.get("tm")); ct += m.get("st") == "contested"
                        if o and sd == "r" and m["role"] == "i" and not m.get("tm"):
                            bones.setdefault(k, set()).add(o["id"])
                        if not (ok and hit):
                            wrong.append(f"{k} {sd} {m['role']}{m.get('num')} on {o and o['id']} ({m['shift']:.1f} mm), wanted {want[:1]}")
                return tot, soft, ct, wrong, none, bones

            keys = list(data)[27:64]
            tot, soft, ct, wrong, none, _ = on_rows(keys)
            say(len(keys) >= 35 and tot >= 100 and soft >= 40 and ct >= 4 and not wrong, f"F {len(keys)} forearm / hand structures: {tot} right-side markers, {soft} on soft tissue, {ct} contested; {len(wrong)} off their target {wrong[:6]}")
            say(set(none) <= {"palmaris_brevis"}, f"F structures with no marker at all: {none}")
            mks = picked("flexor_digitorum_superficialis")
            say({m["bi"] for m in mks if m["role"] == "i"} and len({m["bi"] for m in mks if m["role"] == "i"}) == 4, "F flexor digitorum superficialis: four insertions on four different middle phalanges")

            # G. leg, ankle and foot (Q558)
            keys = LEG7 + [k for k in list(data)[64:97] if k != NO_MESH]
            tot, soft, ct, wrong, none, bones = on_rows(keys, "rl")
            say(len(keys) >= 39 and tot >= 400 and soft >= 140 and ct >= 8 and not wrong, f"G {len(keys)} leg / ankle / foot structures: {tot} markers, both sides, {soft} on soft tissue, {ct} contested; {len(wrong)} off their target {wrong[:8]}")
            say(not none, f"G structures with no marker at all: {none}")
            n = {k: len(bones.get(k, ())) for k in ("extensor_digitorum_longus", "flexor_digitorum_longus", "flexor_digitorum_brevis", "tibialis_posterior", "dorsal_interossei_foot", "plantar_interossei")}
            say(n["extensor_digitorum_longus"] == 8 and n["flexor_digitorum_longus"] == 4 and n["flexor_digitorum_brevis"] == 4 and n["tibialis_posterior"] >= 7 and n["dorsal_interossei_foot"] == 3 and n["plantar_interossei"] == 3,
                f"G different bones carrying an insertion: {n}")
            # G. hip, thigh, pelvic floor, knee ligaments (Q566)
            keys = [k for k in list(data)[97:Q571_AT] if k != MIDLINE]
            tot, soft, ct, wrong, none, bones = on_rows(keys, "rl")
            for kk, sd, only in (([MIDLINE], "m", None), (sorted({k for k, _, _ in THIGH_NEW}), "rl", THIGH_NEW)):
                t2, s2, c2, w2, n2, _ = on_rows(kk, sd, only)
                tot, soft, ct, wrong, none = tot + t2, soft + s2, ct + c2, wrong + w2, none + n2
            say(len(keys) >= 34 and tot >= 320 and soft >= 120 and ct >= 15 and not wrong, f"G {len(keys) + 1} hip / thigh / pelvic floor / knee structures: {tot} markers, {soft} on soft tissue, {ct} contested; {len(wrong)} off their target {wrong[:8]}")
            say(not none, f"G structures of this region with no marker at all: {none}")
            pg.evaluate("(a) => NMSKAttach.pick(a[0], a[1], 'o')", [NO_MESH, "r"]); pg.wait_for_timeout(350)
            c, mk = pg.evaluate(CARD) or {"org": [], "ins": []}, [m for m in pg.evaluate(MK) if m["k"] == NO_MESH]
            say(len(c["org"]) + len(c["ins"]) == len(data[NO_MESH]["rows"]) and not mk, f"G {NO_MESH}: no mesh, {len(c['org']) + len(c['ins'])} rows listed, {len(mk)} markers")
            nm = pg.evaluate("() => __q339.api().list().filter(r => r && /retinaculum/.test(r.id)).map(r => [r.id, r.name])")
            got = {i: n for i, n in nm if "peroneal_retinaculum" in i or "superior_fibular_retinaculum" in i}
            say(got and all(re.match("inferior extensor retinaculum", n or "", re.I) for n in got.values()) and not [n for _, n in nm if re.search("fibular|peroneal", n or "", re.I)], f"G names of the two sheets the source labels superior fibular retinaculum: {got}")

            # G. shoulder, arm, elbow, chest wall, abdominal wall, diaphragm, back (Q571)
            new = list(data)[Q571_AT:Q577_AT]
            keys = [k for k in new if k not in TRUNK_MID + TRUNK_NO_MESH and k != "transversalis_fascia"] + TRUNK_Q535
            tot, soft, ct, wrong, none, _ = on_rows(keys, "rl")
            for kk, sd in ((TRUNK_MID, "m"), (["transversalis_fascia"], "r")):      # one mesh for both sides
                t2, s2, c2, w2, n2, _ = on_rows(kk, sd)
                tot, soft, ct, wrong, none = tot + t2, soft + s2, ct + c2, wrong + w2, none + n2
            say(len(new) == 71 and tot >= 1000 and soft >= 360 and ct >= 8 and not wrong, f"G {len(new) + len(TRUNK_Q535)} shoulder / arm / elbow / trunk structures: {tot} markers, {soft} on soft tissue, {ct} contested; {len(wrong)} off their target {wrong[:8]}")
            say(not none, f"G structures of this region with no marker at all: {none}")
            for k in TRUNK_NO_MESH:
                pg.evaluate("(a) => NMSKAttach.pick(a[0], a[1], 'o')", [k, "r"]); pg.wait_for_timeout(350)
                c, mk = pg.evaluate(CARD) or {"org": [], "ins": []}, [m for m in pg.evaluate(MK) if m["k"] == k]
                n = len([x for x in c["org"] + c["ins"] if not x["detail"]])
                say(n == len(data[k]["rows"]) and not mk, f"G {k}: no mesh, {n} rows listed, {len(mk)} markers")
            mks = picked("diaphragm", "m")
            cr = {}
            for m in mks:
                o = pg.evaluate(ON, m["bi"])
                if o and "vertebra_l" in o["id"]:
                    cr.setdefault("right" if m["xyz"][0] > 0 else "left", set()).add(o["id"].split("vertebra_")[1])
            say(cr == {"right": {"l1", "l2", "l3"}, "left": {"l1", "l2"}}, f"G crura of the diaphragm on the vertebral bodies: {({s: sorted(v) for s, v in cr.items()})}")
            need = {"supraspinatus": "infraspinatus", "coracobrachialis": "biceps_brachii", "biceps_brachii": "glenoid_labrum", "triceps_brachii": "intermuscular_septum_of_arm", "brachialis": "intermuscular_septum_of_arm",
                    "latissimus_dorsi": "posterior_layer_", "internal_oblique": "posterior_layer_", "transversus_abdominis": "middle_layer_", "deltoid": "trapezius", "serratus_posterior_inferior": "posterior_layer_"}
            miss = [k for k, t in need.items() if not any(t in i for m in picked(k) for i in m.get("tm") or [])]
            say(not miss, f"G {len(need)} soft-tissue attachments that matter clinically are drawn on their mesh; missing: {miss}")

            # H. neck and head (Q577)
            new = list(data)[Q577_AT:]
            keys = [k for k in new if k not in NECK_MID + NECK_NO_MESH + NECK_EMPTY]
            tot, soft, ct, wrong, none, _ = on_rows(keys, "rl")
            t2, s2, c2, w2, n2, _ = on_rows(NECK_MID, "m")
            tot, soft, ct, wrong, none = tot + t2, soft + s2, ct + c2, wrong + w2, none + n2
            say(len(new) == 85 and tot >= 590 and soft >= 220 and ct >= 20 and not wrong, f"H {len(new)} neck / head structures: {tot} markers, {soft} on a named mesh (soft tissue or jaw), {ct} contested; {len(wrong)} off their target {wrong[:8]}")
            say(not none, f"H structures of this region with no marker at all: {none}")
            for k in NECK_NO_MESH + NECK_EMPTY:
                picked(k); c = pg.evaluate(CARD) or {"org": [], "ins": []}
                n = len([x for x in c["org"] + c["ins"] if not x["detail"]])
                say(n == len(data[k]["rows"]), f"H {k}: all its {n} rows are listed")
            need = {"masseter": "zygomatic", "lateral_pterygoid": "articular_disc_of_temporomandibular", "temporalis": "temporal_fascia", "digastric": "digastric_intermediate_tendon", "splenius_capitis": "nuchal_ligament",
                    "sternohyoid": "sternoclavicular_ligament", "platysma": "pectoral_fascia", "frontalis": "epicranial_aponeurosis", "orbicularis_oculi": "superior_tarsus", "superior_oblique": "trochlea", "lateral_rectus": "sclera",
                    "levator_palpebrae_superioris": "superior_tarsus", "genioglossus": "tongue", "middle_pharyngeal_constrictor": "stylohyoid_ligament", "thyroarytenoid": "cricothyroid_ligament", "orbicularis_oris": "skin_"}
            miss = []
            for k, t in need.items():
                on = [(pg.evaluate(ON, m["bi"]) or {}).get("id", "") for m in picked(k)]
                if not any(t in i for i in on):
                    miss.append(k)
            say(not miss, f"H {len(need)} attachments that matter clinically are drawn on their mesh; missing: {miss}")
            tk = set()
            for k in ("orbicularis_oris", "lateral_rectus", "genioglossus"):
                picked(k); tk |= set(pg.evaluate("() => [...document.querySelectorAll('#nm-att .att-card .att-tk')].map(e => e.textContent.trim())"))
            say({"עור", "סקלרה", "איבר"} <= tk and not [x for x in tk if re.search("[a-z]", x)], f"H the target kinds on the cards are in Hebrew: {sorted(tk)}")
            # real clicks: the ligament's own mesh, away from every marker, with the muscles and the skin switched off
            own = {}
            for sd in "rl":
                pg.evaluate("() => NMSKAttach.unpick()")
                for cat in ("muscle", "skin", "viscera", "fascia", "artery", "vein", "nerve"):
                    pg.evaluate("(c) => { try { __q339.api().setCategoryOn(c, false); } catch (e) {} }", cat)
                for view, dist in [(v, d) for d in (110, 55, 30) for v in ("side", "front", "back")]:          # closer until the ligament is clear of every marker
                    pg.evaluate("(v) => document.querySelector('[data-view=\"' + v + '\"]').click()", view); pg.wait_for_timeout(400)
                    pg.evaluate("(x) => __q339.api().focus([x[0], 668, 20], x[1])", [27 if sd == "r" else -27, dist]); pg.wait_for_timeout(1300)
                    at = pg.evaluate("""(id) => { const A = __q339.api(), i = A.list().findIndex(r => r && r.id === id), c = A.canvas, b = c.getBoundingClientRect(), mk = NMSKAttach.markers().map(m => m.screen).filter(Boolean);
                      const G = A.geometry(i), n = G.idx.length / 3, st = Math.max(1, Math.floor(n / 90)); let hits = 0, best = null, far = 0;
                      for (let t = 0; t < n; t += st) {          // the ligament's own triangles, not the whole canvas: one pick costs up to 0.1 s
                        const q = [0, 1, 2].map(k => (G.pos[3 * G.idx[3 * t] + k] + G.pos[3 * G.idx[3 * t + 1] + k] + G.pos[3 * G.idx[3 * t + 2] + k]) / 3), s = A.toScreen(q); if (!s) continue;
                        const x = Math.round(s[0]), y = Math.round(s[1]), d = Math.min(...mk.map(v => Math.hypot(v[0] - x, v[1] - y)));
                        if (d <= far || document.elementFromPoint(x, y) !== c) continue;
                        const h = A.pick({clientX: x, clientY: y}); if (!h || h.i !== i) continue; hits++; far = d; best = [x, y]; }
                      return {hits, far, best}; }""", "zan_stylohyoid_ligament_" + sd)
                    if at["best"] and at["far"] > 22:
                        break
                if not at["best"] or at["far"] <= 22:
                    own[sd] = f"not clear of the markers {at}"; continue
                pg.mouse.click(*at["best"]); pg.wait_for_timeout(1500)
                own[sd] = (pg.evaluate(ST).get("pick") or {}).get("k")
            say(own == {"r": "stylohyoid_ligament", "l": "stylohyoid_ligament"}, f"H a click on the stylohyoid ligament opens {own}")

            errs = [e for e in Q.V.ERRS]
            say(not errs, f"E no page errors ({errs[:3]})")
        finally:
            b.close(); srv.kill()
        for W, H in ([(w, h)] if "--size" in a else SIZES):
            tags_at(pl, src, W, H, say, shots)
    print("Q535_MULTI_OK" if bad == 0 else f"Q535_MULTI_FAIL {bad}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
