"""BuildIQ configuration settings loaded from environment variables with safe defaults."""

from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass, field


BASE_DIR = Path(__file__).resolve().parent.parent  # c:\project\buildiq1\backend
RUNTIME_DIR = Path("/tmp/buildiq") if os.getenv("VERCEL") == "1" else BASE_DIR


def _resolve_path(env_key: str, default_rel: str) -> Path:
    raw = os.getenv(env_key)
    if raw:
        p = Path(raw)
        return p if p.is_absolute() else (BASE_DIR.parent / p).resolve()
    return (RUNTIME_DIR / default_rel).resolve()


@dataclass(frozen=True)
class Settings:
    env: str = os.getenv("BUILDIQ_ENV", "development")
    secret_key: str = os.getenv("BUILDIQ_SECRET_KEY", "dev-local-only-buildiq-key")
    database_url: str = os.getenv(
        "BUILDIQ_DATABASE_URL",
        f"sqlite:///{(RUNTIME_DIR / 'data' / 'buildiq.db').as_posix()}",
    )
    upload_dir: Path = field(default_factory=lambda: _resolve_path("BUILDIQ_UPLOAD_DIR", "uploads"))
    report_dir: Path = field(default_factory=lambda: _resolve_path("BUILDIQ_REPORT_DIR", "reports"))
    backup_dir: Path = field(default_factory=lambda: _resolve_path("BUILDIQ_BACKUP_DIR", "backups"))
    data_dir: Path = field(default_factory=lambda: (RUNTIME_DIR / "data").resolve())
    max_upload_mb: int = int(os.getenv("BUILDIQ_MAX_UPLOAD_MB", "25"))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "BUILDIQ_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if o.strip()
        ]
    )
    default_currency: str = os.getenv("BUILDIQ_DEFAULT_CURRENCY", "INR")
    currency_symbol: str = os.getenv("BUILDIQ_CURRENCY_SYMBOL", "₹")
    seed_demo: bool = os.getenv("BUILDIQ_SEED_DEMO", "true").lower() in ("1", "true", "yes")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()

for d in (settings.data_dir, settings.upload_dir, settings.report_dir, settings.backup_dir):
    d.mkdir(parents=True, exist_ok=True)
