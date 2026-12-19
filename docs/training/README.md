# FirstGear training operations

Start with [the journal](DEV_LOG.md), [requests](API_REFERENCE.md), [checks](TESTING.md) and [team contracts](INTEGRATION.md).

The runtime and login API are implemented. A working connection and M3 migrations are required for live data.

```mermaid
flowchart LR
 Browser -->|Bearer token| FastAPI
 FastAPI -->|verify token and reload user| Guard
 Guard -->|allowed role| Service
 Service -->|session| PostgreSQL
```

A session tracks a unit of work. A service commits once after all related writes succeed. On an exception the shared dependency rolls back so a partial change cannot survive.
## Instructor roster
A user signs in once and has one instructor profile. The roster joins active accounts with profiles without returning pay. The shift helper converts both ends to school time and checks the whole lesson fits.
## Booking and availability
The grid loads resources once per day. Booking locks the enrollment and instructor, checks live conflicts again and flushes before billing. Equal end and start times are safe. A repeated key with the same actor and slot returns the original lesson.

```mermaid
flowchart LR
 A[Enrollment lock] --> B{Replay?}
 B -->|Yes| C[Existing lesson]
 B -->|No| D[Check availability]
 D --> E[Insert lesson]
 E --> F[Charge if extra]
 F --> G[Commit together]
```
## Lesson changes
Balances count scheduled and consumed course rows so cancellation cannot leave a counter out of sync. Under three hours counts as consumed. Exactly three hours restores credit. Moves require the displayed version and recheck availability ignoring the original slot. To prevent bypassing late cancellation, moves inside three hours are blocked pending team confirmation.
## Progress
The assigned instructor closes a started lesson once. Each rating links one lesson and one skill. Sorting by lesson time lets the API return the latest rating and its difference from the previous one.
## Absences
An absence blocks overlapping lessons. Candidate instructors are ranked by preference, checked again under a lock and assigned in the same transaction. Lessons without a substitute stay visible with needs_attention set.
## Browser session
The token stays in React memory. A refresh signs out. On login the provider fetches the current user before redirecting and clears cached records across accounts. Backend role guards remain authoritative.
## Training screens
The board offers available times and valid resource choices for an enrollment number. Mobile views show personal lessons, the next booking, cancellation warnings and instructor feedback. Query invalidation reloads records after a change.
## Training help
AssistantWidget displays suggested questions and a source label. The API matches keywords and looks up the signed-in learner rather than accepting IDs in the question. The service needs a database for personal answers, but no language model.
