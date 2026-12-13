from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BmiMeasurementCreate(BaseModel):
    weight_kg: Decimal = Field(
        gt=0,
        le=500,
        decimal_places=2,
    )

    height_cm: Decimal = Field(
        gt=0,
        le=300,
        decimal_places=2,
    )

    measured_at: datetime

    @field_validator("measured_at")
    @classmethod
    def validate_measured_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Дата измерения должна содержать часовой пояс"
            )

        return value


class BmiMeasurementUpdate(BaseModel):
    weight_kg: Decimal | None = Field(
        default=None,
        gt=0,
        le=500,
        decimal_places=2,
    )

    height_cm: Decimal | None = Field(
        default=None,
        gt=0,
        le=300,
        decimal_places=2,
    )

    measured_at: datetime | None = None

    @field_validator("measured_at")
    @classmethod
    def validate_measured_at(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError(
                "Дата измерения должна содержать часовой пояс"
            )

        return value


class BmiMeasurementResponse(BaseModel):
    id: UUID
    profile_id: UUID

    weight_kg: Decimal
    height_cm: Decimal

    measured_at: datetime
    created_at: datetime

    bmi: Decimal
    category: str | None

    model_config = ConfigDict(from_attributes=True)