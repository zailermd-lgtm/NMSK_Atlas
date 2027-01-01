#!/usr/bin/env python3
"""Q545: viewer/tendons/{tendons.css, tendon_note.js} carried verbatim by the Z template between `<!-- Q545 tendon note begin -->` /
`<!-- Q545 tendon note end -->`, right after the Q508 block. Only the Z template has the #nmsk-tendons data block it reads.

    python3 scripts/sync_tendons_q545.py [--check]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TPL = REPO / "viewer" / "zan_atlas.template.html"
D = REPO / "viewer" / "tendons"
BEGIN, END, AFTER = "<!-- Q545 tendon note begin -->", "<!-- Q545 tendon note end -->", "<!-- Q508 variants end -->"


def render(text: str) -> str:
    if BEGIN not in text and END not in text:
        i = text.index(AFTER) + len(AFTER)
        text = text[:i] + "\n" + BEGIN + "\n" + END + text[i:]
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("Q545 marker pair must occur exactly once")
    css, js = ((D / n).read_text(encoding="utf-8").rstrip("\n") for n in ("tendons.css", "tendon_note.js"))
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return f"{text[:i]}\n<style>\n{css}\n</style>\n<script>\n{js}\n</script>\n{text[j:]}"


def main() -> int:
    old = TPL.read_text(encoding="utf-8")
    new = render(old)
    if new == old:
        print("up to date: viewer/zan_atlas.template.html"); return 0
    if "--check" in sys.argv:
        print("out of date: viewer/zan_atlas.template.html"); return 1
    TPL.write_text(new, encoding="utf-8"); print("synced viewer/zan_atlas.template.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
