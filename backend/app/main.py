"""FastAPI application — AI Operations Control Room."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.config import settings
from backend.app.observability import flush_langfuse, init_langfuse
from backend.app.database import create_db_and_tables

# Sync Langfuse credentials from settings into os.environ so that any downstream
# `from langfuse.openai import OpenAI` or `from langfuse import observe` picks
# up correct env vars. Idempotent.
init_langfuse()
from backend.app.middleware.audit import AuditMiddleware
from backend.app.jobs.scheduler import scheduler
from backend.app.jobs.tasks import generate_telemetry, run_scheduled_eval

from backend.app.routers import auth, services, metrics, evaluations, incidents, governance


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    create_db_and_tables()

    # Seed if empty
    from sqlmodel import Session, select
    from backend.app.database import engine
    from backend.app.models.user import User

    with Session(engine) as session:
        if not session.exec(select(User)).first():
            from backend.seed_data import seed
            seed()

    # Register background jobs
    scheduler.add_job(
        generate_telemetry,
        "interval",
        seconds=settings.TELEMETRY_INTERVAL_SECONDS,
        id="telemetry",
        replace_existing=True,
    )
    scheduler.add_job(
        run_scheduled_eval,
        "interval",
        hours=settings.EVAL_INTERVAL_HOURS,
        id="scheduled_eval",
        replace_existing=True,
    )
    scheduler.start()

    yield

    # Shutdown: wait for in-flight background jobs to finish emitting spans
    # before flushing Langfuse, otherwise late spans get dropped in the race
    # between scheduler teardown and OTel batch drain.
    scheduler.shutdown(wait=True)
    flush_langfuse()


app = FastAPI(
    title="AI Operations Control Room",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5790", "http://127.0.0.1:5790"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom audit middleware (C2)
app.add_middleware(AuditMiddleware)

# Routers
app.include_router(auth.router)
app.include_router(services.router)
app.include_router(metrics.router)
app.include_router(evaluations.router)
app.include_router(incidents.router)
app.include_router(governance.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "status_code": 500},
    )
