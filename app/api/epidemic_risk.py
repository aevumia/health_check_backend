
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.security import get_current_user

from app.models.user import User
from app.models.profile_access import ProfileAccess
from app.models.epidemic_risk_profile import EpidemicRiskProfile

from app.schemas.epidemic_risk import (
    EpidemicRiskProfileCreate,
    EpidemicRiskProfileUpdate,
    EpidemicRiskProfileResponse,
)

from app.services.epidemic_risk_validation import (
    validate_epidemic_risk_answers,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Эпидемиологические факторы риска"],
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


def validate_answers_or_422(answers: dict) -> dict:
    """Проверяет анкету и преобразует ошибки в HTTP 422."""

    try:
        return validate_epidemic_risk_answers(answers)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


@router.get(
    "/{profile_id}/epidemic-risk",
    response_model=EpidemicRiskProfileResponse,
)
def get_epidemic_risk_profile(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    risk_profile = db.scalar(
        select(EpidemicRiskProfile).where(
            EpidemicRiskProfile.profile_id == profile_id
        )
    )

    if risk_profile is None:
        raise HTTPException(
            status_code=404,
            detail="Профиль эпидемиологических рисков не найден",
        )

    return risk_profile


@router.put(
    "/{profile_id}/epidemic-risk",
    response_model=EpidemicRiskProfileResponse,
)
def create_or_update_epidemic_risk_profile(
    profile_id: UUID,
    data: EpidemicRiskProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения профиля рисков",
        )

    # Проверяем ответы до изменения базы данных.
    validated_answers = validate_answers_or_422(data.answers)

    risk_profile = db.scalar(
        select(EpidemicRiskProfile).where(
            EpidemicRiskProfile.profile_id == profile_id
        )
    )

    if risk_profile is None:
        risk_profile = EpidemicRiskProfile(
            profile_id=profile_id,
            region=data.region,
            answers=validated_answers,
        )
        db.add(risk_profile)
    else:
        risk_profile.region = data.region
        risk_profile.answers = validated_answers

    db.commit()
    db.refresh(risk_profile)

    return risk_profile


@router.patch(
    "/{profile_id}/epidemic-risk",
    response_model=EpidemicRiskProfileResponse,
)
def update_epidemic_risk_profile(
    profile_id: UUID,
    data: EpidemicRiskProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения профиля рисков",
        )

    risk_profile = db.scalar(
        select(EpidemicRiskProfile).where(
            EpidemicRiskProfile.profile_id == profile_id
        )
    )

    if risk_profile is None:
        raise HTTPException(
            status_code=404,
            detail="Профиль эпидемиологических рисков не найден",
        )

    update_data = data.model_dump(exclude_unset=True)

    if "answers" in update_data:
        if update_data["answers"] is None:
            raise HTTPException(
                status_code=422,
                detail="Поле answers не может быть null",
            )

        update_data["answers"] = validate_answers_or_422(
            update_data["answers"]
        )

    for field, value in update_data.items():
        setattr(risk_profile, field, value)

    db.commit()
    db.refresh(risk_profile)

    return risk_profile
