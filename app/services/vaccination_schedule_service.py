
import calendar
from datetime import date, timedelta
from typing import Any


ADULT_AGE_YEARS = 18


def _get_value(obj: Any, key: str, default: Any = None) -> Any:
    """Читает значение как из ORM-модели, так и из словаря."""
    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def _add_months(value: date, months: int) -> date:
    """Прибавляет календарные месяцы с учётом длины месяца."""
    month_index = value.month - 1 + months

    year = value.year + month_index // 12
    month = month_index % 12 + 1

    day = min(value.day, calendar.monthrange(year, month)[1])

    return date(year, month, day)


def _add_years(value: date, years: int) -> date:
    """Прибавляет календарные годы."""
    return _add_months(value, years * 12)


def _calculate_age_date(
    birth_date: date,
    *,
    age_days: int | None = None,
    age_months: float | None = None,
    age_years: float | None = None,
) -> date | None:
    """Рассчитывает дату достижения заданного возраста."""

    if age_days is not None:
        return birth_date + timedelta(days=age_days)

    if age_months is not None:
        whole_months = int(age_months)
        remaining = age_months - whole_months

        result = _add_months(birth_date, whole_months)

        if remaining:
            result += timedelta(days=15)

        return result

    if age_years is not None:
        whole_years = int(age_years)
        remaining = age_years - whole_years

        result = _add_years(birth_date, whole_years)

        if remaining:
            result = _add_months(result, int(remaining * 12))

        return result

    return None


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""

    return " ".join(str(value).strip().lower().split())


def _get_age_years(birth_date: date, today: date) -> int:
    """Определяет полное количество лет."""
    years = today.year - birth_date.year

    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1

    return years


def _normalize_gender(profile: Any) -> str:
    """Приводит пол профиля к единому виду."""
    value = _normalize_text(_get_value(profile, "gender"))

    if value in ("женский", "female", "f"):
        return "female"

    if value in ("мужской", "male", "m"):
        return "male"

    return "unknown"



def _calculate_window(
    stage: dict[str, Any],
    birth_date: date,
) -> tuple[date | None, date | None]:
    """Рассчитывает начало и конец возрастного окна."""

    start = None
    end = None

    # Нижняя граница возраста.
    if stage.get("age_min_days") is not None:
        start = birth_date + timedelta(days=stage["age_min_days"])
    elif stage.get("age_days") is not None:
        start = birth_date + timedelta(days=stage["age_days"])
    elif stage.get("age_min_months") is not None:
        start = _calculate_age_date(
            birth_date,
            age_months=stage["age_min_months"],
        )
    elif stage.get("age_months") is not None:
        start = _calculate_age_date(
            birth_date,
            age_months=stage["age_months"],
        )
    elif stage.get("age_min_years") is not None:
        start = _calculate_age_date(
            birth_date,
            age_years=stage["age_min_years"],
        )
    elif stage.get("age_years") is not None:
        start = _calculate_age_date(
            birth_date,
            age_years=stage["age_years"],
        )

    # Верхняя граница возраста.
    if stage.get("age_max_days") is not None:
        end = birth_date + timedelta(days=stage["age_max_days"])
    elif stage.get("age_max_months") is not None:
        end = _calculate_age_date(
            birth_date,
            age_months=stage["age_max_months"],
        )
    elif stage.get("age_max_years") is not None:
        end = _calculate_age_date(
            birth_date,
            age_years=stage["age_max_years"],
        )

    # Если указана только точная дата возраста,
    # начало и конец окна совпадают.
    if start is not None and end is None:
        has_min_age = any(
            stage.get(key) is not None
            for key in (
                "age_min_days",
                "age_min_months",
                "age_min_years",
            )
        )

        if not has_min_age:
            end = start

    # Если указана только верхняя граница,
    # не создаём искусственное однодневное окно.
    return start, end




