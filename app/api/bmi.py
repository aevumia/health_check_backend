from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db

from app.models.bmi_measurement import BmiMeasurement
from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess

from app.schemas.bmi import (
    BmiMeasurementCreate,
    BmiMeasurementUpdate,
    BmiMeasurementResponse,
)


router = APIRouter(
    prefix="/profiles/{profile_id}/bmi",
    tags=["BMI"],
)


def get_profile_access(
    profile_id: UUID,
    current_user,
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден",
        )

    return access


def check_edit_permission(access: ProfileAccess):
    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для изменения данных",
        )


def calculate_age(
    birth_date: date | None,
    measured_at,
) -> int | None:
    if birth_date is None:
        return None

    measurement_date = measured_at.date()

    age = measurement_date.year - birth_date.year

    if (
        measurement_date.month,
        measurement_date.day,
    ) < (
        birth_date.month,
        birth_date.day,
    ):
        age -= 1

    return age


def calculate_bmi(
    weight_kg: Decimal,
    height_cm: Decimal,
) -> Decimal:
    height_m = height_cm / Decimal("100")

    bmi = weight_kg / (height_m * height_m)

    return bmi.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def get_bmi_category(
    bmi: Decimal,
    age: int | None,
) -> str | None:
    # Для детей и подростков взрослые категории не применяются.
    # Если возраст неизвестен, классификацию тоже не определяем.
    if age is None or age < 18:
        return None

    if bmi < Decimal("18.5"):
        return "underweight"

    if bmi < Decimal("25"):
        return "normal"

    if bmi < Decimal("30"):
        return "overweight"

    if bmi < Decimal("35"):
        return "obesity_class_1"

    if bmi < Decimal("40"):
        return "obesity_class_2"

    return "obesity_class_3"


def serialize_measurement(
    measurement: BmiMeasurement,
    profile: HealthProfile,
) -> BmiMeasurementResponse:
    bmi = calculate_bmi(
        measurement.weight_kg,
        measurement.height_cm,
    )

    age = calculate_age(
        profile.birth_date,
        measurement.measured_at,
    )

    category = get_bmi_category(bmi, age)

    return BmiMeasurementResponse(
        id=measurement.id,
        profile_id=measurement.profile_id,
        weight_kg=measurement.weight_kg,
        height_cm=measurement.height_cm,
        measured_at=measurement.measured_at,
        created_at=measurement.created_at,
        bmi=bmi,
        category=category,
    )


def get_measurement_or_404(
    measurement_id: UUID,
    profile_id: UUID,
    db: Session,
) -> BmiMeasurement:
    measurement = db.scalar(
        select(BmiMeasurement).where(
            BmiMeasurement.id == measurement_id,
            BmiMeasurement.profile_id == profile_id,
        )
    )

    if measurement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Измерение не найдено",
        )

    return measurement


def get_profile_or_404(
    profile_id: UUID,
    db: Session,
) -> HealthProfile:
    profile = db.get(HealthProfile, profile_id)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден",
        )

    return profile


# --------------------------------------------------
# GET: история измерений
# --------------------------------------------------

@router.get(
    "",
    response_model=list[BmiMeasurementResponse],
)
def get_bmi_history(
    profile_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    profile = get_profile_or_404(profile_id, db)

    measurements = db.scalars(
        select(BmiMeasurement)
        .where(BmiMeasurement.profile_id == profile_id)
        .order_by(BmiMeasurement.measured_at.asc())
        .offset(offset)
        .limit(limit)
    ).all()

    return [
        serialize_measurement(item, profile)
        for item in measurements
    ]


# --------------------------------------------------
# GET: одно измерение
# --------------------------------------------------

@router.get(
    "/{measurement_id}",
    response_model=BmiMeasurementResponse,
)
def get_bmi_measurement(
    profile_id: UUID,
    measurement_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    profile = get_profile_or_404(profile_id, db)

    measurement = get_measurement_or_404(
        measurement_id,
        profile_id,
        db,
    )

    return serialize_measurement(measurement, profile)


# --------------------------------------------------
# POST: создать измерение
# --------------------------------------------------

@router.post(
    "",
    response_model=BmiMeasurementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_bmi_measurement(
    profile_id: UUID,
    data: BmiMeasurementCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    access = get_profile_access(
        profile_id,
        current_user,
        db,
    )

    check_edit_permission(access)

    profile = get_profile_or_404(profile_id, db)

    measurement = BmiMeasurement(
        profile_id=profile_id,
        weight_kg=data.weight_kg,
        height_cm=data.height_cm,
        measured_at=data.measured_at,
    )

    db.add(measurement)
    db.commit()
    db.refresh(measurement)

    return serialize_measurement(measurement, profile)


# --------------------------------------------------
# PATCH: обновить измерение
# --------------------------------------------------

@router.patch(
    "/{measurement_id}",
    response_model=BmiMeasurementResponse,
)
def update_bmi_measurement(
    profile_id: UUID,
    measurement_id: UUID,
    data: BmiMeasurementUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    access = get_profile_access(
        profile_id,
        current_user,
        db,
    )

    check_edit_permission(access)

    profile = get_profile_or_404(profile_id, db)

    measurement = get_measurement_or_404(
        measurement_id,
        profile_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)
    
    if any(value is None for value in update_data.values()):
        raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Поля измерения не могут быть null",
        )

    for field, value in update_data.items():
        setattr(measurement, field, value)

    db.commit()
    db.refresh(measurement)

    return serialize_measurement(measurement, profile)


# --------------------------------------------------
# DELETE: удалить измерение
# --------------------------------------------------

@router.delete(
    "/{measurement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_bmi_measurement(
    profile_id: UUID,
    measurement_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    access = get_profile_access(
        profile_id,
        current_user,
        db,
    )

    check_edit_permission(access)

    measurement = get_measurement_or_404(
        measurement_id,
        profile_id,
        db,
    )

    db.delete(measurement)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )