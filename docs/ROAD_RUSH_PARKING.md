# Road Rush: parking practice

Road Rush now offers **City run** (speed and STOP checkpoints) and **Parking practice** (a car bay exercise). The city result screen uses saved checkpoints for its Groq coaching summary; parking currently uses deterministic advice based on positioning and contacts.

## Enable saved parking results

Apply the checked-in migrations from the backend directory, with the project's virtual environment active:

```bash
cd backend
python -m alembic current
python -m alembic upgrade head
```

On Windows PowerShell from the repository root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Migration `0010_parking_attempts` adds `parking_attempts`; `0011_merge_enquiry_and_parking` joins it with the enquiry email migration. Confirm that `DATABASE_URL` targets the intended database before upgrading; never apply a migration to a shared database without reviewing its current revision and getting the required approval. Restart the backend after code changes.

Open `/m/road-rush`, choose **Parking practice**, read the instructions, then select **Start parking**. In development, `/m/road-rush?preview=1` supports practice without login or database writes.

## Controls and completion

- W / Up: accelerate forward. S / Down: reverse. Hold the opposite direction to slow down and then change direction.
- A / Left and D / Right: steer. Steering direction reverses while backing up.
- Space: brake. Touch users can hold the on-screen steering and movement controls together.
- Click the driving area to focus it. Losing focus pauses movement and clears held controls.
- Fit the whole car inside the orange bay, within 12 degrees of its long axis. Forward and reverse entries both count.
- Hold below 0.5 km/h for two seconds. The outline turns green while the hold is accumulating.
- Each distinct cone or boundary contact deducts 10 from 100 practice points, with a floor of zero. There is no time penalty.
- Restart creates a new attempt; unfinished attempts are not saved.

The backend recalculates bay containment, heading, speed, hold duration and score when saving. Repeating a save with the same attempt key and payload returns the existing record. Reusing a key with different telemetry returns a conflict. The learner identity comes from the authenticated account.

This is a practice prototype: movement, contact counts and hold duration are reported by the client, not independently replayed on the server. Results are not a licence certification or competitive anti-cheat system. Parking results do not consume real lesson credits or change instructor skill ratings.

## Manual review checklist

1. Start an authenticated parking run and confirm the car moves forward, reverses, steers and brakes.
2. Touch a cone or edge: the car should stop at the obstacle and record a contact. Holding against it should not count every animation frame.
3. Enter the bay at an angle or leave part of the car outside: it should not finish.
4. Align the car fully inside the bay, brake, and hold for two seconds: a result should appear and save.
5. Temporarily disconnect the backend at completion: the result should offer retry. Reconnect and retry without creating another attempt.
6. Complete a preview run: the result should explicitly say it was not saved.
7. Check both a narrow touch viewport and a desktop keyboard viewport. Switch focus away while driving and verify the car pauses.
8. Return to City run and check that its existing rules, vehicle selection, checkpoint feedback and post-run review still work.

## Checks performed during implementation

- Frontend TypeScript and Vite production build passed.
- Python AST parsing passed for game modules and the new migration.
- Git whitespace checks passed.
- No application server was started, no database migration was applied, and interactive driving / live Supabase saving were not exercised.
- The build retains a warning about the Road Rush JavaScript chunk exceeding 500 kB. Parking UI and scene load as a separate deferred chunk.
