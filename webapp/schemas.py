"""Request/response models for the OpenJyotish web API (Pydantic v1)."""

from datetime import datetime
import re
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, validator

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$")

YEAR_MIN = 1800
YEAR_MAX = 2399


class ChartRequest(BaseModel):
    """Birth details for a Vedic chart calculation.

    Either provide ``place`` (resolved through the bundled city atlas) or
    both ``latitude`` and ``longitude`` plus a ``timezone``.
    """

    name: str = Field("", max_length=80, description="Optional display name")
    date: str = Field(..., description="Birth date, YYYY-MM-DD (1800-01-01 to 2399-12-31)")
    time: str = Field(..., description="Local birth time, 24-hour HH:MM or HH:MM:SS")
    place: Optional[str] = Field(
        None,
        max_length=120,
        description="Birth place name; resolved with the built-in city atlas",
    )
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    timezone: Optional[str] = Field(
        None,
        max_length=64,
        description="IANA name (Asia/Kolkata) or UTC offset (+05:30). Required with latitude/longitude.",
    )
    ayanamsa: str = Field("lahiri", max_length=40)
    nodes: str = Field("mean", description="Lunar node mode: 'mean' or 'true'")

    class Config:
        extra = "forbid"
        schema_extra = {
            "example": {
                "name": "Example",
                "date": "1970-04-04",
                "time": "23:18:20",
                "place": "Chennai",
                "ayanamsa": "lahiri",
                "nodes": "mean",
            }
        }

    @validator("date")
    def _validate_date(cls, value: str) -> str:
        if not DATE_RE.match(value):
            raise ValueError("date must be in YYYY-MM-DD format")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise ValueError("date is not a valid calendar date") from None
        if not (YEAR_MIN <= parsed.year <= YEAR_MAX):
            raise ValueError(f"date year must be between {YEAR_MIN} and {YEAR_MAX}")
        return value

    @validator("time")
    def _validate_time(cls, value: str) -> str:
        if not TIME_RE.match(value):
            raise ValueError("time must be in 24-hour HH:MM or HH:MM:SS format")
        return value

    @validator("place")
    def _validate_place(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @validator("ayanamsa")
    def _normalise_ayanamsa(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("ayanamsa must not be empty")
        return cleaned

    @validator("nodes")
    def _validate_nodes(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ("mean", "true"):
            raise ValueError("nodes must be 'mean' or 'true'")
        return cleaned


class ChatProfile(BaseModel):
    """Optional birth details supplied with a chat message."""

    name: str = Field("", max_length=80)
    date: Optional[str] = Field(None, description="Birth date, YYYY-MM-DD")
    time: Optional[str] = Field(None, description="Birth time, 24-hour HH:MM[:SS]")
    place: Optional[str] = Field(None, max_length=120)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    timezone: Optional[str] = Field(None, max_length=64)
    ayanamsa: str = Field("lahiri", max_length=40)
    nodes: str = Field("mean", max_length=10)

    class Config:
        extra = "forbid"

    @validator("date")
    def _validate_optional_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not DATE_RE.match(value):
            raise ValueError("date must be in YYYY-MM-DD format")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise ValueError("date is not a valid calendar date") from None
        if not (YEAR_MIN <= parsed.year <= YEAR_MAX):
            raise ValueError(f"date year must be between {YEAR_MIN} and {YEAR_MAX}")
        return value

    @validator("time")
    def _validate_optional_time(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not TIME_RE.match(value):
            raise ValueError("time must be in 24-hour HH:MM or HH:MM:SS format")
        return value

    @validator("place")
    def _clean_optional_place(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @validator("timezone")
    def _clean_optional_timezone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @validator("ayanamsa")
    def _normalise_chat_ayanamsa(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("ayanamsa must not be empty")
        return cleaned

    @validator("nodes")
    def _validate_chat_nodes(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ("mean", "true"):
            raise ValueError("nodes must be 'mean' or 'true'")
        return cleaned


class ChatRequest(BaseModel):
    """A single validated chat turn."""

    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = Field(None, max_length=64)
    lang: str = Field("en", max_length=8)
    birth: Optional[ChatProfile] = None
    compare_with: Optional[ChatProfile] = None
    remember_details: bool = False
    regenerate: bool = False

    class Config:
        extra = "forbid"

    @validator("message")
    def _clean_message(cls, value: str) -> str:
        cleaned = value.replace("\x00", "").strip()
        if not cleaned:
            raise ValueError("message must not be empty")
        return cleaned

    @validator("lang")
    def _validate_lang(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ("en", "hi"):
            raise ValueError("lang must be 'en' or 'hi'")
        return cleaned

    @validator("conversation_id")
    def _validate_conversation_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not re.match(r"^[A-Za-z0-9-]{8,64}$", cleaned):
            raise ValueError("invalid conversation id")
        return cleaned


class ConversationRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)

    class Config:
        extra = "forbid"

    @validator("title")
    def _clean_title(cls, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value).strip()
        if not cleaned:
            raise ValueError("title must not be empty")
        return cleaned


class PlacesResponse(BaseModel):
    results: list


class OptionsResponse(BaseModel):
    ayanamsas: list
    default_ayanamsa: str
    nodes: list
    default_nodes: str
    year_range: list
    ephemeris_files: bool
    defaults: Dict[str, Any]
