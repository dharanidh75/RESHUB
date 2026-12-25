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
