# ResHub — AI-Powered Research Workspace

> **ResHub** is an elite, agent-driven research workspace where you can organize projects into folders, upload reference documents, manage tasks and notes, and chat with a highly capable AI that deeply understands your content — powered by a multi-agent RAG pipeline and persistent memory.

---

## Table of Contents

- [What is ResHub?](#what-is-reshub)
- [Key Features](#key-features)
- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Backend Setup](#backend-setup)
  - [Frontend Setup](#frontend-setup)
  - [Environment Variables](#environment-variables)
- [How It Works](#how-it-works)
  - [Multi-Agent System](#multi-agent-system)
  - [RAG Pipeline](#rag-pipeline)
  - [Cross-Session Memory](#cross-session-memory)
- [API Reference](#api-reference)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## What is ResHub?

ResHub turns scattered research files into interactive, intelligent workspaces. You create a **project folder**, upload your reference documents (PDFs, Word files, text files), and immediately begin interacting with them. 

Unlike a generic chatbot, ResHub uses an advanced RAG (Retrieval-Augmented Generation) pipeline. Ask it "What does the methodology section say?" and it retrieves the exact answer strictly from your documents, avoiding hallucinations. Furthermore, it features a native **Document Generation Engine**, capable of synthesizing your resources and notes into highly professional PDF, DOCX, PPT, and Spreadsheet exports with a single click.

---

## Key Features

- **Isolated Project Workspaces** — Organize research into distinct folders, each with its own vector database.
- **Document Upload & Auto-Indexing** — Upload PDF, DOCX, or TXT files. They are automatically chunked and indexed.
- **Strict RAG Chatbot** — Get answers grounded in your actual documents.
- **Global AI Assistant** — Manage folders, tasks, and notes via natural language.
- **Document Generation Engine** — Instantly export AI-synthesized summaries to PDF, DOCX, PowerPoint (PPT), and Excel (Spreadsheets).
- **Persistent Cross-Session Memory** — The AI builds a personalized memory profile of your workflows across all sessions.
- **Real-Time Streaming** — LLM responses stream to the UI in real time.
- **Task & Note Management** — Track to-dos and capture rich text notes effortlessly, or let the AI save notes for you.
- **Firebase Authentication** — Secure login, registration, and persistent user sessions.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   React Frontend                    │
│         (Vite + JSX, Firebase, Axios)               │
└──────────────────────┬──────────────────────────────┘
                       │ REST API
┌──────────────────────▼──────────────────────────────┐
│              FastAPI Backend                        │
│   /auth  /folders  /tasks  /notes  /chat  /history  │
└──────┬───────────────────────────┬──────────────────┘
       │                           │
┌──────▼──────┐           ┌────────▼────────┐
│ PostgreSQL  │           │  LangGraph      │
│ (SQLAlchemy)│           │  Agent System   │
│             │           │                 │
│ Users       │           │ Intent Router   │
│ Folders     │           │  ├─ folder_agent│
│ Resources   │           │  ├─ task_agent  │
│ Notes       │           │  ├─ notes_agent │
│ Tasks       │           │  ├─ resource_agent
│ ChatHistory │           │  └─ rag_agent   │
└─────────────┘           └────────┬────────┘
                                   │
                          ┌────────▼────────┐
                          │   ChromaDB      │
                          │ (Per-folder     │
                          │  vector store)  │
                          │                 │
                          │ Embeddings:     │
                          │ all-MiniLM-L6   │
                          └─────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Framer Motion, Axios |
| Backend | FastAPI, Python 3.11+ |
| Database | PostgreSQL, SQLAlchemy ORM |
| Vector Store | ChromaDB |
| Embeddings | `all-MiniLM-L6-v2` (FastEmbed) |
| LLM | Groq API (`openai/gpt-oss-20b` by default) |
| Agent Framework | LangGraph |    
| Auth | Firebase Admin SDK |
| Document Engine | pypdf, python-docx, reportlab, python-pptx, openpyxl |

---

## Project Structure

- `backend/main.py` exposes the FastAPI app.
- `backend/app/routers` handles HTTP requests and delegates to services.
- `backend/app/services` implements use cases. Repositories handle persistence.
- `backend/app/models.py`, `db`, `schemas` and `views` define ORM models, sessions, validation and rendering.
- `backend/app/core` holds configuration, authentication, startup and errors.
- `backend/app/agents`, `rag`, `jobs` and `integrations` handle AI workflows, indexing and external systems.
- `backend/migrations`, `scripts` and `tests` contain Alembic revisions, maintenance commands and checks.
- `frontend/` contains the React app and its npm lockfile.

## Getting Started

### Prerequisites

Use Python 3.12, libmagic (libmagic1 on Debian), PostgreSQL with SSL, Node.js and npm.

### Backend Setup

From the repository root, run the following in a POSIX shell.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set `DATABASE_URL`, `GROQ_API_KEY` and `FIREBASE_SERVICE_ACCOUNT_PATH` in a private backend `.env`. Keep credentials outside Git. Preserve existing storage paths on upgrades.

Only for an empty database, initialize the tables first.

```bash
python -c "from app.db.session import create_tables; create_tables()"
```

For existing deployments, back up the database and follow [migration instructions](backend/migrations/README.md) before upgrading.

```bash
python -m alembic upgrade head
python -m uvicorn main:app --reload --port 8000
```

### Frontend Setup

**1. Navigate to the frontend directory**

```bash
cd ../frontend
```

**2. Install dependencies**

```bash
npm ci
```

**3. Configure the API base URL**

In `src/api.js`, confirm the base URL matches your backend:

```javascript
const API_BASE = "http://localhost:8000";
```

**4. Start the development server**

```bash
npm run dev
```

The app will be available at `http://localhost:5173`.

---

## How It Works

### Multi-Agent System

When you send a message to the chat, the backend evaluates it through a **LangGraph agent graph**:

1. **Intent Classifier:** Fast keyword matching resolves common actions (e.g., "create folder", "add task") instantly. If ambiguous, the LLM classifies the intent.
2. **Workspace Agents:** Specialized agents route database operations (`folder_agent`, `task_agent`, `notes_agent`, `resource_agent`).
3. **Document Engine:** If generating summaries, the `document_agent` orchestrates synthesis across your RAG chunks and triggers the PDF/DOCX pipeline.

### RAG Pipeline

When you upload a document:
1. Parsed natively (pypdf, python-docx, etc.).
2. Split into overlapping contextual chunks.
3. Embedded using `all-MiniLM-L6-v2`.
4. Stored in a strict **per-folder ChromaDB collection**.

When you ask a question, the query is embedded, relevant chunks are retrieved, and the LLM synthesizes an answer directly grounded in those chunks—falling back to global knowledge only when necessary.

### Cross-Session Memory

Behind the scenes, ResHub maintains a continuous `soul.txt` memory profile of your conversational behavior, project interests, and preferences. When you start a new chat, the system pulls your personalized profile so it never treats you like a stranger, enabling true cross-session continuity.

---

## API Reference

Run the API and open [Swagger UI](http://localhost:8000/docs) for the current routes and schemas. Use a Firebase ID token for authenticated requests.

## Roadmap

- [x] Streaming LLM responses (real-time token output)
- [x] Global chat history persistence and Session routing
- [x] Document Engine (Export summaries to PDF, DOCX, PPT, Spreadsheet)
- [x] Cross-session persistent AI memory profile
- [x] Export chat answers as notes
- [x] Dark mode / UI Polish
- [ ] Async document indexing (background task queue)
- [ ] Multi-user workspace / team folders
- [ ] Web URL indexing (scrape + RAG)
- [ ] Docker Compose setup for one-command deployment

---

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
