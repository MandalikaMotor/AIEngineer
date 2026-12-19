"""Konfigurasi aplikasi, dibaca dari environment variable / file .env."""
import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _int_env(nama: str, default: int) -> int:
    try:
        nilai = int(os.getenv(nama, default))
        return nilai if nilai > 0 else default
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    max_file_mb: int
    max_files: int
    gemini_timeout_s: int
    max_concurrency: int
    app_api_key: str
    allowed_origins: tuple

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    origins = tuple(
        o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
    ) or ("*",)
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip(),
        max_file_mb=_int_env("MAX_FILE_MB", 10),
        max_files=_int_env("MAX_FILES", 10),
        gemini_timeout_s=_int_env("GEMINI_TIMEOUT_SECONDS", 60),
        max_concurrency=_int_env("MAX_CONCURRENCY", 3),
        app_api_key=os.getenv("APP_API_KEY", "").strip(),
        allowed_origins=origins,
    )
