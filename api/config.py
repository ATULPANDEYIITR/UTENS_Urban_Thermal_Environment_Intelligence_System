"""Runtime settings for the UTENS API."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    api_key: str | None
    max_page_size: int = 100
    max_body_bytes: int = 65536

    @classmethod
    def from_env(cls) -> "Settings":
        try:
            max_page_size = int(os.getenv("UTENS_MAX_PAGE_SIZE", "100"))
            max_body_bytes = int(os.getenv("UTENS_MAX_BODY_BYTES", "65536"))
        except ValueError as exc:
            raise RuntimeError("UTENS_MAX_PAGE_SIZE and UTENS_MAX_BODY_BYTES must be integers") from exc
        if not 1 <= max_page_size <= 1000:
            raise RuntimeError("UTENS_MAX_PAGE_SIZE must be between 1 and 1000")
        if not 1024 <= max_body_bytes <= 1048576:
            raise RuntimeError("UTENS_MAX_BODY_BYTES must be between 1024 and 1048576")
        return cls(
            database_url=os.getenv("UTENS_DATABASE_URL", "sqlite:///./var/utens.db"),
            api_key=os.getenv("UTENS_API_KEY") or None,
            max_page_size=max_page_size,
            max_body_bytes=max_body_bytes,
        )
