# Enterprise Knowledge Copilot

> A full-stack, multi-tenant AI Knowledge Copilot that lets users upload documents (PDF, DOCX, TXT) and timestamped video transcripts to get **citation-grounded, streamed answers**—with strict per-user data isolation and switchable cloud (Groq) or offline local (Ollama) LLM inference.

![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react&logoColor=black)
![MongoDB](https://img.shields.io/badge/MongoDB_Atlas-Vector_Search-47A248?style=flat&logo=mongodb&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LPU_Inference-F55036?style=flat)
![Ollama](https://img.shields.io/badge/Ollama-Llama_3.2-black?style=flat)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker&logoColor=white)

---

## What Is This?

Finding specific answers buried inside 100-page PDFs or multi-hour lecture/meeting recordings is slow—you cannot `Ctrl+F` a video, and public chatbots neither access private files nor isolate data across users.

**Enterprise Knowledge Copilot** solves this with a multi-tenant Retrieval-Augmented Generation (RAG) platform:

1. **Citation-Grounded Answers:** Upload PDF, DOCX, TXT files or timestamped JSON transcripts. Relevant answers cite inline sources (`[Source: handbook.pdf]`) or clickable video timestamps (`[Lecture 11 at 03:15]`) that jump directly to the exact video moment.
2. **Document-First Hybrid Fallback:** Prioritizes workspace documents with zero-temperature (`0.0`) grounding and inline citations, while gracefully answering general-knowledge or coding questions with an explicit general-knowledge note when the topic is not in the workspace.
3. **Strict Multi-Tenant Isolation:** Every user's private workspaces, documents, vector chunks, threads, and messages are isolated at both the API layer (JWT + ownership checks returning `404`) and the vector query layer (`workspace_id` pre-filtering in `$vectorSearch`).
4. **Public Demo Workspace + Private Workspaces:** Supports shared public demo workspaces (pre-indexed lecture transcripts) alongside private user-owned workspaces, plus a **Normal Chat** mode.

---

## Features

| Feature | Details |
|---|---|
| 🔐 **Auth** | Stateless JWT (HS256) signup/login, bcrypt-hashed passwords (`passlib`) |
| 🏢 **Multi-tenancy** | Private & shared workspaces with ownership enforcement in MongoDB + `$vectorSearch` |
| 📄 **Document Ingestion** | PDF (`pypdf`), DOCX (`python-docx`), TXT upload with 1,000-char / 150-overlap chunking |
| 🎬 **Timestamped Transcripts** | JSON lecture/meeting transcript upload storing `start_time`/`end_time` → clickable video chips |
| 🧠 **Query Rewriting** | Conditional pronoun router (`needs_condensation`) rewrites follow-up queries using chat history |
| 🔍 **Vector Search** | 384-dim local ONNX embeddings (`all-MiniLM-L6-v2` via `onnxruntime`) + MongoDB Atlas `$vectorSearch` (top-5, 50 candidates) |
| ⚡ **Dual LLM Engine** | Fast cloud streaming via **Groq** (`LLM_PROVIDER=groq`) or 100% offline local inference via **Ollama** (`LLM_PROVIDER=ollama`) |
| 💬 **Streaming Chat** | Server-Sent Events (SSE) token-by-token streaming executed off the async event loop |
| ✨ **Suggested Questions** | LLM generates 3 clickable starter questions from workspace excerpts |
| 🛡️ **Rate Limiting & Limits** | SlowAPI (5 req/min auth, 10 req/min uploads) and 5 MB max upload size |
| 🗑️ **Full CRUD Cleanup** | Cascade delete for workspaces, individual documents (+ chunks), and threads (+ messages) |
| 🐳 **Docker Compose** | Multi-container setup (FastAPI backend on `:8000` + Nginx-served React SPA on `:3000`) |
| ✅ **26 Automated Tests** | Pytest + pytest-asyncio suite covering auth, CRUD, and cross-user isolation |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         Browser                             │
│          React 18 + Vite (dev :5173 / Docker :3000)         │
└─────────────────────┬───────────────────────────────────────┘
                      │  HTTP / SSE (Bearer JWT)
┌─────────────────────▼───────────────────────────────────────┐
│              FastAPI Backend (port 8000)                     │
│                                                             │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ Auth & CRUD │  │  Ingestion   │  │   Chat / RAG      │  │
│  │ (JWT,       │  │ (pypdf/docx, │  │ (pronoun router,  │  │
│  │  bcrypt,    │  │  1000/150    │  │  $vectorSearch,   │  │
│  │  SlowAPI)   │  │  ONNX embed) │  │  SSE streaming)   │  │
│  └─────────────┘  └──────┬───────┘  └────────┬──────────┘  │
└──────────────────────────┼───────────────────┼──────────────┘
                           │                   │
              ┌────────────▼──────────┐   ┌────▼──────────────────┐
              │    MongoDB Atlas      │   │  LLM Provider Switch   │
              │  • users / workspaces │   │  • Groq Cloud API      │
              │  • threads / messages │   │    (low-latency LPU)   │
              │  • documents          │   │  • Ollama Local API    │
              │  • chunks ($vector)   │   │    (Llama 3.2 offline) │
              └───────────────────────┘   └───────────────────────┘
```

---

## Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Backend** | FastAPI (Python 3.10) + Motor | Async REST API, SSE streaming, non-blocking MongoDB driver |
| **Frontend** | React 18 + Vite + Nginx | Interactive chat UI, markdown/citation chip rendering, file uploads |
| **Database & Vector Store** | MongoDB Atlas (`$vectorSearch`) | Stores relational app state + 384-dim chunk vectors (`cosine` similarity) |
| **Embeddings** | Local ONNX (`DefaultEmbeddingFunction`) | Self-contained 384-dim `all-MiniLM-L6-v2` embeddings via `onnxruntime` (no external embed API needed) |
| **LLM Provider** | Groq Cloud SDK / Ollama SDK | Switchable cloud inference (`groq`) or air-gapped local LLM (`ollama`) |
| **Auth & Security** | `python-jose` (JWT) + `passlib` (`bcrypt`) + `slowapi` | Stateless auth, salted password hashing, endpoint rate limiting |
| **Containerization** | Docker + Docker Compose | Reproducible backend & multi-stage frontend builds |
| **Testing** | Pytest + `pytest-asyncio` + `httpx` | 26 automated tests for auth, ownership, and cross-tenant isolation |

---

## Quick Start

### Option 1 — Docker Compose (Recommended)

> Requires Docker Desktop installed and running, plus a MongoDB Atlas URI (with Vector Search) and Groq API key (or local Ollama).

```bash
git clone https://github.com/Manthan2006-ass/enterprise-knowledge-copilot.git
cd enterprise-knowledge-copilot

# Copy environment template and fill in your credentials
cp .env.example .env

# Build and start backend (:8000) and frontend (:3000)
docker compose up --build
```

Then open **http://localhost:3000** in your browser.

---

### Option 2 — Manual (Local Development)

**Prerequisites:** Python 3.10+, Node 20+, MongoDB Atlas URI (or local MongoDB for non-vector CRUD/tests), and either a Groq API key or Ollama installed locally.

**1. Set up backend**
```bash
cd backend
pip install -r requirements.txt
cp ../.env.example .env   # fill in SECRET_KEY, MONGO_URI, GROQ_API_KEY (or LLM_PROVIDER=ollama)

python -m uvicorn main:app --reload --port 8000
# API docs: http://localhost:8000/docs
```

**2. Set up frontend**
```bash
cd frontend
npm install
npm run dev
# App runs at http://localhost:5173
```

**3. (Optional) Run 100% offline with Ollama**
```bash
ollama pull llama3.2:3b
# Set LLM_PROVIDER=ollama and OLLAMA_MODEL=llama3.2:3b in .env
```

---

## Environment Variables

Create a `.env` file in the project root (and/or `backend/.env` for local uvicorn) using `.env.example`:

```env
SECRET_KEY=your-super-secret-jwt-key-change-this-in-production
MONGO_URI=mongodb://localhost:27017
DB_NAME=enterprise_copilot_db

# LLM Provider: "groq" (cloud LPU) or "ollama" (100% offline local)
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b

# Optional (used when LLM_PROVIDER=ollama)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
```

---

## How the RAG Pipeline Works

```
User uploads PDF / DOCX / TXT / JSON transcript
      │
      ▼
Extract text (pypdf / python-docx) or parse timestamped segments
      │
      ▼
Split into 1,000-char chunks (150-char overlap) [or keep segment timestamps]
      │
      ▼
Embed locally with 384-dim ONNX (all-MiniLM-L6-v2) → store in MongoDB `chunks`
      │
User asks a question in a workspace thread
      │
      ▼
Verify thread ownership (user_id) & workspace access (owner or is_public)
      │
      ▼
Conditional Pronoun Router (`needs_condensation`):
  If follow-up contains pronouns/shorthand → rewrite query using last 4 turns
      │
      ▼
Embed query → MongoDB Atlas `$vectorSearch`
(numCandidates: 50, limit: 5, filter: {workspace_id})
      │
      ▼
Dynamic prompt selection (`has_video_chunks` check):
  • Video transcripts → cite `[Lecture XX at MM:SS]`
  • Standard docs     → cite `[Source: filename]`
  • Out-of-scope Qs   → general-knowledge fallback with transparency note
      │
      ▼
Stream tokens at temperature=0.0 over SSE (`POST /api/chat/stream`)
```

---

## Running Tests

```bash
cd backend
pytest          # run all 26 tests
pytest -v       # verbose output
pytest tests/test_messages_and_isolation.py
```

*(Note: `conftest.py` targets an isolated `enterprise_copilot_test_db` database on `MONGO_URI` with a 2s server selection timeout so tests never touch dev/prod data.)*

**What's covered:**
- Signup, duplicate-email rejection, login, wrong-password rejection, JWT validation (`/api/me`)
- Workspace creation and per-user visibility isolation
- Thread creation (normal + workspace-scoped) and ownership checks
- Message creation, listing, and **`404` cross-user isolation** across threads, messages, uploads, and `/api/chat/stream`

---

## API Reference

Interactive OpenAPI docs when running locally:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check + MongoDB ping |
| `POST` | `/api/auth/signup` | Register a new user |
| `POST` | `/api/auth/login` | Login, receive JWT bearer token |
| `GET` | `/api/me` | Verify token & return current `user_id` |
| `GET` | `/api/workspaces` | List owned + public workspaces |
| `POST` | `/api/workspaces` | Create a workspace |
| `PATCH` | `/api/workspaces/{id}` | Update workspace name / public flag |
| `DELETE` | `/api/workspaces/{id}` | Cascade delete workspace, docs, chunks, threads & messages |
| `GET` | `/api/workspaces/{id}/documents` | List documents in workspace |
| `POST` | `/api/workspaces/{id}/documents/upload` | Upload PDF / DOCX / TXT (max 5 MB) |
| `POST` | `/api/workspaces/{id}/documents/upload-transcript` | Upload timestamped JSON transcript |
| `DELETE` | `/api/workspaces/{id}/documents/{doc_id}` | Delete document & its vector chunks |
| `GET` | `/api/workspaces/{id}/suggested-questions` | AI-generated starter questions |
| `GET` | `/api/threads` | List threads (optionally filtered by `workspace_id`) |
| `POST` | `/api/threads` | Create a normal or workspace thread |
| `DELETE` | `/api/threads/{id}` | Delete thread + its messages |
| `POST` | `/api/chat/stream` | SSE streaming RAG / normal chat |

---

## Project Structure

```
enterprise-knowledge-copilot/
├── backend/
│   ├── main.py             # FastAPI app, lifespan index setup, auth, workspace & thread routes
│   ├── chat.py             # Pronoun router, Atlas $vectorSearch RAG, SSE streaming
│   ├── ingestion.py        # PDF/DOCX/TXT & transcript upload, chunking, deletion
│   ├── embedding_utils.py  # 384-dim ONNX embedding helper (DefaultEmbeddingFunction)
│   ├── llm_provider.py     # Switchable Groq Cloud & Ollama Local LLM client
│   ├── auth.py             # JWT creation/verification, bcrypt hashing, ObjectId helpers
│   ├── database.py         # Motor async MongoDB client
│   ├── models.py           # Pydantic request schemas
│   ├── limiter.py          # SlowAPI rate limiter instance
│   ├── eval_rag.py         # Retrieval hit-rate & TTFT latency benchmark script
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/              # 26 pytest tests (auth, CRUD, cross-tenant isolation)
├── frontend/
│   ├── src/
│   │   ├── App.jsx                 # Root component, auth & workspace/thread state
│   │   ├── api.js                  # REST + SSE client helpers
│   │   ├── components/
│   │   │   ├── ChatWindow.jsx      # Streaming chat UI, doc/video citation chips, uploads
│   │   │   ├── Sidebar.jsx         # Workspaces, threads, deletion controls
│   │   │   ├── WelcomeScreen.jsx
│   │   │   └── Modal.jsx
│   │   └── pages/
│   │       ├── Login.jsx
│   │       └── Signup.jsx
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
├── DEPLOYMENT_GUIDE.md
└── .env.example
```
