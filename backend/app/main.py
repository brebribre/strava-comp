from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.api.router import api_router
from app.config import get_settings
from app.infra.db import run_migrations
from app.infra.logging import setup_logging
from app.infra.scheduler import start_scheduler

settings = get_settings()
setup_logging(settings.log_level)

TAGS_METADATA = [
    {"name": "system", "description": "Service and database health."},
    {"name": "auth", "description": "Strava OAuth login and session handling."},
    {"name": "groups", "description": "Create, join and inspect athlete groups."},
    {"name": "activities", "description": "Syncing activities from Strava."},
    {"name": "recap", "description": "Personal per-sport growth recap."},
    {"name": "strava", "description": "Strava webhook subscription endpoints."},
    {"name": "telegram", "description": "Telegram bot updates."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    scheduler = start_scheduler() if settings.scheduler_enabled else None
    yield
    if scheduler is not None:
        scheduler.cancel()


app = FastAPI(
    title="Strava Group Tracker",
    description=(
        "Backend API for tracking and comparing Strava activity across groups of athletes.\n\n"
        "Interactive docs: **/docs** (Swagger UI) · **/redoc** (ReDoc) · **/openapi.json** (raw schema)."
    ),
    version="0.1.0",
    openapi_tags=TAGS_METADATA,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    swagger_ui_parameters={"persistAuthorization": True, "displayRequestDuration": True},
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")
