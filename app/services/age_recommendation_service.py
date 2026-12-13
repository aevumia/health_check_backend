
from datetime import date
from typing import Any

from app.data.examination_catalog import get_recommendations_for_age


# Дополнительные варианты названий, которые пользователь
# может вводить вручную в разделе обследований.
EXAMINATION_ALIASES: dict[str, list[str]] = {
    "cbc": [
        "оак",
        "общий анализ крови с лейкоцитарной формулой и соэ",
    ],
    "urinalysis": [
        "оам",
        "общий анализ мочи",
    ],
    "coprogram": [
        "анализ кала",
    ],
    "lipid_profile": [
        "холестерин",
        "липидограмма",
        "липидный спектр",
    ],
    "glucose_metabolism": [
        "глюкоза и гликированный гемоглобин",
    ],
    "thyroid_profile": [
        "анализы на гормоны щитовидной железы",
    ],
    "abdominal_ultrasound": [
        "узи брюшной полости",
    ],
    "pelvic_breast_ultrasound": [
        "узи малого таза",
        "узи молочных желез",
    ],
    "gastroscopy": [
        "фгдс",
        "эгдс",
    ],
}


def calculate_age(birth_date: date, today: date | None = None) -> int:
    """Вычисляет полный возраст на указанную дату."""

    current_date = today or date.today()

    age = current_date.year - birth_date.year

    if (current_date.month, current_date.day) < (
        birth_date.month,
        birth_date.day,
    ):
        age -= 1

    return age


def normalize_title(value: str | None) -> str:
    """Нормализует название обследования для сравнения."""

    if not value:
        return ""

    return " ".join(
        value.lower()
        .replace("ё", "е")
        .replace("—", "-")
        .replace("–", "-")
        .strip()
        .split()
    )


def get_age_group(age: int) -> str:
    """Определяет возрастную группу."""

    if 20 <= age <= 39:
        return "20-39"

    if age >= 40:
        return "40+"

    return "under_20"


def find_existing_examinations(
    recommendation: dict[str, Any],
    examinations: list[Any],
) -> list[dict[str, Any]]:
    """
    Ищет существующие обследования, соответствующие рекомендации.

    Сопоставление выполняется по названию рекомендации,
    её компонентам и дополнительным вариантам названий.
    """

    recommendation_id = recommendation["id"]

    possible_titles = [
        recommendation["title"],
        *recommendation.get("components", []),
        *EXAMINATION_ALIASES.get(recommendation_id, []),
    ]

    normalized_titles = {
        normalize_title(title)
        for title in possible_titles
        if title
    }

    matches = []

    for examination in examinations:
        examination_title = normalize_title(
            getattr(examination, "title", None)
        )

        if examination_title not in normalized_titles:
            continue

        matches.append({
            "id": str(examination.id),
            "title": examination.title,
            "status": examination.status,
            "scheduled_date": examination.scheduled_date,
            "completed_at": examination.completed_at,
        })

    return matches


def get_recommendation_status(
    existing_examinations: list[dict[str, Any]],
) -> str:
    """Определяет статус рекомендации по найденным обследованиям."""

    if not existing_examinations:
        return "not_added"

    statuses = {
        examination["status"]
        for examination in existing_examinations
    }

    if statuses == {"completed"}:
        return "completed"

    if statuses == {"planned"}:
        return "planned"

    if statuses == {"overdue"}:
        return "overdue"

    return "mixed"


def get_age_recommendations(
    profile: Any,
    examinations: list[Any] | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """
    Формирует возрастные рекомендации для медицинского профиля.

    Возвращает:
    - возраст;
    - возрастную группу;
    - список рекомендаций;
    - найденные пользовательские обследования;
    - статус каждой рекомендации.
    """

    birth_date = getattr(profile, "birth_date", None)
    gender = getattr(profile, "gender", None)

    if birth_date is None:
        return {
            "status": "missing_birth_date",
            "message": "Для формирования рекомендаций укажите дату рождения.",
            "age": None,
            "age_group": None,
            "recommendations": [],
        }

    current_date = today or date.today()

    if birth_date > current_date:
        return {
            "status": "invalid_birth_date",
            "message": "Дата рождения не может быть в будущем.",
            "age": None,
            "age_group": None,
            "recommendations": [],
        }

    age = calculate_age(birth_date, current_date)
    age_group = get_age_group(age)

    if age < 20:
        return {
            "status": "unsupported_age",
            "message": (
                "Возрастные рекомендации для пользователей младше "
                "20 лет появятся на следующем этапе разработки."
            ),
            "age": age,
            "age_group": age_group,
            "recommendations": [],
        }

    existing_list = examinations or []

    recommendations = get_recommendations_for_age(
        age=age,
        gender=gender,
    )

    result = []

    for recommendation in recommendations:
        existing = find_existing_examinations(
            recommendation=recommendation,
            examinations=existing_list,
        )

        item = recommendation.copy()

        item["existing_examinations"] = existing
        item["completion_status"] = get_recommendation_status(existing)

        result.append(item)

    has_gender_specific_items = any(
        item["gender"] is not None
        and item["age_min"] <= age
        and (
            item["age_max"] is None
            or age <= item["age_max"]
        )
        for item in __import__(
            "app.data.examination_catalog",
            fromlist=["EXAMINATION_CATALOG"],
        ).EXAMINATION_CATALOG
    )

    return {
        "status": "ok",
        "message": "Возрастные рекомендации сформированы.",
        "age": age,
        "age_group": age_group,
        "gender": gender,
        "gender_information_required": (
            gender is None and has_gender_specific_items
        ),
        "recommendations_count": len(result),
        "recommendations": result,
        "disclaimer": (
            "Список носит информационный характер. "
            "Необходимость и периодичность обследований "
            "определяются индивидуально совместно с врачом."
        ),
    }
