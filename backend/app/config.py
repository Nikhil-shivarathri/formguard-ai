"""Application configuration loaded exclusively on the backend."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # project root
BACKEND_DIR = Path(__file__).resolve().parent.parent

# Load root .env then backend/.env (never load frontend .env)
load_dotenv(BASE_DIR / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)


def _resolve_database_url() -> str:
    default_sqlite = f"sqlite:///{(BACKEND_DIR / 'formguard.db').as_posix()}"
    raw = os.getenv("DATABASE_URL", default_sqlite).strip()

    # Clean common accidental copy-paste wrappers from cloud dashboards
    if raw.startswith("DATABASE_URL="):
        raw = raw[len("DATABASE_URL="):].strip()
    if raw.startswith("psql "):
        raw = raw[len("psql "):].strip()
    raw = raw.strip("'\"").strip()

    if not raw:
        raw = default_sqlite

    if raw.startswith("sqlite:///./"):
        rel = raw[len("sqlite:///./"):]
        abs_path = (BASE_DIR / rel).resolve()
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        resolved = f"sqlite:///{abs_path.as_posix()}"
    elif raw.startswith("postgres://"):
        resolved = "postgresql+psycopg://" + raw[len("postgres://"):]
    elif raw.startswith("postgresql://"):
        resolved = "postgresql+psycopg://" + raw[len("postgresql://"):]
    else:
        resolved = raw

    try:
        parsed = make_url(resolved)
        if not parsed.drivername:
            raise ValueError("Missing SQLAlchemy driver/scheme")
        return resolved
    except Exception as exc:
        scheme = resolved.split("://", 1)[0] if "://" in resolved else "<no-scheme>"
        print(
            f"[FormGuard Config Warning] Invalid DATABASE_URL (scheme={scheme!r}, len={len(resolved)}, err={type(exc).__name__}). "
            "Falling back to local SQLite. Check DATABASE_URL in environment settings.",
            file=sys.stderr,
        )
        return default_sqlite


class Settings:
    """Centralized backend configuration."""

    APP_NAME: str = "FormGuard AI API"
    APP_VERSION: str = "1.0.0"

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    GEMINI_TIMEOUT_SECONDS: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30.0"))
    GEMINI_MAX_RETRIES: int = int(os.getenv("GEMINI_MAX_RETRIES", "2"))

    DATABASE_URL: str = _resolve_database_url()

    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "20"))
    MAX_FILE_SIZE_BYTES: int = MAX_FILE_SIZE_MB * 1024 * 1024
    TEMP_RETENTION_SECONDS: int = int(os.getenv("TEMP_RETENTION_SECONDS", "1800"))
    TEMP_STORAGE_DIR: Path = Path(
        os.getenv(
            "TEMP_STORAGE_DIR",
            (Path(tempfile.gettempdir()) / "formguard_tmp_uploads").as_posix(),
        )
    )

    TESSERACT_CMD: str = os.getenv("TESSERACT_CMD", "").strip()

    CORS_ORIGINS: list[str] = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
settings.TEMP_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
