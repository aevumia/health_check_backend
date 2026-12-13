
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess
from app.models.medical_profile import MedicalProfile

from app.schemas.profile import (
    HealthProfileCreate,
    HealthProfileUpdate,
    HealthProfileResponse,
)

from app.core.security import get_current_user


router = APIRouter(
    prefix="/profiles",
    tags=["Медицинские профили"],
)


@router.post(
    "",
    response_model=HealthProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_profile(
    data: HealthProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if data.profile_type == "self":
        existing_profile = db.scalar(
            select(HealthProfile).where(
                HealthProfile.created_by_user_id == current_user.id,
                HealthProfile.profile_type == "self",
            )
        )

        if existing_profile:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Собственный медицинский профиль уже существует",
            )

    profile = HealthProfile(
        created_by_user_id=current_user.id,
        linked_user_id=None,
        full_name=data.full_name,
        phone=data.phone,
        birth_date=data.birth_date,
        gender=data.gender,
        relation_type=data.relation_type,
        profile_type=data.profile_type,
    )

    db.add(profile)
    db.flush()

    access = ProfileAccess(
        user_id=current_user.id,
        profile_id=profile.id,
        role="owner",
    )

    medical_profile = MedicalProfile(
        profile_id=profile.id,
    )

    db.add(access)
    db.add(medical_profile)

    db.commit()
    db.refresh(profile)

    return profile


@router.get(
    "",
    response_model=list[HealthProfileResponse],
)
def get_profiles(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profiles = db.scalars(
        select(HealthProfile)
        .join(
            ProfileAccess,
            ProfileAccess.profile_id == HealthProfile.id,
        )
        .where(
            ProfileAccess.user_id == current_user.id,
        )
        .order_by(HealthProfile.created_at.desc())
    ).all()

    return profiles


@router.get(
    "/{profile_id}",
    response_model=HealthProfileResponse,
)
def get_profile(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = db.scalar(
        select(HealthProfile)
        .join(
            ProfileAccess,
            ProfileAccess.profile_id == HealthProfile.id,
        )
        .where(
            HealthProfile.id == profile_id,
            ProfileAccess.user_id == current_user.id,
        )
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден или у вас нет доступа",
        )

    return profile


@router.patch(
    "/{profile_id}",
    response_model=HealthProfileResponse,
)
def update_profile(
    profile_id: UUID,
    data: HealthProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = db.scalar(
        select(ProfileAccess).where(
            ProfileAccess.profile_id == profile_id,
            ProfileAccess.user_id == current_user.id,
        )
    )

    if access is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден или у вас нет доступа",
        )

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для изменения профиля",
        )

    profile = db.get(HealthProfile, profile_id)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден",
        )

    update_data = data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нет данных для обновления",
        )

    for field, value in update_data.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return profile
