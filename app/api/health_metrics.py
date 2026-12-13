
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db

from app.models.user import User
from app.models.profile_access import ProfileAccess
from app.models.health_metric import HealthMetric
from app.models.metric_result import MetricResult

from app.schemas.health_metric import (
    HealthMetricCreate,
    HealthMetricUpdate,
    HealthMetricResponse,
    MetricResultCreate,
    MetricResultUpdate,
    MetricResultResponse,
    MetricHistoryResponse,
)


router = APIRouter(
    prefix="/profiles",
    tags=["Показатели здоровья"],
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


def get_metric_or_404(
    profile_id: UUID,
    metric_id: UUID,
    db: Session,
) -> HealthMetric:
    metric = db.scalar(
        select(HealthMetric).where(
            HealthMetric.id == metric_id,
            HealthMetric.profile_id == profile_id,
        )
    )

    if metric is None:
        raise HTTPException(
            status_code=404,
            detail="Показатель здоровья не найден",
        )

    return metric


def get_result_or_404(
    metric_id: UUID,
    result_id: UUID,
    db: Session,
) -> MetricResult:
    result = db.scalar(
        select(MetricResult).where(
            MetricResult.id == result_id,
            MetricResult.metric_id == metric_id,
        )
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Результат измерения не найден",
        )

    return result


def check_metric_duplicate(
    profile_id: UUID,
    name: str,
    unit: str,
    db: Session,
    exclude_metric_id: UUID | None = None,
) -> None:
    query = select(HealthMetric).where(
        HealthMetric.profile_id == profile_id,
        HealthMetric.name == name,
        HealthMetric.unit == unit,
    )

    if exclude_metric_id is not None:
        query = query.where(
            HealthMetric.id != exclude_metric_id
        )

    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=409,
            detail="Такой показатель с этой единицей измерения уже существует",
        )


# --------------------------------------------------
# Показатели здоровья
# --------------------------------------------------


@router.post(
    "/{profile_id}/metrics",
    response_model=HealthMetricResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_metric(
    profile_id: UUID,
    data: HealthMetricCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для создания показателя",
        )

    check_metric_duplicate(
        profile_id,
        data.name,
        data.unit,
        db,
    )

    metric = HealthMetric(
        profile_id=profile_id,
        **data.model_dump(),
    )

    db.add(metric)
    db.commit()
    db.refresh(metric)

    return metric


@router.get(
    "/{profile_id}/metrics",
    response_model=list[HealthMetricResponse],
)
def get_metrics(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    return db.scalars(
        select(HealthMetric)
        .where(HealthMetric.profile_id == profile_id)
        .order_by(HealthMetric.name.asc())
    ).all()


@router.get(
    "/{profile_id}/metrics/{metric_id}",
    response_model=HealthMetricResponse,
)
def get_metric(
    profile_id: UUID,
    metric_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    return get_metric_or_404(
        profile_id,
        metric_id,
        db,
    )


@router.patch(
    "/{profile_id}/metrics/{metric_id}",
    response_model=HealthMetricResponse,
)
def update_metric(
    profile_id: UUID,
    metric_id: UUID,
    data: HealthMetricUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения показателя",
        )

    metric = get_metric_or_404(
        profile_id,
        metric_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)

    for field in ("name", "unit"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле '{field}' не может быть пустым",
            )

    new_name = update_data.get("name", metric.name)
    new_unit = update_data.get("unit", metric.unit)

    check_metric_duplicate(
        profile_id,
        new_name,
        new_unit,
        db,
        exclude_metric_id=metric_id,
    )

    for field, value in update_data.items():
        setattr(metric, field, value)

    db.commit()
    db.refresh(metric)

    return metric


@router.delete(
    "/{profile_id}/metrics/{metric_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_metric(
    profile_id: UUID,
    metric_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для удаления показателя",
        )

    metric = get_metric_or_404(
        profile_id,
        metric_id,
        db,
    )

    db.delete(metric)
    db.commit()

    return None


# --------------------------------------------------
# Результаты измерений
# --------------------------------------------------


@router.post(
    "/{profile_id}/metrics/{metric_id}/results",
    response_model=MetricResultResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_metric_result(
    profile_id: UUID,
    metric_id: UUID,
    data: MetricResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для добавления результата",
        )

    get_metric_or_404(profile_id, metric_id, db)

    result = MetricResult(
        metric_id=metric_id,
        **data.model_dump(),
    )

    db.add(result)
    db.commit()
    db.refresh(result)

    return result


@router.get(
    "/{profile_id}/metrics/{metric_id}/results",
    response_model=list[MetricResultResponse],
)
def get_metric_results(
    profile_id: UUID,
    metric_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    get_metric_or_404(profile_id, metric_id, db)

    return db.scalars(
        select(MetricResult)
        .where(MetricResult.metric_id == metric_id)
        .order_by(
            MetricResult.measured_at.desc(),
            MetricResult.created_at.desc(),
        )
    ).all()


@router.get(
    "/{profile_id}/metrics/{metric_id}/history",
    response_model=MetricHistoryResponse,
)
def get_metric_history(
    profile_id: UUID,
    metric_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    metric = get_metric_or_404(
        profile_id,
        metric_id,
        db,
    )

    results = db.scalars(
        select(MetricResult)
        .where(MetricResult.metric_id == metric_id)
        .order_by(MetricResult.measured_at.asc())
    ).all()

    return {
        "metric": metric,
        "results": results,
    }


@router.get(
    "/{profile_id}/metrics/{metric_id}/results/{result_id}",
    response_model=MetricResultResponse,
)
def get_metric_result(
    profile_id: UUID,
    metric_id: UUID,
    result_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_profile_access(profile_id, current_user, db)

    get_metric_or_404(profile_id, metric_id, db)

    return get_result_or_404(
        metric_id,
        result_id,
        db,
    )


@router.patch(
    "/{profile_id}/metrics/{metric_id}/results/{result_id}",
    response_model=MetricResultResponse,
)
def update_metric_result(
    profile_id: UUID,
    metric_id: UUID,
    result_id: UUID,
    data: MetricResultUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для изменения результата",
        )

    get_metric_or_404(profile_id, metric_id, db)

    result = get_result_or_404(
        metric_id,
        result_id,
        db,
    )

    update_data = data.model_dump(exclude_unset=True)

    for field in ("value", "measured_at"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле '{field}' не может быть пустым",
            )

    for field, value in update_data.items():
        setattr(result, field, value)

    db.commit()
    db.refresh(result)

    return result


@router.delete(
    "/{profile_id}/metrics/{metric_id}/results/{result_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_metric_result(
    profile_id: UUID,
    metric_id: UUID,
    result_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    access = get_profile_access(profile_id, current_user, db)

    if access.role not in ("owner", "editor"):
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав для удаления результата",
        )

    get_metric_or_404(profile_id, metric_id, db)

    result = get_result_or_404(
        metric_id,
        result_id,
        db,
    )

    db.delete(result)
    db.commit()

    return None
