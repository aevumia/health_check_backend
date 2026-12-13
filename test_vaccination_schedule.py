
from datetime import date

from app.data.vaccination_calendar import get_all_vaccination_schemes
from app.services.vaccination_schedule_service import (
    build_vaccination_schedule,
)


schemes = get_all_vaccination_schemes()


def test_profile(title, birth_date, today):
    profile = {
        "birth_date": birth_date,
    }

    result = build_vaccination_schedule(
        profile=profile,
        vaccinations=[],
        schemes=schemes,
        today=today,
    )

    print(f"\n{'=' * 60}")
    print(title)
    print(f"Дата рождения: {birth_date}")
    print(f"Дата расчёта: {today}")
    print(f"Всего этапов: {len(result)}")

    for item in result:
        if item["status"] in (
            "upcoming",
            "history_required",
            "requires_review",
        ):
            print(
                f"\n{item['name']}"
                f"\n  Период: {item['window_start']} — "
                f"{item['window_end']}"
                f"\n  Статус: {item['status']}"
                f"\n  {item['message']}"
            )


# Младенец
test_profile(
    title="ТЕСТ 1 — МЛАДЕНЕЦ",
    birth_date=date(2026, 10, 1),
    today=date(2026, 12, 13),
)

# Ребёнок школьного возраста
test_profile(
    title="ТЕСТ 2 — РЕБЁНОК",
    birth_date=date(2018, 5, 15),
    today=date(2026, 12, 13),
)

# Взрослый
test_profile(
    title="ТЕСТ 3 — ВЗРОСЛЫЙ",
    birth_date=date(1995, 3, 20),
    today=date(2026, 12, 13),
)
