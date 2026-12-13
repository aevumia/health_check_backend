
from datetime import date
from typing import Any


# Предварительное сопоставление факторов анкеты с инфекциями.
#
# ВАЖНО:
# Это технические правила предварительного отбора.
# Они не являются клиническими критериями назначения вакцинации.
# Перед использованием в медицинских рекомендациях каждое правило
# необходимо проверить по актуальным нормативным документам.

OCCUPATIONAL_ACTIVITY_RULES = {
    "tularemia": {
        "wild_animal_contact",
        "rodent_control",
        "fieldwork_in_forest",
    },
    "plague": {
        "rodent_control",
    },
    "brucellosis": {
        "livestock_handling",
        "animal_slaughter",
        "hide_processing",
    },
    "anthrax": {
        "livestock_handling",
        "animal_slaughter",
        "hide_processing",
        "animal_carcass_disposal",
    },
    "rabies": {
        "animal_handling",
        "wild_animal_contact",
        "animal_carcass_disposal",
    },
    "leptospirosis": {
        "sewage_contact",
        "rodent_control",
        "livestock_handling",
    },
    "tick_borne_encephalitis": {
        "fieldwork_in_forest",
        "tick_exposure",
    },
    "q_fever": {
        "livestock_handling",
        "animal_slaughter",
        "biological_material",
    },
}


OUTDOOR_ACTIVITY_RULES = {
    "tularemia": {
        "hunting",
        "forest",
    },
    "tick_borne_encephalitis": {
        "forest",
        "hunting",
        "camping",
        "hiking",
    },
}


ANIMAL_CONTACT_RULES = {
    "tularemia": {
        "wild_animals",
        "rodents",
    },
    "plague": {
        "rodents",
    },
    "brucellosis": {
        "livestock",
    },
    "anthrax": {
        "livestock",
    },
    "rabies": {
        "wild_animals",
        "livestock",
        "pets",
    },
    "leptospirosis": {
        "rodents",
        "livestock",
    },
    "tick_borne_encephalitis": {
        "ticks",
    },
}


CONTACT_DISEASE_RULES = {
    "measles_contact": {"measles"},
    "hepatitis_b_contact": {"hepatitis_b"},
    "diphtheria_contact": {"diphtheria"},
    "mumps_contact": {"mumps"},
    "polio_contact": {"polio"},
}


def _get_age(birth_date: date | None) -> int | None:
    if birth_date is None:
        return None

    today = date.today()

    return today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )


def _get_answers(risk_profile: Any | None) -> dict[str, Any]:
    if risk_profile is None:
        return {}

    answers = getattr(risk_profile, "answers", None)

    return answers if isinstance(answers, dict) else {}


def _append_matches(
    matched_factors: list[str],
    field: str,
    selected_values: list[str],
    allowed_values: set[str],
) -> None:
    """Добавляет совпавшие строковые значения с указанием источника."""

    for value in selected_values:
        if isinstance(value, str) and value in allowed_values:
            matched_factors.append(f"{field}.{value}")


def _evaluate_occupational(
    indication_id: str,
    answers: dict[str, Any],
    matched_factors: list[str],
    unknown_factors: list[str],
) -> None:
    # Профессия и рабочая деятельность рассматриваются
    # только для показаний с определёнными профессиональными правилами.
    allowed = OCCUPATIONAL_ACTIVITY_RULES.get(indication_id)

    if allowed is None:
        return

    occupational = answers.get("occupational")

    if not isinstance(occupational, dict):
        unknown_factors.append("occupational_details")
        return

    activities = occupational.get("activities", [])

    if not isinstance(activities, list):
        unknown_factors.append("occupational_activities_invalid")
        return

    before_count = len(matched_factors)

    _append_matches(
        matched_factors,
        "occupational.activities",
        activities,
        allowed,
    )

    professions = occupational.get("professions", [])

    if not isinstance(professions, list):
        unknown_factors.append("occupational_professions_invalid")
        return

    # Профессия сама по себе не создаёт совпадение.
    # Если профессия указана, но подходящая деятельность
    # не установлена, оставляем вопрос для ручной проверки.
    if professions and len(matched_factors) == before_count:
        unknown_factors.append("profession_requires_activity_review")


def _evaluate_regional(
    indication_id: str,
    answers: dict[str, Any],
    matched_factors: list[str],
    unknown_factors: list[str],
) -> None:
    regional = answers.get("regional_exposure")

    if not isinstance(regional, dict):
        if (
            indication_id in OUTDOOR_ACTIVITY_RULES
            or indication_id in ANIMAL_CONTACT_RULES
        ):
            unknown_factors.append("regional_exposure_details")
        return

    outdoor = regional.get("outdoor_activities", [])
    animals = regional.get("animal_contacts", [])

    if not isinstance(outdoor, list) or not isinstance(animals, list):
        unknown_factors.append("regional_exposure_invalid")
        return

    _append_matches(
        matched_factors,
        "regional_exposure.outdoor_activities",
        outdoor,
        OUTDOOR_ACTIVITY_RULES.get(indication_id, set()),
    )

    _append_matches(
        matched_factors,
        "regional_exposure.animal_contacts",
        animals,
        ANIMAL_CONTACT_RULES.get(indication_id, set()),
    )


