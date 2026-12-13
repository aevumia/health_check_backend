
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ExaminationStatus = Literal["planned", "completed", "overdue"]


class ExaminationCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    category: str = Field(min_length=2, max_length=100)
    scheduled_date: date

    status: ExaminationStatus = "planned"

    doctor: str | None = Field(default=None, max_length=255)
    clinic: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class ExaminationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    scheduled_date: date | None = None

    status: ExaminationStatus | None = None

    doctor: str | None = Field(default=None, max_length=255)
    clinic: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class ExaminationResponse(BaseModel):
    id: UUID
    profile_id: UUID

    title: str
    category: str
    scheduled_date: date
    status: str

    doctor: str | None
    clinic: str | None
    notes: str | None

    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
