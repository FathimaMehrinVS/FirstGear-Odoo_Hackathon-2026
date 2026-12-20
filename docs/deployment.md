# FirstGear deployment and environment configuration

The project has a live Vercel frontend. Configure the FastAPI service and database for the target environment using its deployment provider settings; do not assume that local environment values or the live frontend URL identify the backend database. Before a release, verify the configured API URL and database migration revision directly.

## Vercel frontend

1. Import this GitHub repository into Vercel and set the project root directory to `frontend`.
2. `frontend/vercel.json` sets `npm ci`, `npm run build`, publishes `dist`, and sends client-side routes to `index.html`.
3. Add `VITE_API_BASE_URL` as an environment variable for the Production environment. Set it to the Render service URL followed by `/v1`, for example `https://<render-service>.onrender.com/v1`.
4. Deploy and copy the resulting HTTPS site origin. Use that exact origin for Render's `CORS_ORIGINS`.

## Render API

For a Render-hosted API, create a Python web service from the same repository and set its root directory to `backend`. If another provider hosts the API, use its equivalent build, start, health and secret settings.

- Build command: `pip install -r requirements.txt`
- Start command: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log`
- Health check path: `/health`

Set these service environment variables in Render, not in Git:

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | Supabase PostgreSQL pooler URL with SSL required |
| `JWT_SECRET` | Private randomly generated value, at least 32 characters with high entropy |
| `CORS_ORIGINS` | Exact HTTPS Vercel origin, with no wildcard |
| `TIMEZONE` | `Asia/Kolkata` |
| `AI_ENABLED` | `false` unless server-side AI credentials and behavior are deliberately enabled |

Do not put `DATABASE_URL`, `JWT_SECRET`, a database password, or any provider key in a `VITE_` variable; Vite variables are public in the browser bundle.

## Before enabling production traffic

1. Commit and push the intended code. Local uncommitted changes are not available to Git-connected deployments.
2. Inspect the live Supabase schema and `alembic current`, compare them with the repository head, and take a backup. The repository migration head is `0012_instructor_attendance`, following `0011_merge_enquiry_and_parking`; it adds the daily instructor attendance table. Do not run `alembic upgrade head` until the live schema has been checked against the migration chain.
3. Apply only approved migrations once, as a pre-deploy operation. Do not run demo seeds, `reset_demo.py`, or the synthetic workflow seed against production.
4. Confirm Render `/health`, then test a protected endpoint and a real login. Confirm Vercel login and client-side deep links, and inspect browser network errors for CORS or API URL mistakes.
5. Keep demo credentials out of production. The demo seed password is for disposable demo accounts only.
