# Integration boundaries

M2 provides app.core.db.Base, get_db, app.core.deps.require_roles and auto-discovery of app/modules/*/router.py under /v1. M1 provides learners.user_id. M3 owns Alembic and app.models. Import the M2 models before generating migrations and review the SQL before applying it. No shared DDL is executed by this module.

Set DATABASE_URL locally at the repository root and JWT_SECRET (at least 32 characters) in backend/.env. Backend values override root values. Process variables win over both. Never share signing secrets or paste URLs into issues.
