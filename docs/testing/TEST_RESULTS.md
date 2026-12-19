# Seed and workflow verification results

## Supabase application and live checks

The user approved applying the synthetic workflow dataset after a read-only dry run. The corrected seed committed in one transaction. No migration, delete, reset, course update, existing password change, or non-synthetic record update was performed.

| Table | Added | Total verified |
| --- | ---: | ---: |
| `users` (demo emails) | 15 | 15 |
| `instructors` | 4 | 15 |
| `learners` | 14 | 18 |
| `enrollments` | 11 | 14 |
| `enquiries` | 12 | 14 |
| `lessons` | 26 | 26 |
| `lesson_skill_ratings` | 15 | 15 |
| `instructor_absences` | 2 | 2 |
| `invoices` | 11 | 14 |
| `invoice_items` | 11 | 14 |
| `payments` | 5 | 6 |
| `licence_applications` | 3 | 3 |

Lesson states verified as 15 completed and 11 scheduled (6 trials plus 5 regular bookings). All three licence applications are at `docs_collected`. Both absence scenarios reassigned a booking, and zero lessons require attention. Password hashes were checked for all 15 accounts. The live FastAPI login and `/v1/auth/me` flow succeeded for owner, staff, instructor, and learner.

The running API returned `/health: ok`; the frontend login route returned HTTP 200. Frontend: `http://localhost:5173/login`; API docs: `http://127.0.0.1:8000/docs`.

## Automated test results from earlier implementation verification

- Seed-specific tests: **4 passed**.
- Full backend suite: **93 passed, 1 warning** (68.26 seconds). The warning is Starlette's `httpx` compatibility deprecation; it did not fail tests.
- Tests use an isolated in-memory SQLite schema. The three PostgreSQL scheduling exclusion constraints are checked in generated PostgreSQL DDL, but runtime concurrency testing on a separate PostgreSQL instance is still pending.

The user later requested that testing move to Supabase; no further local database tests were run after that instruction. Supabase data and live authentication have now been checked directly.

## Remaining coverage gaps

- Browser-based end-to-end testing across the complete workflow remains for the user to exercise in the running frontend.
- PostgreSQL concurrency and exclusion-constraint execution tests remain pending; the machine's local `psql` client is missing and psycopg could not authenticate to its local PostgreSQL instance without a local role password. Supabase credentials were not used for localhost.
- The payment seed helper preserves payment/invoice arithmetic inside the seed transaction, but does not create payment notification rows because the production payment service commits internally.
- No licence test attempts or outcomes are seeded.
