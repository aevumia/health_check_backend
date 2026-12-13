
import uuid
from datetime import date, datetime
from sqlalchemy import Index, text

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class HealthProfile(Base):
    __tablename__ = "health_profiles"

    __table_args__ = (
        CheckConstraint(
            "profile_type IN ('self', 'dependent')",
            name="check_health_profile_type",
        ),
        Index(
            "uq_health_profiles_one_self_per_creator",
            "created_by_user_id",
            unique=True,
            postgresql_where=text("profile_type = 'self'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    linked_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    phone: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    birth_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    gender: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    relation_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    profile_type: Mapped[str] = mapped_column(
        String(20),
        default="self",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    created_by = relationship(
        "User",
        foreign_keys=[created_by_user_id],
        back_populates="created_profiles",
    )

    linked_user = relationship(
        "User",
        foreign_keys=[linked_user_id],
    )

    profile_accesses = relationship(
        "ProfileAccess",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    medical_data = relationship(
        "MedicalProfile",
        back_populates="profile",
        uselist=False,
        cascade="all, delete-orphan",
    )


    examinations = relationship(
        "Examination",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    vaccinations = relationship(
        "Vaccination",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    health_metrics = relationship(
        "HealthMetric",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    bmi_measurements = relationship(
        "BmiMeasurement",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    documents = relationship(
        "MedicalDocument",
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    reminders = relationship(
        "Reminder",
        back_populates="profile",
        cascade="all, delete-orphan",
    )
    
    epidemic_risk = relationship(
        "EpidemicRiskProfile",
        back_populates="profile",
        uselist=False,
        cascade="all, delete-orphan",
    )

