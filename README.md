# Agent Studio

A Copilot Studio-style platform to build, test, and publish production-grade AI agents—without writing per-agent code. 

Built with **FastAPI**, **LangGraph**, **PostgreSQL**, **Google Gemini**, and **React 18 + TypeScript (Vite)**.

---

## 🌟 Core Concepts

- **"An agent is data"**: No per-agent code is deployed. The builder writes an `AgentConfig` JSON; the runtime dynamically compiles it into an executable LangGraph state graph.
- **Control Plane vs. Runtime Plane**:
  - **Control Plane (`/api`)**: CRUD for agents, draft configs, tools, secrets, versions, and API keys.
  - **Runtime Engine (`/api/test-chat`, `/v1/chat`)**: Runs conversation turns, manages memory checkpoints, triggers human-in-the-loop approvals, streams SSE tokens, and logs execution traces.
  - **Ingestion Worker (`/api/agents/{id}/knowledge`)**: Parses documents (PDF, DOCX, TXT, MD), generates embeddings, and manages per-agent FAISS vector indices.
- **Model Tier Aliases**: Uses config-driven tier aliases (`"fast"` $\rightarrow$ Gemini Flash, `"pro"` $\rightarrow$ Gemini Pro) instead of hardcoding model IDs. Model deprecations only require updating `.env`.
- **Decoupled System Embeddings**: Knowledge embeddings (`EMBED_PROVIDER`, `EMBED_MODEL`) are configured at the system level so changing an agent's chat provider never corrupts vector retrieval.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI, Uvicorn, LangGraph, LangChain Core, Pydantic v2 |
| **Database & ORM** | PostgreSQL 16+, SQLAlchemy 2 (asyncpg), Alembic, `psycopg` (for checkpointer pool) |
| **Memory / Checkpoints** | `langgraph-checkpoint-postgres` (persists conversation graph state across restarts) |
| **LLMs & Embeddings** | Google Gemini (`langchain-google-genai`), Azure OpenAI fallback (`langchain-openai`) |
| **Vector Store** | FAISS CPU (`IndexFlatIP` with dynamic dimension detection & L2 normalization) |
| **Security & Secrets** | `cryptography.Fernet` (write-only encrypted secrets), SSRF protection with IP pinning |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS v4 (`@tailwindcss/vite`), TanStack Query, React Router |
| **Streaming** | Server-Sent Events (SSE) via `@microsoft/fetch-event-source` |

---

## 📋 Prerequisites

