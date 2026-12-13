
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db

from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess
from app.models.user import User
from app.models.vaccination import Vaccination
from app.models.epidemic_risk_profile import EpidemicRiskProfile

from app.data.vaccination_calendar import (
    get_all_vaccination_schemes,
    get_all_epidemic_indications,
)

from app.services.vaccination_schedule_service import (
    build_vaccination_schedule,
)

from app.services.epidemic_indication_service import (
    evaluate_epidemic_indications,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Рекомендации по вакцинации"],
)


def get_profile_access(
    profile_id: UUID,
    current_user: User,
    db: Session,
) -> ProfileAccess:
    """Проверяет доступ пользователя к медицинскому профилю."""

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


@router.get("/{profile_id}/vaccination-recommendations")
def get_profile_vaccination_recommendations(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Возвращает рассчитанный календарь вакцинации
    для выбранного медицинского профиля.
    """

    get_profile_access(profile_id, current_user, db)

    profile = db.scalar(
        select(HealthProfile).where(
            HealthProfile.id == profile_id,
        )
    )

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Медицинский профиль не найден",
        )

    if profile.birth_date is None:
        raise HTTPException(
            status_code=422,
            detail="Для расчёта календаря необходимо указать дату рождения",
        )

    vaccinations = db.scalars(
        select(Vaccination)
        .where(Vaccination.profile_id == profile_id)
        .order_by(
            Vaccination.vaccination_date.asc(),
            Vaccination.created_at.desc(),
        )
    ).all()

    schemes = get_all_vaccination_schemes()

    recommendations = build_vaccination_schedule(
        profile=profile,
        vaccinations=vaccinations,
        schemes=schemes,
    )

    return {
        "profile_id": str(profile_id),
        "birth_date": profile.birth_date,
        "gender": profile.gender,
        "total": len(recommendations),
        "recommendations": recommendations,
    }


@router.get("/{profile_id}/epidemic-vaccination-indications")
def get_profile_epidemic_vaccination_indications(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Возвращает эпидемические показания с учётом
    анкеты факторов риска медицинского профиля.

    Все результаты требуют медицинской проверки.
    """

    # 1. Проверяем доступ.
    get_profile_access(profile_id, current_user, db)

    # 2. Получаем медицинский профиль.
    profile = db.scalar(
        select(HealthProfile).where(
            HealthProfile.id == profile_id,
        )
    )

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Медицинский профиль не найден",
        )

    # 3. Получаем анкету эпидемиологических рисков.
    risk_profile = db.scalar(
        select(EpidemicRiskProfile).where(
            EpidemicRiskProfile.profile_id == profile_id,
        )
    )

    # 4. Загружаем каталог показаний.
    indications = get_all_epidemic_indications()

    # 5. Персонализируем результаты.
    recommendations = evaluate_epidemic_indications(
        profile=profile,
        risk_profile=risk_profile,
        indications=indications,
    )

    # 6. Считаем количество по статусам.
    potential_total = sum(
        item["status"] == "potential"
        for item in recommendations
    )

    requires_review_total = sum(
        item["status"] == "requires_review"
        for item in recommendations
    )

    # 7. Возвращаем результат.
    return {
        "profile_id": str(profile_id),
        "birth_date": profile.birth_date,
        "gender": profile.gender,
        "total": len(recommendations),
        "potential_total": potential_total,
        "requires_review_total": requires_review_total,
        "risk_profile_completed": risk_profile is not None,
        "medical_review_required": True,
        "indications": recommendations,
    }
