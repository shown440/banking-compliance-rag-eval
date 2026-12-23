#!/usr/bin/env python3
"""Verify the ``.env.example`` files match what the code actually reads.

Run from the repository root:

    python scripts/check_env_docs.py

These files are the published configuration contract — the thing someone
deploying this reads instead of the source. Two failure modes they are
prone to, both silent:

**Documented but not implemented.** A variable in ``.env.example`` that no
settings field corresponds to is ignored at runtime. Someone sets it,
nothing happens, and there is no error to tell them why.

**Implemented but not documented.** A settings field with no entry in
``.env.example`` is invisible to whoever has to configure a deployment.
It exists, it changes behaviour, and the only way to find it is to read
the source.

Neither produces a stack trace, which is exactly why this runs in CI.

এই ফাইলগুলোই কনফিগারেশনের প্রকাশিত চুক্তি। ডকুমেন্টে আছে কিন্তু কোডে নেই —
সেট করলে কিছুই হয় না, কোনো error-ও আসে না। কোডে আছে কিন্তু ডকুমেন্টে নেই —
তাহলে deploy করার সময় কেউ সেটার অস্তিত্বই জানে না। দুটোই চুপচাপ ভুল,
তাই CI-তে যাচাই করা হয়।

Exit code 0 when consistent, 1 otherwise.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ENV = REPO_ROOT / "backend" / ".env.example"
FRONTEND_ENV = REPO_ROOT / "frontend" / ".env.example"
ENVIRONMENT_JS = REPO_ROOT / "frontend" / "src" / "shared" / "config" / "environment.js"

#: Variables the postgres Docker image reads directly, which have no
#: corresponding settings field because the container consumes them.
#: Documented in backend/.env.example precisely so the credential is
#: written once and shared by both the app and the database.
CONTAINER_ONLY = frozenset(
    {
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    }
)

#: Settings fields that are derived or internal and deliberately not
#: exposed as environment variables.
NOT_CONFIGURABLE: frozenset[str] = frozenset()


def read_env_keys(path: Path) -> set[str]:
    """Variable names assigned in a dotenv file, ignoring comments."""
    if not path.exists():
        raise SystemExit(f"Missing file: {path}")
    pattern = re.compile(r"^([A-Z][A-Z0-9_]*)=")
    return {
        match.group(1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if (match := pattern.match(line.strip()))
    }


def backend_settings_keys() -> set[str]:
    """Field names declared on the Settings model, upper-cased."""
    sys.path.insert(0, str(REPO_ROOT / "backend" / "src"))
    from src.config import Settings  # noqa: PLC0415

    return {name.upper() for name in Settings.model_fields}


def frontend_read_keys() -> set[str]:
    """VITE_* names that environment.js actually reads."""
    if not ENVIRONMENT_JS.exists():
        raise SystemExit(f"Missing file: {ENVIRONMENT_JS}")
    source = ENVIRONMENT_JS.read_text(encoding="utf-8")
    # Matches read("VITE_X", ...), readBool("VITE_X", ...), readNumber(...)
    return set(re.findall(r'read(?:Bool|Number)?\(\s*"(VITE_[A-Z0-9_]+)"', source))


def report(title: str, items: set[str], explanation: str) -> bool:
    """Print a finding. Returns True when there is a problem."""
    if not items:
        return False
    print(f"\n✗ {title}")
    print(f"  {explanation}")
    for name in sorted(items):
        print(f"    - {name}")
    return True


def main() -> int:
    failed = False

    # ── Backend ──
    documented = read_env_keys(BACKEND_ENV)
    implemented = backend_settings_keys()

    undocumented = implemented - documented - NOT_CONFIGURABLE
    unimplemented = documented - implemented - CONTAINER_ONLY

    failed |= report(
        "Settings fields with no entry in backend/.env.example",
        undocumented,
        "These change behaviour but are invisible to anyone configuring a "
        "deployment. Document them, or add them to NOT_CONFIGURABLE here.",
    )
    failed |= report(
        "Variables documented in backend/.env.example that no setting reads",
        unimplemented,
        "Setting these has no effect and produces no error. Remove them, or "
        "add the missing field to Settings.",
    )

    # ── Frontend ──
    documented_frontend = read_env_keys(FRONTEND_ENV)
    read_frontend = frontend_read_keys()

    unread = documented_frontend - read_frontend
    undocumented_frontend = read_frontend - documented_frontend

    failed |= report(
        "Variables documented in frontend/.env.example that environment.js never reads",
        unread,
        "Vite inlines only what is read, so setting these has no effect.",
    )
    failed |= report(
        "Variables environment.js reads but frontend/.env.example does not document",
        undocumented_frontend,
        "A reader of the contract cannot discover these.",
    )

    if failed:
        print("\nConfiguration documentation is inconsistent.\n")
        return 1

    print(
        f"✓ Configuration documentation is consistent\n"
        f"  backend:  {len(documented)} documented variables, "
        f"{len(implemented)} settings fields\n"
        f"  frontend: {len(documented_frontend)} documented variables, "
        f"{len(read_frontend)} read by environment.js"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
