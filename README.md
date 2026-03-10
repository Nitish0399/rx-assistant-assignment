### Agentic Google Workspace Orchestrator

**Goal**: Orchestrate natural language queries across Gmail, Google Calendar, and Google Drive using FastAPI, PostgreSQL (pgvector), Redis, Celery, and LLM-based intent classification.

This repo focuses on the orchestration layer: intent classification, query planning, parallel execution across agents, vector search, and response synthesis.

### Tech Stack

- **Backend**: `FastAPI`
- **DB**: PostgreSQL + `pgvector` (for embeddings)
- **Cache / Broker**: Redis
- **Background tasks**: Celery
- **LLM / Embeddings**: OpenAI / Anthropic (pluggable; current code ships with a local stub)

### Project Layout

- `app/main.py` – FastAPI app factory and router wiring
- `app/config.py` – configuration via `pydantic` settings
- `app/db.py` – SQLAlchemy engine/session + base
- `app/models.py` – users, conversations, workspace caches, sync metadata
- `app/orchestrator/` – intent-to-plan-to-execution pipeline
- `app/agents/` – Gmail, GCal, Drive agent shells
- `app/nlp/intent_classifier.py` – pluggable intent classifier
- `app/embedding.py` – embedding abstraction (currently deterministic stub)
- `app/cache.py` – Redis-based caching helper
- `celery_app.py` – Celery app + sync task
- `migrations/001_init.sql` – SQL schema + pgvector indexes

### Running Locally

- **Create and activate virtualenv, install dependencies**:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- **Start PostgreSQL and create DB with pgvector** (example with Homebrew Postgres):

```bash
# If Postgres is not already running (Homebrew example)
brew services start postgresql@14

# Create database and apply schema + pgvector extension
createdb rx_assist
psql rx_assist -f migrations/001_init.sql
```

- **Start Redis** (for Celery broker/backend and caching):

```bash
# Homebrew install + launch
brew install redis
brew services start redis
```

- **Run FastAPI**:

```bash
uvicorn app.main:app --reload
```

- **Run Celery worker** (in a second terminal, with the same venv activated):

```bash
celery -A celery_app.celery worker --loglevel=info
```

- **Run Celery worker**:

```bash
celery -A celery_app.celery worker --loglevel=info
```

### API Overview

Core endpoints (see `API.md` for full details):

- `POST /api/v1/query` – main orchestration entrypoint
- `GET /api/v1/auth/google` – placeholder for OAuth initiation
- `POST /api/v1/sync/trigger` – enqueue background sync for a user
- `GET /api/v1/sync/status` – last sync timestamps per service

FastAPI automatically exposes OpenAPI at `/openapi.json` and Swagger UI at `/docs`.

### Sample Queries

Some example queries you can send to `/api/v1/query`:

- "What's on my calendar next week?"
- "Find emails from sarah@company.com about the budget"
- "Show me PDFs in Drive from last month"
- "Cancel my Turkish Airlines flight"
- "Prepare for tomorrow's client meeting with Acme Corp"

See `API.md` for a longer list with expected result shapes.

