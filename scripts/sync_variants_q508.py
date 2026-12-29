#!/usr/bin/env python3
"""Q508: the anatomical-variants table (data/anatomy/variants_q508.json, as the data block <script id="nmsk-variants">) and its viewer
module (viewer/variants/{variants.css, variants.js}) carried verbatim by both templates between `<!-- Q508 variants begin -->` /
`<!-- Q508 variants end -->`, right after the Q300 block (NMSKSuperseded exists; the engine reads NMSKVariants while building the scene).

    python3 scripts/sync_variants_q508.py          # rewrite both templates (inserts the marker pair after the Q300 block the first time)
    python3 scripts/sync_variants_q508.py --check  # exit 1 if a template is out of date
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = [REPO / "viewer" / "atlas_viewer.template.html", REPO / "viewer" / "zan_atlas.template.html"]
D = REPO / "viewer" / "variants"
DATA = REPO / "data" / "anatomy" / "variants_q508.json"
BEGIN, END, AFTER = "<!-- Q508 variants begin -->", "<!-- Q508 variants end -->", "<!-- Q300 html end -->"


def fragment() -> str:
    data = json.dumps(json.loads(DATA.read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    css = (D / "variants.css").read_text(encoding="utf-8").rstrip("\n")
    js = (D / "variants.js").read_text(encoding="utf-8").rstrip("\n")
    return f'<script type="application/json" id="nmsk-variants">{data}</script>\n<style>\n{css}\n</style>\n<script>\n{js}\n</script>'


def render(text: str) -> str:
    if text.count(BEGIN) == 0 and text.count(END) == 0:
        if text.count(AFTER) != 1:
            raise SystemExit("Q300 end marker must occur exactly once")
        i = text.index(AFTER) + len(AFTER)
        text = text[:i] + "\n" + BEGIN + "\n" + END + text[i:]
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("Q508 marker pair must occur exactly once")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:i] + "\n" + fragment() + "\n" + text[j:]


def main() -> int:
    check = "--check" in sys.argv
    bad = 0
    for t in TEMPLATES:
        old = t.read_text(encoding="utf-8")
        new = render(old)
        if new != old:
            if check:
                print(f"out of date: {t.relative_to(REPO)}"); bad = 1
            else:
                t.write_text(new, encoding="utf-8"); print(f"synced {t.relative_to(REPO)}")
        else:
            print(f"up to date: {t.relative_to(REPO)}")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
