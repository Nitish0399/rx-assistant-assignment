### High-Level Architecture

- **FastAPI API layer**: Handles HTTP requests, input validation, and exposes `/api/v1` endpoints.
- **Intent Classifier**: Converts natural language into structured intents (services, entities, steps).
- **Query Planner**: Builds an execution DAG (plan) from intents, encoding parallel vs sequential steps.
- **Service Orchestrator**: Executes the plan across Gmail, GCal, and Drive agents with dependency-aware scheduling.
- **Agents (Gmail / GCal / Drive)**: Wrap Google APIs + pgvector-backed caches for search/execute/get_context.
- **Embedding Layer**: Generates vector embeddings for emails, events, and files using a pluggable provider.
- **Storage**:
  - PostgreSQL (pgvector) for embeddings + metadata
  - Redis for caching and Celery broker/backend
- **Background sync**: Celery workers periodically pull new data from Google, compute embeddings, and update caches.

### Scaling to 1M Users

- **Horizontal scaling**:
  - Multiple FastAPI instances behind a load balancer (e.g., NGINX / ALB).
  - Celery worker pool autoscaled by queue depth.

- **Data partitioning**:
  - Shard PostgreSQL by `user_id` (hash-based) across multiple DB clusters.
  - Co-locate metadata tables (`gmail_cache`, `gcal_cache`, `gdrive_cache`, `conversations`) within the same shard.

- **Caching**:
  - Redis cache for:
    - Intent classification results (by `(user_id, last N queries)` key).
    - Embeddings for raw texts before persisting to DB (1h TTL).
    - Conversation context (last 5 queries per user).
  - Target **cache hit rate** > 80% to keep average latency low.

- **Async processing**:
  - Long-running orchestration (2–5s) handled by:
    - Non-blocking I/O for Google/LLM APIs.
    - Offloading background sync to Celery (`sync_user_data` task).

- **Rate limiting**:
  - 100 queries / user / hour at API gateway.
  - Batching Google API calls in background sync.
  - Use exponential backoff + retries for 5xx and quota-related errors.

- **Multi-region**:
  - Separate deployments per region (US/EU/APAC).
  - Route based on user region; keep users and embeddings in the same region for latency.

### Database and Vector Design

- **Core tables**:
  - `users`: OAuth identity + tokens.
  - `conversations`: query, intent (JSON), response, timestamp.
  - `gmail_cache`, `gcal_cache`, `gdrive_cache`: pgvector-based caches for semantic search.
  - `sync_metadata`: last sync timestamp per service/user.

- **Vector indexes**:
  - `ivfflat` on `embedding vector_cosine_ops` for each cache table.
  - Use metadata filters (dates, sender, mime type) *before* vector search to minimize search space.

- **Embedding strategy**:
  - Emails: embed `(subject + body)` truncated at provider token limit.
  - Events: embed `"title + description"`.
  - Files: embed `"name + main content excerpt"`.
  - Apply optional temporal decay in scoring (e.g., recent > old) when ranking results.

### Orchestration Logic

- **Intent → Plan**:
  - Intent classifier outputs:
    - `services`: involved services.
    - `intent`: canonical name (e.g. `cancel_flight`).
    - `entities`: airline, attendee email, date ranges, etc.
    - `steps`: ordered list of high-level operations.
  - Planner wraps `steps` into `PlanStep` objects with:
    - `service`, `operation`, `params`, and `depends_on` (for DAG).

- **Parallel vs sequential**:
  - Steps without `depends_on` run in parallel (e.g., Gmail + GCal search).
  - Write operations (e.g., draft email, update event) depend on search/context steps.
  - Orchestrator performs a level-by-level execution respecting dependencies.

- **Fallback strategies**:
  - If a search step returns no results:
    - Log into `conversations.intent` metadata.
    - Adjust response: ask for clarification or broaden query (e.g., expand date range).
  - If some services fail (e.g., GCal down, Gmail ok):
    - Partial success is still returned; response narrates which steps failed.

### Response Synthesis

- **Inputs**:
  - Intent (structured).
  - Execution trace: results per step from all agents.
  - Conversation context (last few queries/responses).

- **Behavior**:
  - Construct a narrative summarizing:
    - What was found (emails/events/files).
    - What actions were taken (drafted email, updated event).
    - Any follow-up questions (e.g., ambiguous "John", multiple matching events).
  - A production system would use an LLM; the current implementation uses a deterministic, inspectable template.

### ER Diagram (Conceptual)

```mermaid
erDiagram
    users ||--o{ conversations : has
    users ||--o{ gmail_cache : has
    users ||--o{ gcal_cache : has
    users ||--o{ gdrive_cache : has
    users ||--o{ sync_metadata : has

    users {
      uuid id PK
      string email
      text google_access_token
      text google_refresh_token
    }

    conversations {
      uuid id PK
      uuid user_id FK
      text query
      jsonb intent
      text response
      timestamp created_at
    }

    gmail_cache {
      uuid id PK
      uuid user_id FK
      string email_id
      text subject
      text body_preview
      vector embedding
      timestamp received_at
    }

    gcal_cache {
      uuid id PK
      uuid user_id FK
      string event_id
      text title
      text description
      timestamp start_time
      timestamp end_time
      vector embedding
    }

    gdrive_cache {
      uuid id PK
      uuid user_id FK
      string file_id
      text name
      string mime_type
      timestamp modified_at
      vector embedding
    }

    sync_metadata {
      uuid id PK
      uuid user_id FK
      string service
      timestamp last_synced_at
    }
```

