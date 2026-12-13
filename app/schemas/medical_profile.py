from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MedicalProfileUpdate(BaseModel):
    blood_group: str | None = Field(default=None, max_length=10)
    rh_factor: str | None = Field(default=None, pattern=r"^[+-]$")

    allergies: str | None = Field(default=None, max_length=5000)
    chronic_conditions: str | None = Field(default=None, max_length=5000)
    medications: str | None = Field(default=None, max_length=5000)

    emergency_contact_name: str | None = Field(
        default=None,
        max_length=255,
    )
    emergency_contact_phone: str | None = Field(
        default=None,
        max_length=32,
    )

    additional_notes: str | None = Field(default=None, max_length=5000)

    model_config = ConfigDict(extra="forbid")


class MedicalProfileResponse(BaseModel):
    profile_id: UUID

    blood_group: str | None
    rh_factor: str | None

    allergies: str | None
    chronic_conditions: str | None
    medications: str | None

    emergency_contact_name: str | None
    emergency_contact_phone: str | None

    additional_notes: str | None

    model_config = ConfigDict(from_attributes=True)