# Development journal

## 2026-12-19 • Runtime and authentication baseline
e7434c8 introduced app/core and app/main.py. 49a2855 added modules/auth and role guards. Passwords are verified with bcrypt. The token identifies a user, whose role is read again on every request so disabled accounts lose access. See API_REFERENCE for examples.

## 2026-12-19 • Environment discovery
backend/app/core/config.py now resolves both settings files relative to its own location. Pydantic previously missed root settings when launched inside backend. Added the five files in docs/training to capture setup, requests, integration and tests. No model changes. Five tests passed. DNS initially failed, then the pooler resolved and GET /health returned 200 using Psycopg. M3 still owns schema verification. Find this commit with git log -- docs/training/DEV_LOG.md.
## 2026-12-19 • Instructor roster
A user signs in once and has one instructor profile. The roster joins active accounts with profiles without returning pay. The shift helper converts both ends to school time and checks the whole lesson fits.

Changed backend/app/modules/instructors backend/tests/test_instructors.py and all five training notes. M3 should import instructors.models. instructors.user_id is unique and instructor_absences links multiple time intervals to one profile. Absence processing is pending. 7 passed including roster permissions and exact shift edges. No new failures. Previous config commit 0181f0a. See API_REFERENCE for examples. Git subject — feat(instructors): register qualified instructors and enforce shift windows
