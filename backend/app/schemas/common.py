"""Shared UTC-aware datetime type for response schemas.

SQLite's CURRENT_TIMESTAMP stores naive UTC values; tag them as UTC so clients
(React/Streamlit) render local times correctly.
"""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


UTCDateTime = Annotated[datetime, AfterValidator(_as_utc)]