def _is_applicable(
    stage: dict[str, Any],
    age_years: int,
    gender: str,
) -> tuple[bool, str | None]:
    """
    Проверяет возрастную и половую применимость этапа.

    Группы риска отдельно не определяются:
    для этого потребуется подтверждённая информация профиля.
    """

    applicability = stage.get("applicability")
    stage_id = stage.get("id")

    # Детские этапы.
    if applicability == "child" and age_years >= ADULT_AGE_YEARS:
        return False, None

    if applicability == "child_risk_group" and age_years >= ADULT_AGE_YEARS:
        return False, None

    # Взрослые этапы.
    if applicability == "adult" and age_years < ADULT_AGE_YEARS:
        return False, None

    if applicability == "adult_risk_group" and age_years < ADULT_AGE_YEARS:
        return False, None

    # Этапы, доступные детям и взрослым.
    if applicability == "child_and_adult":
        if age_years < 1 or age_years > 55:
            return False, None

    # Краснуха: женщины 18–25 лет включительно.
    if stage_id == "rubella_catch_up_women":
        if age_years < 18 or age_years > 25:
            return False, None

        if gender == "male":
            return False, None

        if gender == "unknown":
            return True, "Необходимо уточнить пол профиля."

    # Корь: взрослые 18–35 лет включительно.
    if stage_id == "measles_catch_up_adults_18_35":
        if age_years < 18 or age_years > 35:
            return False, None

    # Корь: взрослые из групп риска 36–55 лет.
    if stage_id == "measles_catch_up_adults_risk":
        if age_years < 36 or age_years > 55:
            return False, None

    # Сезонная вакцинация.
    if applicability == "seasonal_group":
        return True, (
            "Необходимо проверить принадлежность "
            "к категории сезонной вакцинации."
        )

    return True, None




def _find_matching_records(
    stage: dict[str, Any],
    vaccinations: list[Any],
) -> list[Any]:
    """
    Ищет записи конкретного этапа.

    Используется точное совпадение названия
    либо заболевания вместе с дозой.
    """

    stage_name = _normalize_text(stage.get("name"))
    stage_disease = _normalize_text(stage.get("disease"))
    stage_dose = _normalize_text(stage.get("dose"))

    matches = []

    for vaccination in vaccinations:
        record_name = _normalize_text(
            _get_value(vaccination, "name")
        )

        record_disease = _normalize_text(
            _get_value(vaccination, "disease")
        )

        record_dose = _normalize_text(
            _get_value(vaccination, "dose")
        )

        exact_name = (
            bool(stage_name)
            and record_name == stage_name
        )

        exact_disease_and_dose = (
            bool(stage_disease)
            and bool(stage_dose)
            and record_disease == stage_disease
            and record_dose == stage_dose
        )

        if exact_name or exact_disease_and_dose:
            matches.append(vaccination)

    return matches


def _find_repeat_records(
    stage: dict[str, Any],
    vaccinations: list[Any],
) -> list[Any]:
    """
    Ищет завершённые прививки, содержащие все заболевания
    из этапа календаря.

    Например, комплексная вакцинация против дифтерии,
    коклюша и столбняка учитывается для этапа
    ревакцинации против дифтерии и столбняка.
    """

    stage_disease = _normalize_text(stage.get("disease"))

    required_diseases = {
        item.strip()
        for item in stage_disease.replace(";", ",").split(",")
        if item.strip()
    }

    if not required_diseases:
        return []

    matches = []

    for item in vaccinations:
        if _get_value(item, "status") != "completed":
            continue

        record_disease = _normalize_text(
            _get_value(item, "disease")
        )

        record_diseases = {
            part.strip()
            for part in record_disease.replace(";", ",").split(",")
            if part.strip()
        }

        if not required_diseases.issubset(record_diseases):
            continue

        vaccination_date = _get_value(
            item,
            "vaccination_date",
        )

        if vaccination_date is None:
            continue

        matches.append(item)

    return matches



