#!/usr/bin/env python3
"""Fail if a relative markdown link in this project's docs does not resolve.

একটা ভাঙা ডকুমেন্টেশন লিংক কোনো লিংক না থাকার চেয়েও খারাপ — কারণ সেটা দাবি
করে যে ফাইলটা আছে।

A broken documentation link is worse than no link, because it asserts that
a file exists. This runs in ``make verify`` for one specific reason: the
backend package was restructured once (ADR 0008) and every path reference
in four long documents had to move with it. Catching that by reading is
not reliable; catching it by walking the links is.

Vendored directories are excluded: ``*-skills/`` holds third-party skill
documents whose own companion files were never shipped with them, and
their broken links are not this project's to fix.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Directories whose markdown is not ours to repair.
EXCLUDED = {"node_modules", ".venv", "dist", "build", ".git"}

#: A link target containing this is a deliberate placeholder for a reader
#: to replace (the CI badge naming a GitHub account that does not exist
#: yet), not a mistake.
PLACEHOLDER = "…"

LINK = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


def _skip(path: Path) -> bool:
    parts = set(path.parts)
    if parts & EXCLUDED:
        return True
    return any(part.endswith("-skills") for part in path.parts)


def main() -> int:
    broken: list[str] = []
    checked = 0
    for md in sorted(ROOT.rglob("*.md")):
        if _skip(md.relative_to(ROOT)):
            continue
        for label, target in LINK.findall(md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            if PLACEHOLDER in target:
                continue
            checked += 1
            # Strip the anchor: a heading is not a file.
            resolved = (md.parent / target.split("#")[0]).resolve()
            if not resolved.exists():
                broken.append(f"{md.relative_to(ROOT)}: [{label[:48]}] → {target}")

    if broken:
        print(f"✗ {len(broken)} broken documentation link(s) of {checked} checked:")
        for item in broken:
            print(f"    {item}")
        return 1
    print(f"✓ {checked} relative documentation links all resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main())
