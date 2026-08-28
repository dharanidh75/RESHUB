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
- **JWT Authentication** — Secure login, registration, and persistent user sessions.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   React Frontend                    │
│         (Vite + JSX, JWT auth, Axios)               │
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
| Frontend | React 18, Vite, Framer Motion, Axios |
| Backend | FastAPI, Python 3.11+ |
| Database | PostgreSQL, SQLAlchemy ORM |
| Vector Store | ChromaDB |
| Embeddings | `all-MiniLM-L6-v2` (Sentence Transformers) |
| LLM | Groq API (`openai/gpt-oss-20b` & `llama-3.1-8b-instant`) |
| Agent Framework | LangGraph |    
| Auth | JWT (python-jose), bcrypt, Authlib |
| Document Engine | PyMuPDF, python-docx, reportlab, python-pptx, openpyxl |

---

## Project Structure

```
ResHub/
├── ResHub-backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── database.py              # SQLAlchemy models & DB engine
│   ├── auth.py                  # JWT auth utilities
│   ├── requirements.txt
│   ├── routers/
│   │   ├── auth.py              # /auth endpoints
│   │   ├── folders.py           # /folders endpoints
│   │   ├── resources.py         # File upload & management
│   │   ├── notes.py             # Notes CRUD
│   │   ├── tasks.py             # Task CRUD
│   │   ├── chat.py              # Chat endpoint (agent entry)
│   │   ├── history.py           # Database-backed chat history
│   │   └── document.py          # PDF/DOCX/PPT generation engine
│   ├── agents/
│   │   ├── graph.py             # LangGraph multi-agent graph
│   │   ├── memory.py            # Personalization & Cross-session memory
│   │   └── classifier.py        # Fast intent router
│   └── rag/
│       ├── chroma_store.py      # ChromaDB collection management
│       └── indexer.py           # Document chunking & indexing
│
└── ResHub-frontend/
    ├── src/
    │   ├── App.jsx              # Routing & global state
    │   ├── project_folder.jsx   # Per-folder interactive workspace
    │   └── api.js               # Axios API client
    ├── index.html
    └── package.json
```

---

## Getting Started

### Prerequisites

Make sure you have the following installed:

- **Python 3.11+**
- **Node.js 18+** and **npm**
- **PostgreSQL** (local or hosted, e.g. Supabase)
- A **Groq API key** — get one free at [console.groq.com](https://console.groq.com)

---

### Backend Setup

**1. Clone the repository**

```bash
git clone https://github.com/dharanidh75/RESHUB.git
cd reshub/backend
```

**2. Create and activate a virtual environment**

```bash
uv venv .venv
source .venv/bin/activate
```

**3. Install dependencies**

```bash
uv pip install -r requirements.txt
```

**4. Configure environment variables**

Create a `.env` file in the `backend/` folder:

```env
DATABASE_URL=postgresql+psycopg2://postgres.your_project_ref:password@aws-0-region.pooler.supabase.com:6543/postgres
SECRET_KEY=your_super_secret_jwt_key
GROQ_API_KEY=your_groq_api_key
```

**5. Initialize the database**

```bash
python -c "from database import Base, engine; Base.metadata.create_all(bind=engine)"
```

**6. Start the backend server**

```bash
./start.sh
# or manually via: uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

---

### Frontend Setup

**1. Navigate to the frontend directory**

```bash
cd ../frontend
```

**2. Install dependencies**

```bash
npm install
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
1. Parsed natively (PyMuPDF, python-docx, etc.).
2. Split into overlapping contextual chunks.
3. Embedded using `all-MiniLM-L6-v2`.
4. Stored in a strict **per-folder ChromaDB collection**.

When you ask a question, the query is embedded, relevant chunks are retrieved, and the LLM synthesizes an answer directly grounded in those chunks—falling back to global knowledge only when necessary.

### Cross-Session Memory

Behind the scenes, ResHub maintains a continuous `soul.txt` memory profile of your conversational behavior, project interests, and preferences. When you start a new chat, the system pulls your personalized profile so it never treats you like a stranger, enabling true cross-session continuity.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Register a new user |
| `POST` | `/auth/login` | Login, get JWT token |
| `GET` | `/folders` | List all folders |
| `POST` | `/folders` | Create a folder |
| `POST` | `/folders/{id}/generate-document/`| Generate PDF/DOCX/PPT/XLSX summary |
| `POST` | `/folders/{id}/resources` | Upload a file to a folder |
| `GET` | `/notes` | Get notes |
| `POST` | `/notes` | Create a note |
| `GET` | `/tasks` | Get tasks |
| `POST` | `/chat` | Send a message to the agent |
| `GET` | `/history` | Get database-backed chat history |

Full interactive docs available at `/docs` when the backend is running.

---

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
