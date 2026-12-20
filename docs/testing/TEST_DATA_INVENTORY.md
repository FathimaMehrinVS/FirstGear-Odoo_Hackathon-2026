# FirstGear synthetic workflow seed

## Supabase seed status

The Supabase connection uses migration `0006_conversion_receipts` and 27 application tables. Before seeding, it had 4 active courses, 4 learners, 3 enrollments, 3 invoices, 3 invoice items, 1 payment, 18 vehicles, 11 instructors, 2 enquiries, 40 practice questions, 10 skills, and no lessons, instructor absences, or licence applications. A read-only dry run found all 15 requested `@demo.test` accounts absent and no identity conflicts. After the user authorized the insert-only seed, the dataset below was committed in one transaction and verified.

## Seeded synthetic records

The seed uses deterministic `FG_*` names and stable lesson/payment keys. These records were added to Supabase:

| Table | Added (total after seed) | Purpose |
| --- | ---: | --- |
| `users` | 15 | One owner, two staff, four instructors, eight learners |
| `instructors` | 4 (15) | Profiles linked to the four instructor accounts |
| `learners` | 14 (18) | Eight active account-linked learners plus six trial prospects |
| `enrollments` | 11 (14) | Eight regular enrollments plus three licensing-course enrollments |
| `invoices` | 11 (14) | Course fee invoices created using the billing service |
| `invoice_items` | 11 (14) | Course fee lines under the current zero government-fee configuration |
| `enquiries` | 12 (14) | Six trial prospects and six additional office enquiries |
| `lessons` | 26 | Twenty course lessons and six prospect trial lessons |
| `lesson_skill_ratings` | 15 | Ratings recorded on 15 completed lesson examples |
| `instructor_absences` | 2 | Absences placed over upcoming lessons to exercise reassignment |
| `payments` | 5 (6) | Partial payments with stable idempotency keys |
| `licence_applications` | 3 | Applications on licensing-course enrollments |
| `courses`, `vehicles`, `skills`, `licence_test_attempts` | 0 | Reference data reused; no licence tests booked |

The lessons table contains 15 completed lessons and 11 scheduled lessons (5 regular lessons and 6 trials). Trial and upcoming regular bookings use the scheduling services. The 15 historical lessons were completed through the completion service using a controlled seed clock. Both absence scenarios reassigned the affected lesson; no lesson needs manual attention.

Instructor availability comes from shift and qualification fields plus current lesson and absence records; there is no separate availability table. The payment helper applies the payment amount, method, balance, and invoice-status rules in the seed transaction because the production payment service commits the entire session internally. It does not create payment notification rows. Enrollment, invoice, trial, lesson completion, absence, and licence application paths use their application services.

## Demo accounts

The dataset previously applied to Supabase used password `preview123`; all 15 passwords were checked then, and live API login plus `/v1/auth/me` succeeded for owner, staff, instructor, and learner. Regular local seed scripts now default to `First Gear-123`; the guarded workflow seed uses the explicit `FIRSTGEAR_DEMO_PASSWORD` value. Existing passwords are intentionally not overwritten by a rerun, so the already-applied Supabase records retain their prior password until manually updated.

| Role | Email |
| --- | --- |
| Owner | `owner@demo.test` |
| Staff | `staff@demo.test`, `staff02@demo.test` |
| Instructor | `instructor@demo.test`, `instructor02@demo.test`, `instructor03@demo.test`, `instructor04@demo.test` |
| Learner | `learner@demo.test`, `learner02@demo.test` through `learner08@demo.test` |

## Safety and repeat runs

The seed was applied with the explicit `--apply-supabase` option after a clean dry run. That option checks the configured Supabase hostname and identity conflicts. Existing courses, vehicles, skills, passwords, and unrelated records were not updated. No migration or table reset was run. Re-running the seed is designed to recognize the same synthetic keys and avoid duplicates.