- **Python 3.12+**
- **Node.js 20+** and **npm**
- **PostgreSQL 16+** (running locally or via Docker)
- A **Google Gemini API Key** ([Google AI Studio](https://aistudio.google.com/))

---

## 🚀 Setup & Installation

### Option 1: Local Development (Recommended)

#### 1. Clone & Database Setup
Ensure PostgreSQL is running and create the `agent_studio` database:
```bash
# Using psql
psql -U postgres -c "CREATE DATABASE agent_studio;"
```

#### 2. Backend Setup
```bash
# Navigate to backend directory
cd backend

# Create and activate a Python virtual environment
python -m venv venv

# On Windows:
venv\Scripts\activate
# On Linux / macOS:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install greenlet

# Configure environment variables
cp .env.example .env
```

Open `backend/.env` and supply your **`GEMINI_API_KEY`**:
```ini
GEMINI_API_KEY=your_actual_gemini_api_key_here
GEMINI_FAST_MODEL=gemini-2.5-flash
GEMINI_PRO_MODEL=gemini-2.5-pro
EMBED_PROVIDER=gemini
EMBED_MODEL=models/gemini-embedding-001
```

Run database migrations:
```bash
alembic upgrade head
```

Start the FastAPI backend server:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
The API is now running at `http://localhost:8000` (Swagger docs available at `http://localhost:8000/docs`).

#### 3. Frontend Setup
In a new terminal window:
```bash
# Navigate to frontend directory
cd frontend

# Install npm dependencies
npm install

# Start the Vite development server
npm run dev
```
The frontend is now running at `http://localhost:5173`.

---

### Option 2: Docker Compose

You can start the entire stack (PostgreSQL, FastAPI API, and Vite Web) with Docker Compose:

```bash
# In the project root:
docker compose up --build
```
This automatically waits for PostgreSQL readiness, runs `alembic upgrade head`, and starts both services.

---

## 🔑 Default Credentials

The platform includes a single-admin authentication mechanism for MVP:

| Credential | Value |
| :--- | :--- |
| **Login URL** | `http://localhost:5173/login` |
| **Email** | `admin@agentstudio.local` |
| **Password** | `admin123` |

*(To change credentials, generate a bcrypt hash and update `ADMIN_EMAIL` and `ADMIN_PASSWORD_HASH` in `backend/.env`).*

---

## 🧪 Running Tests

### Backend Unit & Integration Tests
Runs the test suite with test database transactions and fake streaming LLMs:
```bash
cd backend
venv\Scripts\pytest tests
```

Output:
```
tests\test_agents.py::test_health PASSED
tests\test_agents.py::test_admin_login PASSED
tests\test_agents.py::test_agent_crud PASSED
tests\test_agents.py::test_chat_streaming PASSED

============================== 4 passed in 1.87s ==============================
```

### Frontend Type Check & Build
```bash
cd frontend
npm run build
```

---

## 📂 Project Structure

```
Agent Studio/
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI route controllers (auth, agents, chat)
│   │   ├── core/            # Config, security (JWT/Fernet), logging, errors
│   │   ├── db/              # SQLAlchemy session & ORM models
│   │   ├── runtime/         # LangGraph factory, LLM providers, executor, history
│   │   ├── schemas/         # Pydantic schemas (AgentConfig, API, events)
│   │   └── main.py          # FastAPI app lifespan, health checks, CORS
│   ├── migrations/          # Alembic migrations
│   ├── tests/               # Pytest test suite
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/             # API client & JWT storage
│   │   ├── components/      # Layout (Sidebar, Header), Builder tabs, TestChat, TracePanel
│   │   ├── pages/           # LoginPage, AgentBuilderPage
│   │   ├── types/           # TypeScript contracts for AgentConfig
│   │   └── App.tsx          # React Router & QueryClient setup
│   ├── package.json
│   ├── vite.config.ts
│   └── index.html
├── docker-compose.yml
└── README.md
```

---

## 🗺️ Implementation Roadmap

- [x] **Phase 0: Foundation**: PostgreSQL, Alembic migrations, JWT Auth, Docker Compose, layout shell.
- [x] **Phase 1: Agents + Streaming Chat**: Agent CRUD, `AgentConfig` schema, LangGraph ReAct agent factory, Gemini SSE streaming, persistent Test Chat panel, inline execution trace.
- [x] **Phase 2: Knowledge Ingestion (RAG)**: File uploads (PDF/DOCX/TXT/MD), chunking, Gemini embeddings with task types (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`), FAISS store with dynamic dimension verification, citations.
- [x] **Phase 3: Tools & Connectors**: SSRF-safe HTTP connector with IP pinning & redirect hops, MCP server loader with Gemini schema sanitizer, isolated code interpreter sandbox, encrypted write-only Fernet secrets.
- [x] **Phase 4: Publishing & Versions**: Immutable version snapshots, rollback, public `/v1/agents/{slug}/chat` endpoint, API keys, embeddable web chat widget (`widget.js`).
- [x] **Phase 5: Deterministic Flows & Approvals**: Flow compiler to LangGraph StateGraphs, human-in-the-loop approvals (`interrupt()`), interactive approval cards.
- [x] **Phase 6: Multi-Agent Delegation**: Sub-agent tool calling with DAG cycle checks (depth $\le 2$), nested traces, and conversation explorer.
