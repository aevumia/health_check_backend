
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.examination import Examination
from app.models.profile_access import ProfileAccess
from app.models.user import User
from app.schemas.examination import (
    ExaminationCreate,
    ExaminationUpdate,
    ExaminationResponse,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Обследования"],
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


def get_examination_or_404(
    examination_id: UUID,
    profile_id: UUID,
    db: Session,
) -> Examination:
    examination = db.scalar(
        select(Examination).where(
            Examination.id == examination_id,
            Examination.profile_id == profile_id,
        )
    )

    if examination is None:
        raise HTTPException(
            status_code=404,
            detail="Обследование не найдено",
        )

    return examination


@router.post(
    "/{profile_id}/examinations",
    response_model=ExaminationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_examination(
    profile_id: UUID,
    data: ExaminationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для добавления обследования",
        )

    examination = Examination(
        profile_id=profile_id,
        **data.model_dump(),
    )

    if examination.status == "completed":
        examination.completed_at = datetime.now(timezone.utc)

    db.add(examination)
    db.commit()
    db.refresh(examination)

    return examination


@router.get(
    "/{profile_id}/examinations",
    response_model=list[ExaminationResponse],
)
def get_examinations(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    examinations = db.scalars(
        select(Examination)
        .where(Examination.profile_id == profile_id)
        .order_by(
            Examination.scheduled_date.asc(),
            Examination.created_at.desc(),
        )
    ).all()

    return examinations


@router.get(
    "/{profile_id}/examinations/{examination_id}",
    response_model=ExaminationResponse,
)
def get_examination(
    profile_id: UUID,
    examination_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    return get_examination_or_404(
        examination_id,
        profile_id,
        db,
    )


@router.patch(
    "/{profile_id}/examinations/{examination_id}",
    response_model=ExaminationResponse,
)
def update_examination(
    profile_id: UUID,
    examination_id: UUID,
    data: ExaminationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения обследования",
        )

    examination = get_examination_or_404(
        examination_id,
        profile_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)

    required_fields = (
        "title",
        "category",
        "scheduled_date",
        "status",
    )

    for field in required_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле '{field}' не может быть пустым",
            )

    for field, value in update_data.items():
        setattr(examination, field, value)

    if "status" in update_data:
        if examination.status == "completed":
            if examination.completed_at is None:
                examination.completed_at = datetime.now(timezone.utc)
        else:
            examination.completed_at = None

    db.commit()
    db.refresh(examination)

    return examination


@router.delete(
    "/{profile_id}/examinations/{examination_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_examination(
    profile_id: UUID,
    examination_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для удаления обследования",
        )

    examination = get_examination_or_404(
        examination_id,
        profile_id,
        db,
    )

    db.delete(examination)
    db.commit()

    return None
