"""Alembic environment.

Two things here are not boilerplate and are worth understanding:

1. **The URL comes from application configuration**, not from
   ``alembic.ini``. One credential, one place, never committed.

2. **``include_schemas`` with an explicit filter.** This project uses four
   schemas, and the pgvector / pg_trgm extensions create their own objects.
   Without the filter, ``--autogenerate`` would propose dropping extension
   tables it does not recognise — a migration that destroys the vector
   extension's internals is a memorable way to lose an afternoon.

এখানে DB URL আসে application config থেকে — একটাই জায়গায় credential।
আর schema filter না দিলে autogenerate extension-এর টেবিল ড্রপ করার
migration বানিয়ে ফেলে।
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool, text

from src.config import get_settings
from src.database import Base

# Importing each domain's models registers its tables on Base.metadata.
# Without these imports autogenerate sees an empty schema and offers to
# drop everything — so a missing line here is not a lint nit, it is a
# migration that deletes data.
#
# প্রতিটা domain-এর model import না করলে autogenerate ফাঁকা schema দেখে এবং
# সব টেবিল মুছে ফেলার migration বানায় — তাই এখানে একটা লাইন বাদ পড়া
# নিছক lint-এর ভুল নয়।
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.corpus import models as corpus_models  # noqa: F401
from src.harness import models as harness_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata

#: Only these schemas are ours. Anything else — public, extension
#: internals, pg_catalog — is left strictly alone.
MANAGED_SCHEMAS = set(settings.all_schemas)


def include_object(obj, name, type_, reflected, compare_to) -> bool:  # type: ignore[no-untyped-def]
    """Restrict autogenerate to the schemas this application owns."""
    schema = getattr(obj, "schema", None)
    if type_ == "table":
        return schema in MANAGED_SCHEMAS
    if type_ == "index":
        parent_schema = getattr(getattr(obj, "table", None), "schema", None)
        return parent_schema in MANAGED_SCHEMAS
    return True


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of executing it.

    Used by ``make migrate-sql``: in a regulated environment a DBA
    reviews the statements before they touch production, and a migration
    nobody can read ahead of time will not be approved.
    """
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema=settings.postgres_schema_core,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        # Schemas must exist before Alembic can place its version table
        # in one. In compose they are created by the init SQL; this makes
        # `alembic upgrade head` also work against a plain, empty database.
        for schema in settings.all_schemas:
            connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        connection.commit()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_object=include_object,
            version_table_schema=settings.postgres_schema_core,
            compare_type=True,
            compare_server_default=True,
            # One transaction per migration, so a failure half-way leaves
            # no partially-applied revision behind.
            transaction_per_migration=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
