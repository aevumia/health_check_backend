
from datetime import date
import re
from typing import Any

from app.data.epidemic_risk_options import (
    EPIDEMIC_RISK_OPTIONS,
    get_epidemic_risk_option_ids,
)


# Допустимые ключи верхнего уровня.
ALLOWED_ANSWER_KEYS = {
    "occupational",
    "travel",
    "regional_exposure",
    "contacts",
    "medical_risk_factors",
    "history",

    # Временно поддерживаем старые поля.
    "occupational_risk",
    "endemic_region_exposure",
    "past_infections",
}


def _validate_object(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{field}: ожидается объект")

    return value


def _validate_bool(value: Any, field: str) -> None:
    if not isinstance(value, bool):
        raise ValueError(f"{field}: ожидается true или false")


def _validate_string_list(
    values: Any,
    category: str,
    field: str,
) -> None:
    if not isinstance(values, list):
        raise ValueError(f"{field}: ожидается список")

    allowed_ids = get_epidemic_risk_option_ids(category)

    if len(values) != len(set(values)):
        raise ValueError(f"{field}: обнаружены повторяющиеся значения")

    for item in values:
        if not isinstance(item, str):
            raise ValueError(f"{field}: все элементы должны быть строками")

        if item not in allowed_ids:
            raise ValueError(f"{field}: неизвестное значение '{item}'")


def _validate_occupational(value: Any) -> None:
    data = _validate_object(value, "occupational")

    allowed_keys = {"professions", "activities"}

    unknown = set(data) - allowed_keys
    if unknown:
        raise ValueError(
            f"occupational: неизвестные поля {sorted(unknown)}"
        )

    if "professions" in data:
        _validate_string_list(
            data["professions"],
            "professions",
            "occupational.professions",
        )

    if "activities" in data:
        _validate_string_list(
            data["activities"],
            "occupational_activities",
            "occupational.activities",
        )


def _validate_travel(value: Any) -> None:
    data = _validate_object(value, "travel")

    allowed_keys = {"planned", "destinations"}

    unknown = set(data) - allowed_keys
    if unknown:
        raise ValueError(f"travel: неизвестные поля {sorted(unknown)}")

    if "planned" in data:
        _validate_bool(data["planned"], "travel.planned")

    destinations = data.get("destinations", [])

    if not isinstance(destinations, list):
        raise ValueError("travel.destinations: ожидается список")

    for index, destination in enumerate(destinations):
        field = f"travel.destinations[{index}]"
        item = _validate_object(destination, field)

        allowed_destination_keys = {
            "country_code",
            "region",
            "departure_date",
            "return_date",
        }

        unknown = set(item) - allowed_destination_keys
        if unknown:
            raise ValueError(
                f"{field}: неизвестные поля {sorted(unknown)}"
            )

        country_code = item.get("country_code")

        if not isinstance(country_code, str) or not re.fullmatch(
            r"[A-Z]{2}", country_code
        ):
            raise ValueError(
                f"{field}.country_code: ожидается ISO-код из двух "
                "заглавных букв"
            )

        for date_field in ("departure_date", "return_date"):
            raw_date = item.get(date_field)

            if raw_date is None:
                continue

            if not isinstance(raw_date, str):
                raise ValueError(f"{field}.{date_field}: ожидается дата YYYY-MM-DD")

            try:
                date.fromisoformat(raw_date)
            except ValueError:
                raise ValueError(
                    f"{field}.{date_field}: некорректная дата"
                )

        departure = item.get("departure_date")
        return_date = item.get("return_date")

        if departure and return_date:
            if date.fromisoformat(return_date) < date.fromisoformat(departure):
                raise ValueError(
                    f"{field}: дата возвращения раньше даты отправления"
                )

        region = item.get("region")
        if region is not None and not isinstance(region, str):
            raise ValueError(f"{field}.region: ожидается строка")


def _validate_regional_exposure(value: Any) -> None:
    data = _validate_object(value, "regional_exposure")

    allowed_keys = {"outdoor_activities", "animal_contacts"}

    unknown = set(data) - allowed_keys
    if unknown:
        raise ValueError(
            f"regional_exposure: неизвестные поля {sorted(unknown)}"
        )

    if "outdoor_activities" in data:
        _validate_string_list(
            data["outdoor_activities"],
            "outdoor_activities",
            "regional_exposure.outdoor_activities",
        )

    if "animal_contacts" in data:
        _validate_string_list(
            data["animal_contacts"],
            "animal_contacts",
            "regional_exposure.animal_contacts",
        )


def _validate_contacts(value: Any) -> None:
    data = _validate_object(value, "contacts")

    allowed_keys = {"diseases", "exposure_confirmed"}

    unknown = set(data) - allowed_keys
    if unknown:
        raise ValueError(f"contacts: неизвестные поля {sorted(unknown)}")

    if "diseases" in data:
        _validate_string_list(
            data["diseases"],
            "contact_diseases",
            "contacts.diseases",
        )

    if "exposure_confirmed" in data:
        _validate_bool(
            data["exposure_confirmed"],
            "contacts.exposure_confirmed",
        )


def _validate_history(value: Any) -> None:
    data = _validate_object(value, "history")

    allowed_keys = {
        "past_infections",
        "vaccination_history_unknown",
        "known_vaccinations",
    }

    unknown = set(data) - allowed_keys
    if unknown:
        raise ValueError(f"history: неизвестные поля {sorted(unknown)}")

    if "past_infections" in data:
        _validate_string_list(
            data["past_infections"],
            "past_infections",
            "history.past_infections",
        )

    if "known_vaccinations" in data:
        _validate_string_list(
            data["known_vaccinations"],
            "known_vaccinations",
            "history.known_vaccinations",
        )

    if "vaccination_history_unknown" in data:
        _validate_bool(
            data["vaccination_history_unknown"],
            "history.vaccination_history_unknown",
        )


def validate_epidemic_risk_answers(
    answers: dict[str, Any],
) -> dict[str, Any]:
    """
    Проверяет структуру анкеты эпидемиологических рисков.

    Возвращает исходный словарь, если все данные корректны.
    Вызывает ValueError при ошибке.
    """

    answers = _validate_object(answers, "answers")

    unknown = set(answers) - ALLOWED_ANSWER_KEYS
    if unknown:
        raise ValueError(
            f"Неизвестные поля анкеты: {sorted(unknown)}"
        )

    for field in ("occupational_risk", "endemic_region_exposure"):
        if field in answers:
            _validate_bool(answers[field], field)

    if "past_infections" in answers:
        _validate_string_list(
            answers["past_infections"],
            "past_infections",
            "past_infections",
        )

    if "occupational" in answers:
        _validate_occupational(answers["occupational"])

    if "travel" in answers:
        _validate_travel(answers["travel"])

    if "regional_exposure" in answers:
        _validate_regional_exposure(answers["regional_exposure"])

    if "contacts" in answers:
        _validate_contacts(answers["contacts"])

    if "medical_risk_factors" in answers:
        _validate_string_list(
            answers["medical_risk_factors"],
            "medical_risk_factors",
            "medical_risk_factors",
        )

    if "history" in answers:
        _validate_history(answers["history"])

    return answers
