from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CanonicalEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: Literal["observation", "condition", "diagnostic-report", "follow-up"]
    effective_at: datetime = Field(default_factory=utc_now)
    source: str = Field(default="manual-demo", min_length=2, max_length=80)
    code: str = Field(min_length=2, max_length=80)
    value: float | int | str | bool
    unit: str | None = Field(default=None, max_length=30)
    note: str | None = Field(default=None, max_length=300)

    @field_validator("effective_at")
    @classmethod
    def normalise_effective_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class FhirResourceIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    resourceType: str
    id: str | None = None
    subject: dict[str, Any] | None = None
    effectiveDateTime: datetime | None = None
    issued: datetime | None = None
    code: dict[str, Any] | None = None
    valueQuantity: dict[str, Any] | None = None
    valueInteger: int | None = None
    valueString: str | None = None
    valueBoolean: bool | None = None
    conclusion: str | None = None
    status: str | None = None


class WhatIfIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    changes: dict[str, float | int]

    @field_validator("changes")
    @classmethod
    def limit_changes(cls, value: dict[str, float | int]) -> dict[str, float | int]:
        if not value or len(value) > 5:
            raise ValueError("Provide between one and five feature changes")
        return value


class ResetRequest(BaseModel):
    confirmation: Literal["RESET DEMO"]
