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
  E  the on-model tags read "insertion k/N · <target>"; no page errors.

  python3 scripts/anatomy/q535/verify_multi_q535.py <page dir> [--size 1400x800] [--shots DIR]   -> Q535_MULTI_OK / Q535_MULTI_FAIL n
"""
import json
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

            errs = [e for e in Q.V.ERRS]
            say(not errs, f"E no page errors ({errs[:3]})")
        finally:
            b.close(); srv.kill()
    print("Q535_MULTI_OK" if bad == 0 else f"Q535_MULTI_FAIL {bad}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
