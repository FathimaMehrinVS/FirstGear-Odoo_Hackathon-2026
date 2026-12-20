# Owner and Staff boundaries

## Operational rule

Staff handles daily school operations. Owner retains oversight and configuration rights. Owner access to school-wide records does not imply permission to perform Staff mutations. Learners and Instructors retain their self-service operations.

| API operation | Owner | Staff | Instructor | Learner |
|---|---|---|---|---|
| `GET /v1/enquiries`, `GET /v1/front-office/summary` | Read | Read | Denied | Denied |
| `POST /v1/enquiries`, `PATCH /v1/enquiries/{id}` | Denied | Allowed | Denied | Denied |
| `POST /v1/enquiries/{id}/trial`, `/convert` | Denied | Allowed | Denied | Denied |
| `GET /v1/lessons`, booking options, availability | School-wide read | Read | Assigned read | Own read/options |
| `POST /v1/lessons`, lesson cancel/reschedule | Denied | Allowed | Denied | Own eligible booking |
| `POST /v1/instructors/{id}/absences` | Denied | Allowed | Denied | Denied |
| `POST /v1/admin/invitations` role `learner` | Denied | Allowed for eligible linked learner | Denied | Denied |
| `POST /v1/lessons/{id}/complete` | Denied | Denied | Assigned instructor only | Denied |
| `POST /v1/invoices`, payment, enrollment, licensing mutation | Denied | Allowed | Denied | Denied |
| Invoice/enrollment/credit reads | School-wide | School-wide | Existing scoped read | Own only |
| Fleet create/update/status/reassignment | Allowed | Denied | Denied | Denied |

An Owner's legitimate fleet status/reassignment remains supported through existing fleet recovery logic. Instructor availability editing remains Instructor self-service. Learner lesson booking/cancellation/rescheduling remains available only for their own eligible lessons.

## API contracts for M3

- Staff frontend: add/edit enquiry, schedule trial, confirm identity at conversion, issue a learner invitation and operate schedule/billing/licensing.
- Owner frontend: read-only enquiry/schedule/finance oversight plus account, course configuration and fleet administration. Hide routine mutation controls.
- Instructor frontend: own availability, My Day, assigned trial/lesson completion and assessment.
- Learner frontend: own schedule, lesson booking/move/cancel, enrollment/credits/invoice, progress and activation/login.

Frontend hiding is not a security control. API tests verify denied roles return 403 and hidden cross-learner invoice records return 404.

## Integration state

CRM and scheduling router/service checks now match the intended role boundaries. The integration suite uses signed JWTs to exercise Staff, Owner and Instructor endpoints and a real newly activated Learner login. The seed utility now performs routine schedule and licensing booking as Staff to comply with this matrix. M3 still needs to wire the conversion and invitation screens. Migration `0010_enquiry_email` remains unapplied; coordinate its application with M3/database ownership before deploying.
