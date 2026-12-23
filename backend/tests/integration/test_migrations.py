"""Migrations, round-tripped — `upgrade → downgrade → upgrade`.

Every migration in this project has a real `downgrade()`. Until this test
existed, none of them had ever been run: a `downgrade()` that fails is
discovered during a rollback, which is the worst possible moment to find
out — the deploy has already gone wrong, which is why someone is rolling
back.

প্রতিটা migration-এর `downgrade()` আছে, কিন্তু কোনোটা কখনো চালানো হয়নি।
ভাঙা downgrade ধরা পড়ে rollback-এর সময় — অর্থাৎ যখন এমনিতেই কিছু একটা ভুল
হয়ে গেছে। সেটাই সবচেয়ে খারাপ সময়।

The round trip runs against a **throwaway database created for the test**,
never the development one. Downgrading to base drops every table, and a
test that can destroy the corpus someone spent an afternoon labelling is a
test nobody will run twice.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa

from src.config import get_settings
from src.database import check_database

pytestmark = pytest.mark.integration

_database_ok, _detail = check_database()
requires_database = pytest.mark.skipif(
    not _database_ok,
    reason=f"No reachable database ({_detail}). Start one: docker compose up -d postgres",
)

SCRATCH_DB = "clauselens_migration_roundtrip"
BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/


def _url_for(settings, database: str) -> str:
    """The configured URL, pointed at another database.

    `render_as_string(hide_password=False)` and not `str()`: SQLAlchemy's
    `__str__` masks the password, which produces a URL that looks right
    and fails authentication.

    `str()` password লুকিয়ে ফেলে — URL দেখতে ঠিক লাগে, কিন্তু auth ব্যর্থ হয়।
    """
    url = sa.engine.make_url(settings.database_url).set(database=database)
    return url.render_as_string(hide_password=False)


def admin_url(settings) -> str:
    """A URL pointing at `postgres`, so the scratch database can be made."""
    return _url_for(settings, "postgres")


def scratch_url(settings) -> str:
    return _url_for(settings, SCRATCH_DB)


@pytest.fixture
def scratch_database():
    """Create an empty database, drop it afterwards whatever happens."""
    settings = get_settings()
    # AUTOCOMMIT: CREATE DATABASE cannot run inside a transaction block.
    engine = sa.create_engine(admin_url(settings), isolation_level="AUTOCOMMIT")
    with engine.begin() as connection:
        connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}" WITH (FORCE)')
        connection.exec_driver_sql(f'CREATE DATABASE "{SCRATCH_DB}"')
    # pgvector is installed by the image's init script in the real stack,
    # not by a migration, so a fresh database needs it before `vector(384)`
    # can be referenced. That split is deliberate — CREATE EXTENSION needs
    # rights the application user should not have in production — and this
    # fixture stands in for the init script.
    # আসল stack-এ extension image-এর init script বানায়, migration নয়।
    fresh = sa.create_engine(scratch_url(settings), isolation_level="AUTOCOMMIT")
    with fresh.begin() as connection:
        connection.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
    fresh.dispose()

    try:
        yield scratch_url(settings)
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}" WITH (FORCE)')
        engine.dispose()


def alembic(*command: str):
    """Run alembic against the scratch database, in its own process.

    A subprocess rather than the Alembic API: the migration environment
    reads settings at import time and caches them, so pointing it at a
    second database from inside this process would mean mutating a cached
    global — the kind of shared state that makes a suite order-dependent.

    The database is redirected with `POSTGRES_DB`, inheriting every other
    credential from the environment this test already runs under.
    """
    env = {**os.environ, "POSTGRES_DB": SCRATCH_DB, "APP_ENV": "test"}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *command],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, f"alembic {' '.join(command)} failed:\n{result.stderr}"
    return result


def table_names(url: str) -> set[str]:
    """Every application table in the four schemas.

    `alembic_version` is excluded: it is Alembic's own bookkeeping and
    survives a downgrade to base by design — it is what records that the
    database is now at base.
    """
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            rows = connection.execute(
                sa.text(
                    "SELECT table_schema || '.' || table_name FROM information_schema.tables "
                    "WHERE table_schema IN ('rag_core','rag_eval','rag_auth','rag_audit')"
                )
            )
            return {row[0] for row in rows if not row[0].endswith(".alembic_version")}
    finally:
        engine.dispose()


@requires_database
def test_migrations_round_trip(scratch_database):
    """upgrade → downgrade → upgrade, on a throwaway database.

    Asserted on the SET of tables rather than a count: a downgrade that
    drops the wrong table and an upgrade that recreates a different one
    would both pass a count check.
    """
    alembic("upgrade", "head")
    after_first = table_names(scratch_database)
    assert "rag_core.chunks" in after_first
    assert "rag_eval.answer_feedback" in after_first  # migration 0003

    alembic("downgrade", "base")
    assert table_names(scratch_database) == set(), (
        "A downgrade to base left tables behind. A partial rollback is worse "
        "than none: the next upgrade starts from a state no migration describes."
    )

    alembic("upgrade", "head")
    assert table_names(scratch_database) == after_first, (
        "The schema after a round trip differs from the schema before it."
    )


@requires_database
def test_one_migration_at_a_time_is_reversible(scratch_database):
    """Each step down and back up, not just the whole stack.

    `downgrade base` can hide a broken individual step: dropping a schema
    takes its tables with it, so a `downgrade()` that forgot a table still
    leaves nothing behind. Stepping one revision at a time is what actually
    exercises each one.

    পুরোটা একসাথে নামালে একটা ধাপের ভুল ঢাকা পড়ে যায় — schema ফেললে তার
    ভেতরের table এমনিতেই চলে যায়। তাই এক ধাপ করে নামানো হয়।
    """
    alembic("upgrade", "head")
    expected = table_names(scratch_database)

    revisions = [
        line.split()[0]
        for line in alembic("history", "-r", "base:head").stdout.splitlines()
        if " -> " in line
    ]
    assert revisions, "No migration history was reported."

    for _ in revisions:
        alembic("downgrade", "-1")
    assert table_names(scratch_database) == set()

    alembic("upgrade", "head")
    assert table_names(scratch_database) == expected
