# infra

| Path | What |
|------|------|
| [postgres/init/](postgres/init/) | Runs once on an empty Postgres volume: creates the `vector`, `pg_trgm` and `pgcrypto` extensions and the four schemas. |
| [fly/fly.toml](fly/fly.toml) | Fly.io deployment, with the memory and health-grace constraints explained in place. |
| [`../frontend/nginx.conf`](../frontend/nginx.conf) | The web server configuration. It lives beside the app it serves and is copied into the web image at build time, so there is nothing to keep in step here. |

## Why the extensions are created here and not in a migration

`CREATE EXTENSION` needs privileges the application role should not hold.
The app connects as a role that can read and write its own tables and
nothing more — it cannot create an extension, which is correct.

So the privileged setup is init SQL, run by the Postgres superuser on
first start, and Alembic handles only the schema the application owns.

`extension` তৈরি করতে যে অধিকার দরকার, সেটা application role-এর থাকা
উচিত নয়। তাই এই কাজটা আলাদা init SQL-এ, আর Alembic শুধু নিজের টেবিল
সামলায়।

CI mirrors this exactly: the `integration` job runs the same init SQL
against its `pgvector/pgvector:pg16` service before applying migrations.
