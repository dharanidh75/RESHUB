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
`python -m backfill_uploads` before restarting to fingerprint older active files.
It reports counts only. Missing files and pre-existing duplicates keep their rows
and paths. Resolve unavailable storage mounts before rerunning. The pass is repeatable.

New duplicate content within an active folder returns HTTP 409. The resource list
accepts optional after_id and limit (1–100). A failed resource can be retried via
POST /folders/{folder_id}/resources/{resource_id}/retry. Pending jobs resume on startup.
Soft deletion retains files and vectors for undo. No expired data is purged by this migration.

To roll back M2 alone, stop workers and run `python -m alembic downgrade 0001_deletion_intent`.
This drops the new indexes and derived digests, retaining files and resource rows.
