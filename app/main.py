from fastapi import FastAPI

from .routers import query, auth, sync, users


def create_app() -> FastAPI:
    app = FastAPI(
        title="Agentic Google Workspace Orchestrator",
        version="0.1.0",
        description="Orchestrates natural language queries across Gmail, Google Calendar, and Google Drive.",
    )

    app.include_router(query.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(sync.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")

    return app


app = create_app()

