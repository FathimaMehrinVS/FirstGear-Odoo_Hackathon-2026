# Permission matrix and current backend behavior

The API enforces these permissions. Hiding a button in React is helpful usability but is never the authorization boundary.

| Resource/action | Owner | Staff | Instructor | Learner | Backend state |
|---|---|---|---|---|---|
| Enquiry list/read and front-office summary | School-wide | School-wide | None | None | Owner/Staff read |
| Enquiry create/update/email capture | None | School-wide operation | None | None | Staff-only |
| Trial scheduling | Read only | Schedule | Complete own assigned trial | None | Staff-only schedule; assigned completion |
| Enquiry conversion | Read only | Convert completed trial | None | None | Staff-only; identity passed through conversion transaction |
| Learner invitation | None | Invite linked learner | None | None | Staff-only for role `learner` |
| Lesson read | School-wide | School-wide | Assigned | Own | Service scopes Instructor/Learner |
| Regular lesson booking, move, cancel | Read only | School operation | None | Own eligible lessons | Owner denied; Staff/Learner allowed |
| Instructor availability | Oversight/read | Read | Own availability | Booking options | Instructor self-service remains |
| Instructor absence/reassignment | Read only | Manage | No absence route | None | Staff-only mutation; Owner may read schedule |
| Assessment/progress | Read | Read | Write assigned result | Own progress | Existing scopes retained |
| Enrollments and credits | School-wide read | Manage | Scoped where applicable | Own read | Learner self-scope enforced |
| Invoices | School-wide read | School-wide read/write | None | Own read | Learner list/detail self-scoped |
| Payments | Read | Record | None | None | Staff-only write |
| Fleet inventory/status | Manage | Read | None | None | Owner writes; status change uses shared recovery service |
| Licensing | Read | Process | None | Own application | Staff writes; learner self-scope |
| Account provisioning | Invite Staff/Instructor; manage state | Invite converted Learner | Self activation | Self activation | One-time invitations; learner chooses password |

## Authentication and learner data protection

Bearer JWT identity is resolved from the database for each request. The backend applies role checks and record ownership checks. Learner schedule, enrollment, balance, invoices and progress are scoped to that learner. Instructor schedule and completion are scoped to assigned instructor records. Invoice detail hides another learner's invoice with 404. Assistant reads remain role-scoped and read-only.

## Conversion security

Staff must provide or confirm a syntactically valid email before conversion; name/phone/email are validated and collision-checked against accounts and learner records. A completed linked trial is required. The service locks enquiry and prospect and uses the existing conversion receipt/transaction to prevent duplicate billing. A learner activation invitation is only issued to an active learner with an active enrollment and matching email. The raw one-time token is returned once; password is learner-selected and bcrypt-hashed.

## Verification and current boundaries

Frontend role guards control navigation; backend dependencies and record-level service checks enforce access. The assistant is read-only and applies the same role scope to retrieved facts. The learner licensing screen reads the existing role-scoped licensing list API; it does not expose Staff licensing mutations. See the [training testing guide](../training/TESTING.md) for the latest test evidence and known limits. Check a target database's migration revision independently before applying a migration.
