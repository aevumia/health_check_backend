
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.examination import Examination
from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess
from app.models.user import User
from app.services.age_recommendation_service import get_age_recommendations


router = APIRouter(
    prefix="/profiles",
    tags=["Возрастные рекомендации"],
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


@router.get("/{profile_id}/age-recommendations")
def get_profile_age_recommendations(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Возвращает рекомендации по возрасту для медицинского профиля."""

    # Сначала проверяем права доступа.
    get_profile_access(profile_id, current_user, db)

    # Получаем медицинский профиль.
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

    # Загружаем существующие обследования профиля.
    examinations = db.scalars(
        select(Examination)
        .where(Examination.profile_id == profile_id)
        .order_by(
            Examination.scheduled_date.asc(),
            Examination.created_at.desc(),
        )
    ).all()

    # Формируем возрастные рекомендации.
    return get_age_recommendations(
        profile=profile,
        examinations=examinations,
    )
