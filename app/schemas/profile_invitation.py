
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ProfileInvitationCreate(BaseModel):
    invited_email: EmailStr
    role: str = Field(pattern=r"^(editor|viewer)$")
    expires_in_hours: int = Field(default=72, ge=1, le=168)


class ProfileInvitationAccept(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class ProfileInvitationResponse(BaseModel):
    id: UUID
    profile_id: UUID
    invited_email: str
    role: str
    created_by_user_id: UUID
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileInvitationCreatedResponse(ProfileInvitationResponse):
    token: str


class ProfileAccessResponse(BaseModel):
    id: UUID
    user_id: UUID
    profile_id: UUID
    role: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
