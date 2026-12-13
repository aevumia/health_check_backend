
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HealthProfileCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    birth_date: date | None = None
    gender: str | None = Field(default=None, max_length=30)
    relation_type: str | None = Field(default=None, max_length=50)
    profile_type: Literal["self", "dependent"]


class HealthProfileUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=255,
    )
    phone: str | None = Field(default=None, max_length=32)
    birth_date: date | None = None
    gender: str | None = Field(default=None, max_length=30)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Имя не может быть пустым")
        return value

    model_config = ConfigDict(extra="forbid")


class HealthProfileResponse(BaseModel):
    id: UUID
    full_name: str
    phone: str | None
    birth_date: date | None
    gender: str | None
    relation_type: str | None
    profile_type: str
    linked_user_id: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
