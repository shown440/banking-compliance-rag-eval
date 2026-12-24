#!/usr/bin/env python3
"""Every path a Dockerfile copies must exist in the repository.

A `docker build` on this machine reads the working tree. CI reads a fresh
clone, which holds only what git tracks. The two differ in ways that are
invisible locally: git cannot record an empty directory, and anything
matched by `.gitignore` is simply absent. `backend/Dockerfile` carried
`COPY scripts/ scripts/` against an empty `backend/scripts/` left behind by
a refactor — it built here for weeks and failed on every CI run with
"/scripts: not found".

This check resolves each COPY source against `git ls-files`, so the gate
fails on the developer's machine instead of in CI.

স্থানীয় build কাজ করে working tree থেকে, CI কাজ করে fresh clone থেকে — git
খালি ডিরেক্টরি রাখে না, আর `.gitignore`-এ থাকা জিনিসও রাখে না। তাই Dockerfile
যা COPY করে, তার প্রতিটা path git-এ আছে কি না এই check সেটাই দেখে।

Usage:
    python scripts/check_build_context.py
Exits non-zero on the first Dockerfile whose context is incomplete.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Each build context as CI builds it: the Dockerfile and the directory the
# `docker build` command is pointed at.
CONTEXTS: list[tuple[Path, Path]] = [
    (REPO_ROOT / "backend" / "Dockerfile", REPO_ROOT / "backend"),
    (REPO_ROOT / "frontend" / "Dockerfile", REPO_ROOT / "frontend"),
]

# `COPY [--flag=value ...] src... dest`. Sources that come from an earlier
# build stage (`--from=`) are not read from the context at all.
COPY_LINE = re.compile(r"^\s*(COPY|ADD)\s+(?P<rest>.+)$", re.IGNORECASE)


def tracked_paths() -> set[str]:
    """Every path git knows about, as repository-relative POSIX strings."""
    listing = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return {line for line in listing.stdout.splitlines() if line}


def sources(dockerfile: Path) -> list[str]:
    """The context-relative sources of every COPY/ADD that reads the context."""
    found: list[str] = []
    for raw in dockerfile.read_text(encoding="utf-8").splitlines():
        match = COPY_LINE.match(raw)
        if not match:
            continue
        tokens = match.group("rest").split()
        if any(token.startswith("--from=") for token in tokens):
            continue  # copied from a previous stage, not from the context
        operands = [token for token in tokens if not token.startswith("--")]
        if len(operands) < 2:
            continue
        found.extend(operands[:-1])  # the last operand is the destination
    return found


def is_satisfied(source: str, context: Path, tracked: set[str]) -> bool:
    """True when at least one tracked file would be copied by this source."""
    prefix = context.relative_to(REPO_ROOT).as_posix()
    cleaned = source.rstrip("/").removeprefix("./")

    # `COPY . .` takes the whole context; it is satisfied when the context
    # itself holds anything at all.
    if cleaned in {"", "."}:
        return any(path.startswith(f"{prefix}/") for path in tracked)

    pattern = f"{prefix}/{cleaned}"

    # A directory source: satisfied when git tracks anything beneath it.
    if any(path == pattern or path.startswith(f"{pattern}/") for path in tracked):
        return True

    # A glob source such as `package-lock.json*`: satisfied when it matches.
    if any(char in source for char in "*?["):
        from fnmatch import fnmatch

        return any(fnmatch(path, pattern) for path in tracked)

    return False


def main() -> int:
    tracked = tracked_paths()
    problems: list[str] = []
    checked = 0

    for dockerfile, context in CONTEXTS:
        if not dockerfile.exists():
            problems.append(f"{dockerfile.relative_to(REPO_ROOT)}: no such file")
            continue
        for source in sources(dockerfile):
            checked += 1
            if not is_satisfied(source, context, tracked):
                problems.append(
                    f"{dockerfile.relative_to(REPO_ROOT)}: "
                    f"COPY {source} — nothing tracked by git matches it, so "
                    f"this build fails on a fresh clone"
                )

    if problems:
        print("✗ Docker build context incomplete:\n")
        for problem in problems:
            print(f"  {problem}")
        print(
            "\nAdd the missing path to git, or remove the COPY. An empty "
            "directory cannot be committed."
        )
        return 1

    print(f"✓ {checked} Dockerfile COPY sources all exist in the repository")
    return 0


if __name__ == "__main__":
    sys.exit(main())
