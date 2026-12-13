
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ReminderStatus = Literal["active", "completed", "cancelled"]


class ReminderCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = None

    remind_at: datetime

    status: ReminderStatus = "active"

    examination_id: UUID | None = None
    vaccination_id: UUID | None = None

    recurrence_rule: str | None = Field(
        default=None,
        max_length=255,
    )

    @field_validator("remind_at")
    @classmethod
    def validate_remind_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Дата и время должны содержать часовой пояс"
            )
        return value


class ReminderUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=2,
        max_length=255,
    )
    description: str | None = None

    remind_at: datetime | None = None

    status: ReminderStatus | None = None

    examination_id: UUID | None = None
    vaccination_id: UUID | None = None

    recurrence_rule: str | None = Field(
        default=None,
        max_length=255,
    )

    @field_validator("remind_at")
    @classmethod
    def validate_remind_at(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError(
                "Дата и время должны содержать часовой пояс"
            )
        return value


class ReminderResponse(BaseModel):
    id: UUID
    profile_id: UUID

    examination_id: UUID | None
    vaccination_id: UUID | None

    title: str
    description: str | None

    remind_at: datetime
    status: str
    recurrence_rule: str | None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
