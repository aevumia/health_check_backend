
from datetime import date
from types import SimpleNamespace

from app.services.epidemic_indication_service import (
    evaluate_epidemic_indications,
)
from app.data.vaccination_calendar import get_all_epidemic_indications


indications = get_all_epidemic_indications()

tests = [
    (
        "Ветеринар",
        {
            "occupational": {
                "professions": ["veterinarian"],
                "activities": ["animal_handling"],
            }
        },
    ),
    (
        "Лесные работы",
        {
            "occupational": {
                "professions": ["forestry_worker"],
                "activities": ["fieldwork_in_forest", "tick_exposure"],
            },
            "regional_exposure": {
                "outdoor_activities": ["forest"],
                "animal_contacts": ["ticks"],
            },
        },
    ),
    (
        "Контакт с корью",
        {
            "contacts": {
                "diseases": ["measles"],
                "exposure_confirmed": True,
            }
        },
    ),
    ("Пустая анкета", {}),
    (
        "Старая анкета",
        {
            "occupational_risk": True,
            "endemic_region_exposure": True,
        },
    ),
]

profile = SimpleNamespace(
    birth_date=date(1990, 5, 15),
)

for name, answers in tests:
    risk_profile = SimpleNamespace(answers=answers)

    results = evaluate_epidemic_indications(
        profile,
        risk_profile,
        indications,
    )

    potential = [
        item for item in results
        if item["status"] == "potential"
    ]

    print(f"\n--- {name} ---")
    print("Всего:", len(results))
    print("Potential:", len(potential))

    for item in potential:
        print(item["id"], "=>", item["matched_factors"])
