### Public API

All endpoints are prefixed with `/api/v1`.

FastAPI automatically exposes:

- OpenAPI JSON at `/openapi.json`
- Swagger UI at `/docs`

### POST `/api/v1/query`

**Description**: Main orchestration endpoint. Takes a natural language query and returns a synthesized response plus a machine-readable trace of actions taken.

- **Request body**:

```json
{
  "query": "Cancel my Turkish Airlines flight",
  "conversation_id": "b8f1a2ce-5b83-4b4a-97c7-1b3d6f29e001"
}
```

- **Response body (shape)**:

```json
{
  "response": "Intent: cancel_flight\nEntities: {}\nActions:\n- step_0: ...",
  "actions_taken": {
    "step_0": { "summary": "Gmail search with filters {}" },
    "step_1": { "summary": "GCal search with filters {}" },
    "step_2": { "summary": "Gmail execute draft_cancellation_email with {...}" }
  },
  "intent": {
    "services": ["gmail", "gcal"],
    "intent": "cancel_flight",
    "entities": {},
    "steps": [
      "search_gmail_for_booking",
      "find_calendar_event",
      "draft_cancellation_email"
    ]
  }
}
```

### GET `/api/v1/auth/google`

**Description**: Placeholder endpoint for Google OAuth2 initiation. Returns the authorization URL that a frontend would redirect to.

- **Response**:

```json
{
  "auth_url": "https://accounts.google.com/o/oauth2/v2/auth"
}
```

### POST `/api/v1/sync/trigger`

**Description**: Enqueue a background sync of Gmail / GCal / Drive for a given user.

- **Query/body parameter**:

```json
{
  "user_id": "1a2b3c4d-0000-1111-2222-333344445555"
}
```

- **Response**:

```json
{
  "status": "queued",
  "task_id": "celery-task-id-here"
}
```

### GET `/api/v1/sync/status`

**Description**: Get last sync timestamps per service for a given user.

- **Query parameters**:
  - `user_id` (UUID, required)

- **Response** (example):

```json
{
  "gmail": "2026-03-10T10:15:00Z",
  "gcal": "2026-03-10T10:10:00Z",
  "gdrive": "2026-03-10T10:05:00Z"
}
```

### Sample Queries and Expected Shapes

These example inputs can be sent to `POST /api/v1/query`. The exact natural language response will depend on the synthesizer, but `intent` and `steps` should match.

1. **"What's on my calendar next week?"**
   - **Expected intent**: `calendar_query`
   - **Services**: `["gcal"]`
   - **Steps**: `["search_calendar_events"]`

2. **"Find emails from sarah@company.com about the budget"**
   - **Expected intent**: `email_query`
   - **Services**: `["gmail"]`
   - **Steps**: `["search_gmail_emails"]`

3. **"Show me PDFs in Drive from last month"**
   - **Expected intent**: `drive_query`
   - **Services**: `["drive"]`
   - **Steps**: `["search_drive_files"]`

4. **"Cancel my Turkish Airlines flight"**
   - **Expected intent**: `cancel_flight`
   - **Services**: `["gmail", "gcal"]`
   - **Steps**:
     - `search_gmail_for_booking`
     - `find_calendar_event`
     - `draft_cancellation_email`

5. **"Prepare for tomorrow's meeting with Acme Corp"**
   - **Expected intent**: `prepare_meeting`
   - **Services**: `["gcal", "gmail", "drive"]`
   - **Steps**:
     - `search_gcal_for_meeting`
     - `search_gmail_for_client_emails`
     - `search_drive_for_meeting_docs`

6. **"What's on my calendar next week where john@company.com is invited?"**
   - **Expected intent**: `calendar_query`
   - **Services**: `["gcal"]`
   - **Steps**: `["search_calendar_events"]`

7. **"Find events next week that conflict with my out-of-office doc"**
   - **Expected intent**: multi-service calendar + drive query (would be captured as a richer intent in a full LLM-backed classifier)

8. **"Move the meeting with John"** (hard case)
   - **Expected behavior**: classifier flags ambiguity; planner may produce a plan that first enumerates candidate meetings, then asks for clarification in the synthesized response.

9. **"That email about the proposal"** (requires conversation context)
   - **Expected behavior**: relies on last 5 queries in Redis-backed context; with no context, response should ask for more detail.

10. **"Next Tuesday"**
    - **Expected behavior**: resolves temporal phrase relative to the user's timezone and uses as a filter in `search_calendar_events`.

### Postman / Client Usage

- Import the OpenAPI spec from `http://localhost:8000/openapi.json` into Postman to generate a full collection automatically.
- Alternatively, create requests manually using the examples above.

