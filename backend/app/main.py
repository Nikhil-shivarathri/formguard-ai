"""FastAPI application entrypoint for FormGuard AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import settings
from app.database import init_db
from app.services.ingestion import cleanup_expired_temp_files


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    cleanup_expired_temp_files()
    yield
    cleanup_expired_temp_files()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Intelligent pre-submission document and form analysis API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https://formguard[a-zA-Z0-9-]*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
