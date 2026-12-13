
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class HealthMetricCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    unit: str = Field(min_length=1, max_length=50)


class HealthMetricUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=255,
    )
    unit: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )


class HealthMetricResponse(BaseModel):
    id: UUID
    profile_id: UUID
    name: str
    unit: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MetricResultCreate(BaseModel):
    value: Decimal = Field(
        max_digits=12,
        decimal_places=4,
    )

    reference_range: str | None = Field(
        default=None,
        max_length=100,
    )

    laboratory: str | None = Field(
        default=None,
        max_length=255,
    )

    measured_at: datetime

    notes: str | None = None

    @field_validator("measured_at")
    @classmethod
    def validate_measured_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Дата и время должны содержать часовой пояс"
            )
        return value


class MetricResultUpdate(BaseModel):
    value: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=4,
    )

    reference_range: str | None = Field(
        default=None,
        max_length=100,
    )

    laboratory: str | None = Field(
        default=None,
        max_length=255,
    )

    measured_at: datetime | None = None

    notes: str | None = None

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
                "Дата и время должны содержать часовой пояс"
            )
        return value


class MetricResultResponse(BaseModel):
    id: UUID
    metric_id: UUID

    value: Decimal
    reference_range: str | None
    laboratory: str | None

    measured_at: datetime
    notes: str | None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MetricHistoryResponse(BaseModel):
    metric: HealthMetricResponse
    results: list[MetricResultResponse]