def _get_completed_records(records: list[Any]) -> list[Any]:
    return [
        item
        for item in records
        if _get_value(item, "status") == "completed"
    ]


def _get_planned_records(records: list[Any]) -> list[Any]:
    return [
        item
        for item in records
        if _get_value(item, "status") == "planned"
    ]


def _build_result(
    stage: dict[str, Any],
    *,
    window_start: date | None,
    window_end: date | None,
    status: str,
    message: str,
    matched_record_id: Any = None,
) -> dict[str, Any]:
    """Формирует единый формат результата."""

    return {
        "id": stage["id"],
        "name": stage["name"],
        "disease": stage["disease"],
        "dose": stage["dose"],

        "window_start": window_start,
        "window_end": window_end,

        "status": status,
        "message": message,

        "applicability": stage.get("applicability"),
        "calculation_mode": stage.get("calculation_mode"),

        "conditions": stage.get("conditions", []),
        "notes": stage.get("notes"),

        "requires_history": stage.get("requires_history", True),
        "requires_clinical_review": stage.get(
            "requires_clinical_review",
            True,
        ),

        "matched_record_id": matched_record_id,
        "source": stage.get("source"),
    }


def _process_repeat_stage(
    stage: dict[str, Any],
    vaccinations: list[Any],
    today: date,
) -> dict[str, Any]:
    """Рассчитывает следующую ревакцинацию от последней дозы."""

    repeat_interval = stage.get("repeat_interval_years")

    records = _find_repeat_records(stage, vaccinations)

    if not records:
        return _build_result(
            stage,
            window_start=None,
            window_end=None,
            status="history_required",
            message=(
                "Не найдена подтверждённая дата предыдущей "
                "ревакцинации. Необходимо уточнить историю."
            ),
        )

    latest_record = max(
        records,
        key=lambda item: _get_value(
            item,
            "vaccination_date",
        ),
    )

    last_date = _get_value(
        latest_record,
        "vaccination_date",
    )

    if isinstance(last_date, str):
        last_date = date.fromisoformat(last_date)

    if not isinstance(last_date, date):
        return _build_result(
            stage,
            window_start=None,
            window_end=None,
            status="history_required",
            message="Не удалось определить дату предыдущей прививки.",
        )

    next_date = _add_years(last_date, repeat_interval)

    if today < next_date:
        status = "upcoming"
        message = (
            "Следующая ревакцинация рассчитана от даты "
            "последней подтверждённой прививки."
        )
    else:
        status = "requires_review"
        message = (
            "Расчётный интервал ревакцинации наступил. "
            "Необходимо согласовать дальнейшую тактику с врачом."
        )

    return _build_result(
        stage,
        window_start=next_date,
        window_end=next_date,
        status=status,
        message=message,
        matched_record_id=_get_value(latest_record, "id"),
    )


