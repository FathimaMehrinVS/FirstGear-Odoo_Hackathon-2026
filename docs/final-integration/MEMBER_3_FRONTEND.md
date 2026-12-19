# MEMBER 3 FRONTEND

Proposed handover · approval pending · 17.5 engineering hours before joint QA

Preserve FirstGear branding. Use the existing query client, dialogs, role guards, toast, loading and error components. Wire verified flows first. Never infer success from a click.

Paths relative to frontend/src unless a repository root is named. See [contracts](SHARED_CONTRACTS.md) for exact calls and [test cases](INTEGRATION_AND_TESTING.md) for sign-off. P0 blocks safe use of the affected flow, P1 closes core gaps, P2 follows the core rehearsal. No schema change unless stated here or in the linked contract. M3 makes no database changes.

## F02 · Mock mode bypasses shell guards

**P0 · 1.5 h · C0**

App.tsx StaffAccess and Road Rush gate on withMocks. shared/api/api-client.ts and .env.development enable demo paths.

**Repair and acceptance**

Require real auth in integrated builds. Isolate mocks to explicit tests. Exercise login, logout, refresh, expired JWT, wrong-role URLs and cache clearing on identity change.

## F03 · Enquiry action bypasses instructor and uses UTC as local minimum

**P0 · 2 h · C1, C2, C3**

modules/front-office/pages/enquiries-page.tsx next action and trial dialog, modules/front-office/services/front-office.ts updateEnquiryStatus.

**Repair and acceptance**

Remove Mark done action. Show real assignment, school-local time, follow-up and retry options. Disable pending writes. Refresh on focus after instructor action. Test early conversion rejection, local date boundary and duplicate submission.

## F05 · No learner activation or owner setup screen

**P0 · 2.5 h · C0, C3**

App.tsx and shared/auth/login-page.tsx only handle existing credentials.

**Repair and acceptance**

Add token redemption and owner account/course controls using shared/components/form-dialog.tsx. Never display secrets in lists. Verify expired invitation, first login, role isolation and disabled account.

## F08 · Router dependency advisories remain open

**P1 · 1 h · C0**

frontend/package.json and package-lock.json contain flagged React Router dependencies.

**Repair and acceptance**

Review compatible patch with lockfile. Test links, redirects, direct loads and build. Repeat npm audit and document any remaining findings. Avoid force upgrades.

## F04 · Learner detail contains placeholder tabs

**P1 · 1.5 h · C6, C8**

modules/front-office/pages/learner-detail-page.tsx Lessons, Progress and Licence panels are placeholders.

**Repair and acceptance**

Mount LessonsTab and ProgressTab from modules/training/Training.tsx with numeric learner ID. Use actual licence data when available. Test empty, error, restricted and populated states.

## F01 · Dashboard shows Admin and fabricated totals

**P1 · 2 h · C8**

modules/front-office/pages/front-office-home.tsx uses constant arrays and links staff to learner-only practice.

**Repair and acceptance**

Use shared/auth/auth-context.tsx useAuth, role-specific navigation and actual summary data. Hide unavailable actions. Test two identities, zero totals and backend outage without fabricated fallback.

## F06 · Booking exposes IDs and requires manual allocation

**P1 · 3 h · C1, C4, C5, C6**

modules/training/Training.tsx and InstructorPanel.tsx show resource selectors and fixed shifts.

**Repair and acceptance**

Use time-first booking, assigned labels, weekly availability editor and absence results. Reuse existing query invalidation and refresh other portals on focus. Verify move, cancel, cutoff, stale conflict, progress, declined extra charge and mobile keyboard.

## F07 · Fleet, licence, notifications and reporting lack integrated screens

**P2 · 4 h · C5, C7, C8**

App.tsx and shared/layouts/staff-layout.tsx expose no dedicated operational views for these services.

**Repair and acceptance**

Add only role-authorized controls and panels backed by actual endpoints. Reuse data-table and error-card. Test breakdown, notifications, licence dates and owner totals at phone and desktop widths.
