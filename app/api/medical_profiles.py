
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.models.profile_access import ProfileAccess
from app.models.medical_profile import MedicalProfile

from app.schemas.medical_profile import (
    MedicalProfileUpdate,
    MedicalProfileResponse,
)

from app.core.security import get_current_user


router = APIRouter(
    prefix="/profiles",
    tags=["Медицинская карточка"],
)


def get_profile_access(
    profile_id: UUID,
    current_user: User,
    db: Session,
) -> ProfileAccess:
    access = db.scalar(
        select(ProfileAccess).where(
            ProfileAccess.profile_id == profile_id,
            ProfileAccess.user_id == current_user.id,
        )
    )

    if access is None:
        raise HTTPException(
            status_code=404,
            detail="Профиль не найден или у вас нет доступа",
        )

    return access


@router.get(
    "/{profile_id}/medical",
    response_model=MedicalProfileResponse,
)
def get_medical_profile(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    medical_profile = db.scalar(
        select(MedicalProfile).where(
            MedicalProfile.profile_id == profile_id
        )
    )

    if medical_profile is None:
        raise HTTPException(
            status_code=404,
            detail="Медицинская карточка не найдена",
        )

    return medical_profile


@router.patch(
    "/{profile_id}/medical",
    response_model=MedicalProfileResponse,
)
def update_medical_profile(
    profile_id: UUID,
    data: MedicalProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения медицинской карточки",
        )

    medical_profile = db.scalar(
        select(MedicalProfile).where(
            MedicalProfile.profile_id == profile_id
        )
    )

    if medical_profile is None:
        medical_profile = MedicalProfile(
            profile_id=profile_id
        )
        db.add(medical_profile)

    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(medical_profile, field, value)

    db.commit()
    db.refresh(medical_profile)

    return medical_profile