def _process_stage(
    stage: dict[str, Any],
    profile: Any,
    birth_date: date,
    vaccinations: list[Any],
    today: date,
) -> dict[str, Any]:

    age_years = _get_age_years(birth_date, today)
    gender = _normalize_gender(profile)

    applicable, applicability_message = _is_applicable(
        stage,
        age_years,
        gender,
    )

    if not applicable:
        return None

    calculation_mode = stage.get("calculation_mode")

    # Сезонная вакцинация не рассчитывается от даты рождения.
    if calculation_mode == "seasonal":
        return _build_result(
            stage,
            window_start=None,
            window_end=None,
            status="requires_review",
            message=(
                applicability_message
                or "Необходимо уточнить сезон и категорию вакцинации."
            ),
        )

    # Повторная вакцинация рассчитывается от последней дозы.
    repeat_interval = stage.get("repeat_interval_years")

    if repeat_interval is not None:
        matching_planned = _get_planned_records(
            _find_matching_records(stage, vaccinations)
        )

        if matching_planned:
            planned_record = matching_planned[0]

            return _build_result(
                stage,
                window_start=None,
                window_end=None,
                status="planned",
                message="Ревакцинация добавлена в личный план.",
                matched_record_id=_get_value(
                    planned_record,
                    "id",
                ),
            )

        return _process_repeat_stage(
            stage,
            vaccinations,
            today,
        )

    window_start, window_end = _calculate_window(
        stage,
        birth_date,
    )

    matching_records = _find_matching_records(
        stage,
        vaccinations,
    )

    completed_records = _get_completed_records(
        matching_records
    )

    planned_records = _get_planned_records(
        matching_records
    )

    # Подтверждённая выполненная прививка.
    if completed_records:
        latest_record = max(
            completed_records,
            key=lambda item: (
                _get_value(item, "vaccination_date")
                or date.min
            ),
        )

        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="completed",
            message="В базе есть запись о выполненной прививке.",
            matched_record_id=_get_value(
                latest_record,
                "id",
            ),
        )

    # Прививка уже добавлена пользователем в план.
    if planned_records:
        planned_record = planned_records[0]

        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="planned",
            message="Прививка добавлена в личный план.",
            matched_record_id=_get_value(
                planned_record,
                "id",
            ),
        )

    # Неизвестный пол для рекомендации, предназначенной женщинам.
    if applicability_message and "уточнить пол" in applicability_message.lower():
        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="requires_review",
            message=applicability_message,
        )

    # Этапы, требующие оценки группы риска или иных условий.
    if calculation_mode == "conditional":
        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="requires_review",
            message=(
                applicability_message
                or "Необходимо проверить дополнительные условия "
                "и медицинские показания."
            ),
        )

    # История вакцинации должна быть проверена отдельно.
    if calculation_mode == "history_required":
        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="history_required",
            message=(
                "История вакцинации не подтверждена. "
                "Необходимо проверить медицинские документы."
            ),
        )

    if window_start is None:
        return _build_result(
            stage,
            window_start=None,
            window_end=None,
            status="requires_review",
            message="Для этого этапа нельзя рассчитать дату автоматически.",
        )

    if today < window_start:
        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="upcoming",
            message="Возрастной период вакцинации ещё не наступил.",
        )

    if window_end is not None and today <= window_end:
        return _build_result(
            stage,
            window_start=window_start,
            window_end=window_end,
            status="history_required",
            message=(
                "Наступил возрастной период вакцинации. "
                "Сначала необходимо уточнить историю прививок."
            ),
        )

    return _build_result(
        stage,
        window_start=window_start,
        window_end=window_end,
        status="history_required",
        message=(
            "Возрастной период прошёл. "
            "Необходимо проверить историю вакцинации "
            "и определить дальнейшую тактику с врачом."
        ),
    )


def build_vaccination_schedule(
    profile: Any,
    vaccinations: list[Any],
    schemes: list[dict[str, Any]],
    today: date | None = None,
) -> list[dict[str, Any]]:
    """
    Формирует календарь рекомендаций для профиля.

    profile:
        ORM-модель HealthProfile или словарь с birth_date и gender.

    vaccinations:
        Записи вакцинации конкретного профиля.

    schemes:
        Каталог VACCINATION_SCHEMES.

    today:
        Дата расчёта. Если не передана, используется текущая дата.

    Функция ничего не записывает в базу данных.
    """

    today = today or date.today()

    birth_date = _get_value(profile, "birth_date")

    if birth_date is None:
        raise ValueError(
            "Для расчёта календаря необходима дата рождения профиля."
        )

    if isinstance(birth_date, str):
        birth_date = date.fromisoformat(birth_date)

    if not isinstance(birth_date, date):
        raise ValueError(
            "Некорректный формат даты рождения."
        )

    results = []

    for stage in schemes:
        result = _process_stage(
            stage=stage,
            profile=profile,
            birth_date=birth_date,
            vaccinations=vaccinations,
            today=today,
        )

        if result is not None:
            results.append(result)

    return results
