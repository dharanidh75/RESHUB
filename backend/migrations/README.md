# Account deletion migration

For an existing installation, back up PostgreSQL and stop old API workers.
From backend, use the same DATABASE_URL and storage settings as the API.

```sh
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m alembic current
```

Then start the API. On an empty database, initialize the schema with the
application first. This revision only upgrades an existing users table.

All workers need the same persistent uploads, profiles, user memory and
vector stores. Verify UPLOADS_DIR points to the existing project folders.
The worker retries pending deletions every minute. A pending account stays
blocked. If cleanup errors persist, restore access to Firebase and storage
and let the worker retry. Do not clear pending markers manually.

Before rolling back this revision, drain pending jobs and stop the API.
Run `python -m alembic downgrade base` only from revision 0001_deletion_intent.
Downgrading cannot restore deleted accounts or files.

## M2 storage upgrade

Back up the database and uploads, stop workers and run `python -m alembic upgrade head`
from backend. Ensure UPLOADS_DIR resolves to the existing storage root. Run
`python -m scripts.backfill_uploads` before restarting to fingerprint older active files.
It reports counts only. Missing files and pre-existing duplicates keep their rows
and paths. Resolve unavailable storage mounts before rerunning. The pass is repeatable.

New duplicate content within an active folder returns HTTP 409. The resource list
accepts optional after_id and limit (1–100). A failed resource can be retried via
POST /folders/{folder_id}/resources/{resource_id}/retry. Pending jobs resume on startup.
Soft deletion retains files and vectors for undo. No expired data is purged by this migration.

To roll back M2 alone, stop workers and run `python -m alembic downgrade 0001_deletion_intent`.
This drops the new indexes and derived digests, retaining files and resource rows.

## M3 conversations

Stop the API and back up the database before running `python -m alembic upgrade head`.
Revision 0003_conversations groups existing messages by owner, project and session.
It leaves message IDs, text and feedback intact. Existing messages are not sent for
automatic summarization during migration. New summaries cover five new turns at a
time. A failed batch is retried on a subsequent turn. Clearing memory retains
history and excludes previously saved turns from future summary batches.

Old user-wide memory files and vectors are preserved but excluded from chat context
because they lack reliable project boundaries. Clearing a conversation summary
does not delete these legacy files. Account cleanup still handles legacy storage.

Downgrading to 0002_storage copies titles back to first messages and removes the
new summaries. Back up the conversations table before downgrading.

## M5 multi-step plans

Stop old workers, back up PostgreSQL and run `python -m alembic upgrade head`
before deploying the API. Revision 0004_agent_plans adds a table for plan previews,
step receipts, and the optional PDF. No existing data is rewritten. Downgrade
refuses to drop a populated table.

Use Project plans or /plan in either chat. Preview and confirm the full plan.
The client requests one ordered step at a time. Each step commits its changes
and receipt atomically. Cancelling or closing the client leaves completed
steps intact. Reopen Project plans to resume a paused run. Reusing the same
request ID returns the original plan. Replaying a completed step returns its
current progress. A cancelled plan cannot resume.

A plan can create one folder, notes, up to 100 tasks in groups of at most 20,
and a PDF snapshot of approved plan content. Day labels do not set deadlines.

## M6 calendar

Back up PostgreSQL, stop old workers and run `python -m alembic upgrade head`.
Revision 0005_calendar adds scheduling metadata and a deadline index. It leaves
existing deadlines untouched. Legacy timestamps without offsets are interpreted
as UTC. The task API continues to expose the existing deadline format. Calendar
responses carry explicit UTC timestamps. Downgrade blocks while slots exist.

Calendar shows active project tasks. Select an existing task in its project to
schedule it. The end time is the deadline. Repeating a task creates separately
completable occurrences. Reschedule and clear affect just the selected occurrence.
A series uses local wall time, clamping monthly dates to the last day of shorter
months. Ambiguous or nonexistent local times must be changed before booking.
Reminders are in-app only and poll once per minute on home and project screens.

In Project plans enable Schedule plan tasks, set the daily window and preview.
Matching daily task groups stay on their respective days. Other groups are
balanced by available minutes. The schedule is committed as one step and
rechecks conflicts against all active projects before writing. If capacity
runs out, earlier confirmed tasks remain. Free the conflicting time and resume.
