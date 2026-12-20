# Integration and test results

Last updated for CRM email capture, conversion identity, activation and role separation. Automated API tests use disposable SQLite databases created by the repository fixtures. No tests wrote to Supabase.

## Actual test runs

- Focused API workflow, CRM and seed tests: **27 passed, 1 warning** in 20.35 seconds. The warning is Starlette's `TestClient`/httpx deprecation warning.
- Complete backend suite: `cd backend; .\.venv\Scripts\python.exe -m pytest -q` — **126 passed, 1 warning** in 59.62 seconds.
- Frontend TypeScript: `cd frontend; .\node_modules\.bin\tsc.cmd -b` — passed with exit code 0. No frontend code was changed.
- `git diff --check` passed; Git emitted only expected Windows line-ending normalization notices.

The complete API workflow test uses signed JWT bearer tokens and real FastAPI routes. It covers:

1. Staff creates an enquiry without email, rejects malformed email, and updates valid email.
2. Owner can read but receives 403 for enquiry create/update/trial/conversion and learner invitation.
3. Staff schedules a trial; conversion before Instructor completion returns 409.
4. Assigned Instructor completes the trial; the enquiry becomes eligible.
5. Staff converts with confirmed identity; enrollment, invoice, pending account and receipt are created. Repeating conversion returns the same IDs.
6. Invitation expiry, reissue invalidation, token single-use, learner-selected password, login and `/auth/me` are exercised.
7. Learner reads own enrollment, balance and invoice; caller cannot widen invoice list scope with a forged learner ID.
8. Learner books a regular lesson; assigned Instructor sees it.

Other tests cover missing contact (`422 CONTACT_REQUIRED`), malformed email/phone, duplicate identity collision, transaction rollback after invoice failure, activation replay/expiry and role denial. No actual simultaneous conversion race was tested.

## Database coverage

- SQLite in-memory: CRUD, service rules and HTTP integration. It does not implement PostgreSQL row-level `FOR UPDATE` locking or the scheduling exclusion constraints in the same way; it cannot validate concurrency safety.
- PostgreSQL/Supabase: no test writes, migrations or seed apply were performed. The local PostgreSQL service accepted connections, but `psql` requested a password and no isolated test credentials were available; the attempt was cancelled without querying or modifying a database. Do not substitute the Supabase URL for isolated PostgreSQL tests. Shared Supabase remains unchanged.
- Local migration `0010_enquiry_email` adds nullable `enquiries.email`; it is not applied. Database/migration owner must coordinate deployment.
- Before release, run the full suite against an isolated PostgreSQL database, apply migrations only there, test two concurrent conversions and the three instructor/learner/vehicle scheduling conflicts, then separately verify the deployed `/health` read-only.

## Frontend and manual steps

No frontend build or browser test was run in this backend-only pass; only TypeScript compilation was checked. M3 must collect/update enquiry email, submit identity to conversion, issue Staff learner invitations, and implement learner activation. Verify login and role navigation after those changes with mocks disabled. The backend endpoint examples and roles are in [API_CONTRACTS.md](API_CONTRACTS.md) and [CONVERSION_WORKFLOW.md](CONVERSION_WORKFLOW.md).

## Known limitations

- Email is format-validated and explicitly confirmed by Staff in conversion; external email ownership verification and invitation email delivery are not implemented.
- PostgreSQL concurrency/constraint tests are pending.
- No browser end-to-end suite was run.
- Shared Supabase migration is pending and must be coordinated; do not represent the column as deployed until then.
