# Development journal

## 2026-12-19 • Runtime and authentication baseline
e7434c8 introduced app/core and app/main.py. 49a2855 added modules/auth and role guards. Passwords are verified with bcrypt. The token identifies a user, whose role is read again on every request so disabled accounts lose access. See API_REFERENCE for examples.

## 2026-12-19 • Environment discovery
backend/app/core/config.py now resolves both settings files relative to its own location. Pydantic previously missed root settings when launched inside backend. Added the five files in docs/training to capture setup, requests, integration and tests. No model changes. Five tests passed. DNS initially failed, then the pooler resolved and GET /health returned 200 using Psycopg. M3 still owns schema verification. Find this commit with git log -- docs/training/DEV_LOG.md.
