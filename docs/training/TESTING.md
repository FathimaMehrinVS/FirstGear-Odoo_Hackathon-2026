# Verification

From backend run python -m pytest -q in the project virtual environment. Runtime and auth tests override get_db with in-memory SQLite. These tests cannot establish PostgreSQL reachability. To check the configured server, run the API and request GET /health. A 200 confirms a query, not the presence of every table.

2026-12-19 — Five runtime and role tests passed before and after changing configuration. One test-client deprecation warning.
Live check on 2026-12-19 — initial DNS failure cleared on retry. The real Supabase pooler returned a successful SELECT 1 through /health (HTTP 200). No schema writes.
2026-12-19 • 7 passed including roster permissions and exact shift edges. No new failures. Previous config commit 0181f0a.
2026-12-19 • 14 passed. SQLite verifies clashes, replay, shift limits and adjacent lessons. Billing mocked. PostgreSQL DDL compiled only. Previous roster commit f054150.
2026-12-19 • 18 passed including 179, 180 and 181 minutes, released slots, stale versions and learner privacy. No live billing. Booking commit 2747f29.
2026-12-19 • 19 passed including invalid score, wrong instructor, learner isolation and rating trend. No live migrations. Previous milestone 68132fd.
2026-12-19 • 20 passed. Absence tests cover adjacent lessons, substitute assignment, exhausted capacity and availability. Reporting helpers pending live verification. Previous milestone 63010a4.
2026-12-19 • Strict TypeScript passed in a temporary React 19 project with React Router 7, Query 5, Vite 6 and TypeScript 5. No mounted app yet. Absence commit 07db1b8.
2026-12-19 • Strict TypeScript passed for all M2 screens. Supabase SELECT 1 and health 200 repeated. None of users, instructors, lessons, learners, vehicles or enrollments visible in public schema. No browser E2E. Auth commit 9f46a3e.
2026-12-19 • 21 backend tests passed including a second learner requesting the first learner's information and the 500-character limit. Strict TypeScript passed. Screens commit cf1d1b8.
