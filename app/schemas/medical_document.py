from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MedicalDocumentResponse(BaseModel):
    id: UUID
    profile_id: UUID

    title: str
    category: str

    mime_type: str | None
    file_size: int | None

    document_date: date | None
    notes: str | None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)