# Testing and verification

## Latest implementation checks

- **Frontend build:** `npm.cmd run build` passed after the learner licensing panel and staff learner-record tab were added. TypeScript passed; Vite transformed 1,742 modules. It still warns that the Road Rush JavaScript chunk is larger than 500 kB.
- **Backend suite:** The complete backend suite passed on the merged `main` tree immediately before the latest frontend-only licensing change: 134 passed, one existing Starlette `TestClient`/httpx deprecation warning. The API code did not change in the licensing UI commit.
- **Focused backend rerun:** Attempted after the UI change; Python could not import `pydantic_core` because Windows denied access to its compiled DLL. This is a blocked run, not a passing result.
- **Whitespace:** `git diff --check` passed for the latest changes.
- **Browser and Supabase:** The new licensing UI was not browser-tested against a live account in this pass. No Supabase health check or write was performed in this pass.

## Run automated checks

From the repository root in PowerShell:

```powershell
Push-Location backend
$env:APP_ENV = 'test'
$env:DATABASE_URL = 'postgresql://localhost/unused'
$env:JWT_SECRET = [guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location

Push-Location frontend
npm.cmd run build
Pop-Location
```

Backend tests use repository fixtures and isolated SQLite unless a test explicitly requires PostgreSQL. The placeholder database URL above is for the test environment only; never use it to start the application or run migrations.

## Coverage and limits

The backend suite covers authentication and roles, enquiry/trial conversion, enrollment and credits, invoice/payment rules, scheduling, instructor outcomes, fleet, licensing transitions, reports and role-scoped assistant behavior. SQLite tests do not prove PostgreSQL row locks or GiST exclusion constraints. Historical isolated PostgreSQL evidence and Supabase seed records are summarized in [the test results inventory](../testing/TEST_RESULTS.md) and [test data inventory](../testing/TEST_DATA_INVENTORY.md); recheck the target environment before relying on them.

For a full demonstration, use the [workflow rehearsal guide](../testing/WORKFLOW_TEST_GUIDE.md) with mocks disabled and current demo data. Verify the active frontend API URL, `/health`, the database migration revision, and role-specific login before any write workflow. Do not run migrations or seed scripts as part of ordinary tests.

## Important known limits

- No automated browser end-to-end suite is configured in this repository. A successful TypeScript build is not proof that every role flow works in a browser.
- Current browser verification for the learner licensing view remains outstanding.
- Email delivery for activation invitations is not implemented; Staff handles the one-time link handoff.
- Confirm the live PostgreSQL migration revision separately. Local Alembic files do not prove that Supabase or another deployment has been upgraded.
- The large Road Rush chunk warning remains; it does not fail the build.
