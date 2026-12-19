# Supabase connection

The backend reads `DATABASE_URL` from the repository root `.env` and `JWT_SECRET` from `backend/.env`. SQLAlchemy converts `postgresql://` to `postgresql+psycopg://`. The configured endpoint is the Supabase `aws-1-eu-west-1.pooler.supabase.com:5432` session pooler and requires SSL.

On 2026-12-19, a read-only SSL PostgreSQL `SELECT 1` succeeded. The database identity was `postgres`. Alembic reports `0006_conversion_receipts`; 27 tables were present. The session pooler DNS returned IPv4 and IPv6 answers. Earlier attempts timed out intermittently. Retry with `connect_timeout=8`; do not change the saved endpoint based on one timeout.

Never print `.env`, passwords, tokens, or full connection URLs. Do not run migrations against this shared database without approval.

## Test-data dry-run

The workflow seed's `--dry-run` was verified against the configured Supabase connection after the synthetic seed was expanded. It checked identity collisions, courses, fleet suitability, skills, existing idempotency keys, and table counts. After the user authorized the seed, `--apply-supabase` inserted only the proposed synthetic records in one transaction. Read-only follow-up queries verified the new account count, workflow rows, reassignment, and licensing stages. Current results are in `TEST_RESULTS.md`. Local `--apply` still blocks remote database hosts; the separate Supabase mode requires a configured Supabase hostname.