def _evaluate_contacts(
    indication_id: str,
    answers: dict[str, Any],
    matched_factors: list[str],
    unknown_factors: list[str],
) -> None:
    contacts = answers.get("contacts")

    if not isinstance(contacts, dict):
        if indication_id in CONTACT_DISEASE_RULES:
            unknown_factors.append("specific_contact_details")
        return

    diseases = contacts.get("diseases", [])
    exposure_confirmed = contacts.get("exposure_confirmed")

    if not isinstance(diseases, list):
        unknown_factors.append("contact_diseases_invalid")
        return

    relevant_diseases = CONTACT_DISEASE_RULES.get(
        indication_id,
        set(),
    )

    for disease in diseases:
        if not isinstance(disease, str):
            continue

        if disease in relevant_diseases:
            if exposure_confirmed is True:
                matched_factors.append(
                    f"contacts.confirmed.{disease}"
                )
            else:
                unknown_factors.append(
                    f"contacts.confirmation_required.{disease}"
                )


def _evaluate_travel(
    indication_id: str,
    answers: dict[str, Any],
    unknown_factors: list[str],
) -> None:
    travel = answers.get("travel")

    if not isinstance(travel, dict):
        return

    destinations = travel.get("destinations", [])

    if destinations:
        # Без актуальной эпидемиологической базы стран и регионов
        # нельзя автоматически подтверждать показания по поездке.
        unknown_factors.append(
            f"travel.destination_review_required.{indication_id}"
        )


def _evaluate_medical_risks(
    indication: dict[str, Any],
    answers: dict[str, Any],
    unknown_factors: list[str],
) -> None:
    categories = indication.get("categories", [])

    if "risk_group" not in categories:
        return

    medical_factors = answers.get("medical_risk_factors", [])

    if medical_factors:
        unknown_factors.append(
            "medical_risk_factors_disease_specific_review"
        )
    else:
        unknown_factors.append("medical_risk_factors_not_confirmed")


def _evaluate_age(
    categories: list[str],
    age: int | None,
    unknown_factors: list[str],
) -> None:
    age_categories = {
        "children",
        "adult",
        "age_group",
    }

    if not age_categories.intersection(categories):
        return

    if age is None:
        unknown_factors.append("birth_date")
    else:
        unknown_factors.append("age_specific_criteria_review")


def _evaluate_military(
    categories: list[str],
    unknown_factors: list[str],
) -> None:
    if "military" in categories:
        unknown_factors.append("military_status")


def evaluate_epidemic_indications(
    profile: Any,
    risk_profile: Any | None,
    indications: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Предварительно сопоставляет эпидемиологические показания
    с конкретными ответами анкеты.

    potential означает только наличие совпадения с техническим
    правилом предварительного отбора.

    Все результаты требуют медицинской проверки.
    """

    answers = _get_answers(risk_profile)
    age = _get_age(getattr(profile, "birth_date", None))

    results = []

    for indication in indications:
        indication_id = indication.get("id", "")
        categories = indication.get("categories", [])

        matched_factors = []
        unknown_factors = []

        _evaluate_occupational(
            indication_id,
            answers,
            matched_factors,
            unknown_factors,
        )

        _evaluate_regional(
            indication_id,
            answers,
            matched_factors,
            unknown_factors,
        )

        _evaluate_contacts(
            indication_id,
            answers,
            matched_factors,
            unknown_factors,
        )

        _evaluate_travel(
            indication_id,
            answers,
            unknown_factors,
        )

        _evaluate_medical_risks(
            indication,
            answers,
            unknown_factors,
        )

        _evaluate_age(
            categories,
            age,
            unknown_factors,
        )

        _evaluate_military(
            categories,
            unknown_factors,
        )

        # Старые общие флаги не создают потенциальное совпадение.
        if answers.get("occupational_risk") is True:
            unknown_factors.append("legacy_occupational_risk_review")

        if answers.get("endemic_region_exposure") is True:
            unknown_factors.append("legacy_regional_risk_review")

        if answers.get("travel") is True:
            unknown_factors.append("legacy_travel_review")

        if answers.get("contact_with_infectious_patients") is True:
            unknown_factors.append("legacy_contact_risk_review")

        status = (
            "potential"
            if matched_factors
            else "requires_review"
        )

        results.append({
            **indication,
            "status": status,
            "age": age,
            "matched_factors": list(dict.fromkeys(matched_factors)),
            "unknown_factors": list(dict.fromkeys(unknown_factors)),
            "medical_review_required": True,
        })

    return results
