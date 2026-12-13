
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


VaccinationStatus = Literal["planned", "completed", "overdue"]


class VaccinationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    disease: str | None = Field(default=None, max_length=255)

    vaccination_date: date
    status: VaccinationStatus = "planned"

    dose: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class VaccinationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    disease: str | None = Field(default=None, max_length=255)

    vaccination_date: date | None = None
    status: VaccinationStatus | None = None

    dose: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class VaccinationResponse(BaseModel):
    id: UUID
    profile_id: UUID

    name: str
    disease: str | None

    vaccination_date: date
    status: str

    dose: str | None
    notes: str | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
