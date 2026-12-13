
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.profile_access import ProfileAccess
from app.models.examination import Examination
from app.models.vaccination import Vaccination
from app.models.reminder import Reminder

from app.schemas.reminder import (
    ReminderCreate,
    ReminderUpdate,
    ReminderResponse,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Напоминания"],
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


def get_reminder_or_404(
    reminder_id: UUID,
    profile_id: UUID,
    db: Session,
) -> Reminder:
    reminder = db.scalar(
        select(Reminder).where(
            Reminder.id == reminder_id,
            Reminder.profile_id == profile_id,
        )
    )

    if reminder is None:
        raise HTTPException(
            status_code=404,
            detail="Напоминание не найдено",
        )

    return reminder


def validate_reminder_links(
    profile_id: UUID,
    examination_id: UUID | None,
    vaccination_id: UUID | None,
    db: Session,
) -> None:
    if examination_id is not None and vaccination_id is not None:
        raise HTTPException(
            status_code=422,
            detail="Нельзя одновременно привязать обследование и вакцинацию",
        )

    if examination_id is not None:
        examination = db.scalar(
            select(Examination).where(
                Examination.id == examination_id,
                Examination.profile_id == profile_id,
            )
        )

        if examination is None:
            raise HTTPException(
                status_code=404,
                detail="Обследование не найдено в указанном профиле",
            )

    if vaccination_id is not None:
        vaccination = db.scalar(
            select(Vaccination).where(
                Vaccination.id == vaccination_id,
                Vaccination.profile_id == profile_id,
            )
        )

        if vaccination is None:
            raise HTTPException(
                status_code=404,
                detail="Вакцинация не найдена в указанном профиле",
            )


@router.post(
    "/{profile_id}/reminders",
    response_model=ReminderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reminder(
    profile_id: UUID,
    data: ReminderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для создания напоминания",
        )

    validate_reminder_links(
        profile_id,
        data.examination_id,
        data.vaccination_id,
        db,
    )

    reminder = Reminder(
        profile_id=profile_id,
        **data.model_dump(),
    )

    db.add(reminder)
    db.commit()
    db.refresh(reminder)

    return reminder


@router.get(
    "/{profile_id}/reminders",
    response_model=list[ReminderResponse],
)
def get_reminders(
    profile_id: UUID,
    reminder_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(active|completed|cancelled)$",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    query = select(Reminder).where(
        Reminder.profile_id == profile_id
    )

    if reminder_status is not None:
        query = query.where(
            Reminder.status == reminder_status
        )

    query = query.order_by(
        Reminder.remind_at.asc(),
        Reminder.created_at.desc(),
    )

    return db.scalars(query).all()


@router.get(
    "/{profile_id}/reminders/{reminder_id}",
    response_model=ReminderResponse,
)
def get_reminder(
    profile_id: UUID,
    reminder_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    return get_reminder_or_404(
        reminder_id,
        profile_id,
        db,
    )


@router.patch(
    "/{profile_id}/reminders/{reminder_id}",
    response_model=ReminderResponse,
)
def update_reminder(
    profile_id: UUID,
    reminder_id: UUID,
    data: ReminderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения напоминания",
        )

    reminder = get_reminder_or_404(
        reminder_id,
        profile_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)

    for field in ("title", "remind_at", "status"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле '{field}' не может быть пустым",
            )

    examination_id = update_data.get(
        "examination_id",
        reminder.examination_id,
    )
    vaccination_id = update_data.get(
        "vaccination_id",
        reminder.vaccination_id,
    )

    validate_reminder_links(
        profile_id,
        examination_id,
        vaccination_id,
        db,
    )

    for field, value in update_data.items():
        setattr(reminder, field, value)

    db.commit()
    db.refresh(reminder)

    return reminder


@router.delete(
    "/{profile_id}/reminders/{reminder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_reminder(
    profile_id: UUID,
    reminder_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для удаления напоминания",
        )

    reminder = get_reminder_or_404(
        reminder_id,
        profile_id,
        db,
    )

    db.delete(reminder)
    db.commit()

    return None
