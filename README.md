# ResHub

[![ResHub checks](https://github.com/dharanidh75/RESHUB/actions/workflows/ci.yml/badge.svg?branch=dev)](https://github.com/dharanidh75/RESHUB/actions/workflows/ci.yml?query=branch%3Adev)

ResHub helps students turn research papers into cited answers, project notes, scheduled tasks and reports.

A student comparing three papers often has to reopen each PDF to check a claim, copy the evidence into notes and rebuild the same context for a presentation. ResHub keeps those steps in one project folder. The student can check a citation against the source before using it in a report.

[Try a workflow](#try-a-workflow) · [Local setup](#local-setup) · [Architecture](#architecture) · [Checks](#checks) · [Release guide](#release-guide)

## Try a workflow

1. Sign in, create a folder named **Literature review** and upload two papers you have permission to use. PDF, DOCX, TXT, Markdown and CSV are supported.
2. Wait for both resources to show **Indexed**. Ask **Compare the methods and limitations in both papers. Cite the evidence for each difference.**
3. Check the cited passages against the originals. If evidence is missing, check extraction and indexing before relying on the answer.
4. Copy the useful findings to Notes. Create a task to verify a result, schedule it in Calendar and reopen the folder to check saved work.
5. Generate a report or presentation from the project. Review the output before sharing. Export formats include DOCX, PDF, PPTX and XLSX.

## Local setup

Use Python 3.12, Node.js 22, PostgreSQL with TLS, Firebase Authentication, a Groq API key and libmagic. On Debian or Ubuntu install libmagic1 and libgomp1. Use a separate development database.

### API

From the repository root, using Bash and a fresh checkout, run

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

Fill in the ignored backend environment file before continuing. Use a PostgreSQL URL, an exact browser origin and the Groq API key. Set FIREBASE_SERVICE_ACCOUNT_B64 to the base64-encoded service account JSON or use FIREBASE_SERVICE_ACCOUNT_PATH outside the repository. Base64 is reversible. Keep both forms private.

```bash
python -m scripts.prepare_db
python -m alembic current
python -m uvicorn main:app --reload
```

The preparation command creates the model tables on an empty database and applies Alembic migrations. Back up existing databases first. Check [liveness](http://localhost:8000/ping), [readiness](http://localhost:8000/ready) and [interactive API documentation](http://localhost:8000/docs).

### Web app

In a second terminal from the repository root, run

```bash
cd frontend
cp -n .env.example .env
npm ci
```

Set VITE_API_URL to http://localhost:8000 and fill the six VITE_FIREBASE_* values from the same Firebase project's web configuration. Enable the sign-in provider and authorize localhost in Firebase. Run `npm run dev` and open http://localhost:5173. Everything prefixed with VITE_ is public in the built app.

## Architecture

```mermaid
flowchart LR
    UI[React workspace] --> API[FastAPI routers]
    API --> Auth[Firebase identity]
    API --> S[Services]
    S --> R[Repositories]
    R --> DB[(PostgreSQL)]
    S --> A[LangGraph]
    A --> V[(Chroma and FastEmbed)]
    A --> L[Groq]
    S --> F[File storage and renderers]
```

The [backend](backend/app) separates HTTP routing, schemas, business logic, data access, integrations and document rendering. [React](frontend/src) displays the workspace and reads streamed chat events. PostgreSQL stores ownership and workflow state. Chroma stores searchable passages. The API runs recovery jobs for indexing and account cleanup.

### Core data relationships

```mermaid
erDiagram
    USERS ||--o{ FOLDERS : owns
    FOLDERS ||--o{ RESOURCES : contains
    FOLDERS ||--o{ NOTES : contains
    FOLDERS ||--o{ TASKS : contains
    TASKS ||--o| TASK_SLOTS : schedules
    USERS ||--o{ CONVERSATIONS : starts
    FOLDERS o|--o{ CONVERSATIONS : scopes
    USERS ||--o{ AGENT_PLANS : proposes
```

See [SQLAlchemy models](backend/app/models.py) and [schema revisions](backend/migrations/versions) for the full schema.

### Folder chat API

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as FastAPI
    participant Agent as Agent
    participant DB as PostgreSQL
    UI->>API: POST /folders/{id}/chat/ with Firebase ID token
    API->>DB: Check folder ownership after token verification
    DB-->>API: Authorized folder
    API->>Agent: Process message in folder scope
    Agent-->>API: Answer stream and source references
    API-->>UI: Server-sent delta events
    API->>DB: Persist successful turn
    API-->>UI: Metadata with session_id and saved status
```

Send a JSON body such as `{"message":"Compare both papers"}`. Reuse the returned session ID for follow-ups. HTTP 200 opens the stream. Check the final metadata for persistence. For manual task retries, reuse the same UUID in the Idempotency-Key header with the same request body.

## Checks

[GitHub Actions](.github/workflows/ci.yml) runs backend tests with an 80% coverage floor, PostgreSQL migration and concurrency checks, frontend tests, lint, build, embedding checks on pushes, and container smoke tests. The browser fixture simulates Firebase and uses disposable data.

| Reproducible check | Recorded result on [M9](https://github.com/dharanidh75/RESHUB/commit/154cb16f1872e9407cedd64c3f4eb6d10dec9555) |
|---|---|
| Backend suite | 105 passed, 91.29% coverage |
| Eight concurrent submissions with one request key | One task |
| Five simulated users reading five local SQLite routes | 3,015 requests, zero failures, aggregate p95 of 7 ms |
| Eight fixed [retrieval examples](backend/tests/test_rag_quality.py) | Top-three hit rate of 75% for supplied semantic rankings and 100% after hybrid retrieval |

These figures describe test fixtures. Live provider quality and production latency depend on the documents, network and host.

## Release guide

Use a single API process with persistent storage, a managed PostgreSQL database and an HTTPS reverse proxy. The [Compose configuration](docker-compose.yml) binds ports 80 and 8000 to loopback. Route the web and API origins separately, disable buffering for chat streams and allow multipart uploads above the 10 MiB file limit.

**Existing installations** — Before recreating an old container, stop writes and copy its /data directory, any /app/users and /app/chroma_memory_db state, and the legacy uploads and chroma_data volumes to protected storage. Inspect the actual paths configured in the old environment. The new workspace volume does not import those files automatically. Restore to the matching paths below and verify ownership as appuser before starting. Preserve absolute paths used by existing resource records.

1. Use a verified dev commit. Keep backend secrets in backend/.env. Set RESHUB_ENV=production, exact HTTPS CORS_ORIGINS, DATABASE_URL, FIREBASE_SERVICE_ACCOUNT_B64 and GROQ_API_KEY. Use the public HTTPS API URL and Firebase web values in a separate root .env for Compose build arguments.
2. Keep the same Compose project name across releases. The workspace volume holds /data/uploads including profiles, /data/chroma, /data/users, /data/memory and the model cache. If using Chroma Cloud, configure CHROMA_API_KEY, CHROMA_TENANT and CHROMA_DATABASE and back up that service separately.
3. After a verified backup, run the following from the repository root.

```bash
docker compose build
docker compose stop backend
docker compose run --rm backend python -m scripts.prepare_db
docker compose up -d --wait --wait-timeout 180
curl -fsS http://127.0.0.1:8000/ready
curl -fsS http://127.0.0.1/health
```

Monitor /ping for process health and /ready for database, vector store and storage availability. Alert on repeated 503 responses, readiness_failed, maintenance_failed and chat_persistence_failed. Check Firebase sign-in, upload, retrieval and export with a test account before onboarding users. Keep credentials, chat content and query strings out of logs.

### Backup and rollback

Pause writes and stop the API. With a secure PostgreSQL service configuration, run `pg_dump -Fc -f reshub.dump` against the selected database and snapshot the workspace volume at the same point. Store encrypted copies outside the checkout. Restore with `pg_restore --exit-on-error -d reshub_restore reshub.dump` into a fresh database and attach a cloned volume to an isolated instance. Verify the revision, row counts, file downloads and a cited answer before relying on the backup. Keep recovery workers isolated from live external accounts.

For rollback, stop writes, retain the failed release for diagnosis and use the previous verified images with a compatible schema. If incompatible, restore the matching database and volume together after reconciling newer writes. Never remove production volumes during rollback.

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit your changes (`git commit -m 'Add your feature'`)
4. Push to the branch (`git push origin feature/your-feature`)
5. Open a Pull Request

---

## License

[MIT](LICENSE)

---

> Built by [Dharanidharan J](https://github.com/dharanidh75) and [Kamaleshwaran S N](https://github.com/WhiteDevil-007-git) · ResHub is a research-first AI workspace designed for developers and students who think in projects.
