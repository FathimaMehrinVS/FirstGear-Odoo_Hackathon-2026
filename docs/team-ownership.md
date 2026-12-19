# First Gear team ownership and folder map

> This is the original allocation. Review the [proposed handover](final-integration/SHARED_CONTRACTS.md) and [three-member plan](final-integration/AUDIT.md) before starting final integration. Existing ownership remains in effect until approval.

This file applies the user's project naming instruction: use **First Gear** as the product name. The team handoff provides the corrected vertical-slice allocation, which is used here where it is more specific than the earlier layer-based plan. Requirements and business rules in the attachments remain planning guidance; this scaffold does not claim those features are implemented.

## Shared rules

- Each source file has one owner. Other members may read and import it, but should request changes from its owner.
- Keep API and schema contracts frozen after the initial agreement; route contract changes through Member 3.
- `backend/app/main.py` auto-discovers module routers, and `backend/app/models.py` imports module models. Add modules in their own folders instead of editing these integration points.
- Each member owns their module's seed script and seed data. Member 3 owns the seed runner.
- Work in separate branches and integrate through the team's agreed checkpoints.

## Member allocation

| Member | Business slice | Backend modules | Frontend area | Shared infrastructure
| --- | --- | --- | --- | ---
| M1 | Front Office & Revenue: learners, enquiries, trials, enrollment, invoices, payments, dues, parent view, game | `learners`, `crm`, `enrollment`, `billing`, `game` | `modules/front-office/` | Frontend platform: Vite/Tailwind/shadcn setup, layouts, API client, shared components, and `App.tsx`
| M2 | Training Operations: auth, instructors, shifts, lesson scheduling, progress, assistant | `auth`, `instructors`, `scheduling`, `assistant` | `modules/training/`; `shared/auth/` | Backend runtime: `app/core/`, `app/main.py`, and auth
| M3 | Fleet, Compliance & Insights: vehicles, breakdowns, fines, licensing, alerts, dashboard | `fleet`, `licensing`, `notifications`, `reports` | `modules/compliance/` | Data platform and delivery: Alembic/migrations, seed runner, shared test fixtures, `.env.example`, README, deployment

## Directory map

```text
First Gear repository
├── README.md                                      M3
├── .gitignore                                     M3
├── .env.example                                   M3
├── render.yaml                                    M3 (optional deployment)
├── docs/                                          M3 unless noted
│   ├── team-ownership.md                          M3
│   ├── architecture.md                            M2
│   ├── front-office.md                            M1
│   ├── training.md                                M2
│   ├── fleet-compliance.md                        M3
│   ├── api-contract.md                            M3
│   └── demo-script.md                             M3
├── backend/
│   ├── requirements.txt                           M2
│   ├── alembic.ini, alembic/                      M3
│   ├── app/
│   │   ├── main.py                                 M2; router auto-discovery
│   │   ├── models.py                               M3; model auto-imports
│   │   ├── core/                                   M2
│   │   └── modules/
│   │       ├── learners/, crm/, enrollment/         M1
│   │       ├── billing/, game/                     M1
│   │       ├── auth/, instructors/                 M2
│   │       ├── scheduling/, assistant/             M2
│   │       └── fleet/, licensing/                  M3
│   │           notifications/, reports/            M3
│   ├── scripts/                                    M3 runner; per-member seed files
│   └── tests/                                      M3 shared fixtures; tests per owner
└── frontend/
    └── src/
        ├── App.tsx                                 M1; mounts module routes once
        ├── shared/                                 M1 except `shared/auth/` (M2)
        └── modules/
            ├── front-office/                       M1
            ├── training/                            M2
            └── compliance/                          M3
```

Each frontend module exports `routes.tsx` and `nav.ts`. The learner detail shell and Overview/Billing tabs belong to M1; M2 supplies Lessons/Progress tabs; M3 supplies the Licence tab. Reports consume the published billing and scheduling service functions rather than editing those modules.

## Ownership boundaries

- **M1:** owns its backend modules, `frontend/src/modules/front-office/`, frontend platform and shared UI/API code, `App.tsx`, and front-office seed/tests/docs.
- **M2:** owns `backend/app/core/`, `main.py`, auth and training modules, `frontend/src/modules/training/`, `frontend/src/shared/auth/`, training seed/tests/docs, and architecture notes.
- **M3:** owns fleet/compliance/report modules, `backend/app/models.py`, Alembic history, seed runner, shared test fixtures, `frontend/src/modules/compliance/`, root delivery files, and fleet/compliance docs.

Do not have multiple members edit a shared file. Request changes from its owner or add the feature in your owned module and expose a documented interface.
