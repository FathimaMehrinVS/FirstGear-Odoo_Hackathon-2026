# Frontend handoff (Member 3)

The current frontend implementation connects Staff enquiry conversion to the existing API, adds one-time learner activation, and separates Staff and Owner portals. These UI changes are present in the working tree and remain uncommitted. The API remains the security boundary; React route guards control navigation and visibility only.

M3 owns the production React application. This backend pass did not edit frontend production files. The API now supports the enquiry-to-activated-learner path; the UI still needs to connect it.

## Required Staff conversion UI

1. Enquiry create/edit should accept optional email. Older records may have no email. Validate for a usable email before conversion; show a confirmation step for name, phone, email and course.
2. Schedule the trial using `POST /v1/enquiries/{id}/trial` and a unique `Idempotency-Key`. The assigned Instructor's completed outcome changes the enquiry to `trial_done`.
3. Send the confirmed identity to `POST /v1/enquiries/{id}/convert`:

```json
{
  "full_name":"Asha Demo",
  "phone":"9876543210",
  "email":"asha@example.test",
  "course_id":3,
  "primary_instructor_id":7
}
```

4. Display the returned learner, enrollment, invoice, balance and activation state. The endpoint returns stable IDs on retries; do not create a second enrollment or invoice client-side.
5. If the state is `pending`, show Staff an “Issue learner activation” action calling `POST /v1/admin/invitations` with `{"role":"learner","learner_id":42,"email":"asha@example.test"}` and a new idempotency key. The raw token is returned once. Use the approved secure handoff/delivery path; do not persist it to local/session storage, logs, analytics or a long-lived URL. Automatic email delivery is not implemented.
6. Activation for any invited role sends `{email, token, password}` to `POST /v1/auth/activate`. The invitee enters the invited email and chooses a 12+ character password (maximum 72 UTF-8 bytes). The server checks the email before consuming the token.

## Role-specific screen behavior

- **Staff:** can create/update enquiries, schedule trials, convert completed trials, book/reschedule/cancel operational lessons, create invoices, record payments, invite learners and process licensing.
- **Owner:** retain read-only school-wide enquiry/schedule/finance oversight. Keep Owner account/course/fleet administration. Do not expose daily enquiry, booking, payment or learner invitation mutations.
- **Instructor:** own availability and assigned lesson/trial completion; do not show Staff conversion controls.
- **Learner:** own enrollment, credits, invoices, schedule, lesson booking/move/cancel, progress and activation only.

The backend is the security boundary. A route hidden in React is not a permission check. Learner invoice list/detail now scope to the logged-in learner.

## Current implementation and blockers

The Staff enquiry page collects optional email, allows contact details to be updated, shows linked trial status, and enables conversion only after `trial_done`. Conversion sends `full_name`, `phone`, `email`, and `course_id`; a successful response is followed by reads for learner, enrollment and invoice details. Staff can issue/reissue the existing one-time activation link. The raw token is held only in the active React view, not persistent browser storage. `/activate?token=...` lets the learner create and confirm a password, presents invalid/expired/replaced/used states, then redirects to login after successful activation.

Staff and Owner use distinct navigation and route guards. Owner payment actions and operational enquiry writes are hidden. Existing Owner dashboard/report, courses, invitations, instructor profile and fleet APIs are connected. No pretend staff directory, test-outcome list, or school settings page is shown where the API is absent. Existing training/calendar components and premium shared styling are reused.

The nullable `enquiries.email` migration `0010_enquiry_email` must be applied by the database/migration owner where the database does not yet have that column; it has not been applied to shared Supabase. In this pass, `GET http://127.0.0.1:8000/health` returned HTTP 200. Authenticated browser workflow checks could not be completed because browser access is unavailable to this session and no demo account was supplied. A health response does not prove the login or database-backed flows work. Licensing test outcomes do not have a list/detail API in the current UI contract; Staff invitations have no directory endpoint.

### Frontend files changed in this pass

- `frontend/src/modules/front-office/pages/enquiries-page.tsx`, `services/front-office.ts`, and `types.ts`: email capture, contact confirmation, trial state, conversion payload/receipt and activation invitation.
- `frontend/src/shared/auth/activation-page.tsx`, `login-page.tsx`, and `frontend/src/App.tsx`: activation page and role routes/guards.
- `frontend/src/modules/front-office/nav.ts`, `pages/owner-console.tsx`, `pages/licensing-page.tsx`, shared auth/layout, and Owner-sensitive billing/learner/training components: portal separation and API-backed role-specific controls.
- `frontend/src/workspace.css`: responsive premium styling for the new views while retaining existing calendar presentation.

TypeScript project checks and the production Vite build pass. Vite reports that the Road Rush chunk exceeds 500 kB. No browser journey, visual responsive review, all-four-role login check, or database mutation workflow has been verified in this pass; these remain necessary before claiming the user-facing end-to-end workflow is complete.

### Owner-issued Staff activation correction

The Owner Staff invitation form supplies the `staff` role explicitly in its submit handler rather than deriving it from a hidden field. Activation and login success copy refer to an account generically instead of calling every invitee a learner. A backend regression test verifies that an Owner-issued Staff invite activates, can log in, and returns `/auth/me` with `role: "staff"` and no learner or instructor profile IDs.

Owner instructor invitations now require gender, shift, hourly rate and vehicle qualifications. Those details and the pending instructor User are saved together with the one-time activation grant. The invited email is entered again on the activation page and verified against the invitation. After setting a password, the instructor profile already exists, so the new instructor can sign in and access `/auth/me` without waiting for a separate Owner profile-registration action.
