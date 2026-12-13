
import uuid

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class MedicalProfile(Base):
    __tablename__ = "medical_profiles"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("health_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )

    blood_group: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    rh_factor: Mapped[str | None] = mapped_column(
        String(5),
        nullable=True,
    )

    allergies: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    chronic_conditions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    medications: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    emergency_contact_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    emergency_contact_phone: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    additional_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    profile = relationship(
        "HealthProfile",
        back_populates="medical_data",
    )
