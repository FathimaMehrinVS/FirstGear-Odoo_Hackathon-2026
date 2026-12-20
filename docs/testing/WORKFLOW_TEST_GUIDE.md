# Live Supabase workflow demo

The test dataset is now in Supabase. The local API and Vite frontend have been started and checked. During local development, Vite proxies `/v1` to the API on port 8000, so login works even when Vite selects a port other than 5173.

- App login: [http://localhost:5173/login](http://localhost:5173/login)
- API health: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- Swagger: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## Demo logins

To create workflow demo accounts with `First Gear-123`, set `$env:FIRSTGEAR_DEMO_PASSWORD = "First Gear-123"` before running the guarded workflow seed. The existing Supabase demo accounts were seeded earlier with `preview123`; seed reruns preserve their passwords, so update those account hashes before using the new password there.

| Role | Login |
| --- | --- |
| Owner | `owner@demo.test` |
| Staff | `staff@demo.test` or `staff02@demo.test` |
| Instructor | `instructor@demo.test`, `instructor02@demo.test`, `instructor03@demo.test`, or `instructor04@demo.test` |
| Learner | `learner@demo.test` or `learner02@demo.test` through `learner08@demo.test` |

All 15 accounts exist in Supabase. The API login and `/v1/auth/me` were verified for one account in each role. Passwords were set only for the new synthetic accounts.

## Restart the services

Run each service in its own PowerShell window. These commands load secrets into process environment variables without printing them.

Backend:

```powershell
cd C:\PROJECTS\Driving_school_Odoo\FirstGear-Odoo_Hackathon-2026\backend
$rootEnv = Get-Content -Raw "..\.env"
$dbMatch = [regex]::Match($rootEnv, '(?m)^DATABASE_URL=(.*)$')
$env:DATABASE_URL = $dbMatch.Groups[1].Value.Trim().Trim('"').Trim("'")
$backendEnv = Get-Content -Raw ".env"
$jwtMatch = [regex]::Match($backendEnv, '(?m)^JWT_SECRET=(.*)$')
$env:JWT_SECRET = $jwtMatch.Groups[1].Value.Trim().Trim('"').Trim("'")
$env:APP_ENV = "development"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend (the checked-in development env points at the local API):

```powershell
cd C:\PROJECTS\Driving_school_Odoo\FirstGear-Odoo_Hackathon-2026\frontend
npm run dev -- --host 127.0.0.1
```

Do not rerun the seed to start the app. The seed has already been applied; no local test database is involved in the demo.

## Suggested learner demo from login

1. Log in as `learner@demo.test` / `First Gear-123` after updating that existing Supabase account. Show the learner’s dashboard and assigned upcoming lessons.
2. Open lesson history/progress. The dataset includes 15 completed course lessons with skill ratings; a learner sees only their linked records.
3. Open invoices and payments. The dataset contains course invoices and five partial payments, so balances remain due.
4. Show the licence section. Three applications are at `docs_collected`; no licensing test attempts have been created.
5. For the full office flow, log out and log in as `staff@demo.test`. Show the 12 synthetic enquiries, six trial bookings, future lesson board, and absence-driven instructor reassignment.
6. Log in as `instructor@demo.test` to show assigned work and available completion/progress views.

## API workflow payloads

Use Swagger's **Authorize** control with a bearer token. The endpoint examples and payloads for new bookings, idempotency retries, cancellation, rescheduling, payment validation, and licensing are in `API_TEST_PAYLOADS.md`. Use IDs returned by the live API rather than guessing numeric IDs.

See `TEST_DATA_INVENTORY.md` for seeded table counts and `TEST_RESULTS.md` for verification and remaining coverage gaps.
