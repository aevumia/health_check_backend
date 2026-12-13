
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.profile_access import ProfileAccess
from app.models.vaccination import Vaccination

from app.schemas.vaccination import (
    VaccinationCreate,
    VaccinationUpdate,
    VaccinationResponse,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Вакцинации"],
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


def get_vaccination_or_404(
    vaccination_id: UUID,
    profile_id: UUID,
    db: Session,
) -> Vaccination:
    vaccination = db.scalar(
        select(Vaccination).where(
            Vaccination.id == vaccination_id,
            Vaccination.profile_id == profile_id,
        )
    )

    if vaccination is None:
        raise HTTPException(
            status_code=404,
            detail="Запись о вакцинации не найдена",
        )

    return vaccination


@router.post(
    "/{profile_id}/vaccinations",
    response_model=VaccinationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_vaccination(
    profile_id: UUID,
    data: VaccinationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для добавления вакцинации",
        )

    vaccination = Vaccination(
        profile_id=profile_id,
        **data.model_dump(),
    )

    db.add(vaccination)
    db.commit()
    db.refresh(vaccination)

    return vaccination


@router.get(
    "/{profile_id}/vaccinations",
    response_model=list[VaccinationResponse],
)
def get_vaccinations(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    vaccinations = db.scalars(
        select(Vaccination)
        .where(Vaccination.profile_id == profile_id)
        .order_by(
            Vaccination.vaccination_date.asc(),
            Vaccination.created_at.desc(),
        )
    ).all()

    return vaccinations


@router.get(
    "/{profile_id}/vaccinations/{vaccination_id}",
    response_model=VaccinationResponse,
)
def get_vaccination(
    profile_id: UUID,
    vaccination_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    return get_vaccination_or_404(
        vaccination_id,
        profile_id,
        db,
    )


@router.patch(
    "/{profile_id}/vaccinations/{vaccination_id}",
    response_model=VaccinationResponse,
)
def update_vaccination(
    profile_id: UUID,
    vaccination_id: UUID,
    data: VaccinationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения вакцинации",
        )

    vaccination = get_vaccination_or_404(
        vaccination_id,
        profile_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)

    required_fields = (
        "name",
        "vaccination_date",
        "status",
    )

    for field in required_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле '{field}' не может быть пустым",
            )

    for field, value in update_data.items():
        setattr(vaccination, field, value)

    db.commit()
    db.refresh(vaccination)

    return vaccination


@router.delete(
    "/{profile_id}/vaccinations/{vaccination_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_vaccination(
    profile_id: UUID,
    vaccination_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для удаления вакцинации",
        )

    vaccination = get_vaccination_or_404(
        vaccination_id,
        profile_id,
        db,
    )

    db.delete(vaccination)
    db.commit()

    return None
