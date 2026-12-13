from uuid import UUID
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EpidemicRiskProfileBase(BaseModel):
    region: str | None = Field(
        default=None,
        max_length=255,
        description="Регион проживания",
    )

    answers: dict[str, Any] = Field(
        default_factory=dict,
        description="Ответы на вопросы об эпидемиологических факторах риска",
    )


class EpidemicRiskProfileCreate(EpidemicRiskProfileBase):
    pass


class EpidemicRiskProfileUpdate(BaseModel):
    region: str | None = Field(
        default=None,
        max_length=255,
    )

    answers: dict[str, Any] | None = None


class EpidemicRiskProfileResponse(EpidemicRiskProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    profile_id: UUID
    created_at: datetime
    updated_at: datetime
