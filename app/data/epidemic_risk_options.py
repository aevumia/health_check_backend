
"""
Справочники для анкеты эпидемиологических рисков.

Значения используются для структурированного хранения ответов.
Сами по себе выбранные пункты не являются медицинскими показаниями
к вакцинации.
"""

EPIDEMIC_RISK_OPTIONS = {
    "professions": [
        {"id": "veterinarian", "label": "Ветеринарный специалист"},
        {"id": "livestock_worker", "label": "Работник животноводства"},
        {"id": "forestry_worker", "label": "Работник лесного хозяйства"},
        {"id": "hunter", "label": "Охотник"},
        {"id": "wildlife_trapper", "label": "Специалист по отлову диких животных"},
        {"id": "sewer_worker", "label": "Работник канализационных служб"},
        {"id": "healthcare_worker", "label": "Медицинский работник"},
        {"id": "laboratory_worker", "label": "Лабораторный работник"},
        {"id": "agriculture_worker", "label": "Работник сельского хозяйства"},
        {"id": "food_service_worker", "label": "Работник пищевого производства"},
        {"id": "childcare_worker", "label": "Работник детского учреждения"},
        {"id": "construction_worker", "label": "Строитель"},
        {"id": "other", "label": "Другая профессия"},
    ],

    "occupational_activities": [
        {"id": "animal_handling", "label": "Работа с животными"},
        {"id": "livestock_handling", "label": "Работа с сельскохозяйственными животными"},
        {"id": "animal_slaughter", "label": "Убой животных"},
        {"id": "hide_processing", "label": "Обработка шкур и шерсти"},
        {"id": "animal_carcass_disposal", "label": "Утилизация туш животных"},
        {"id": "wild_animal_contact", "label": "Контакт с дикими животными"},
        {"id": "rodent_control", "label": "Борьба с грызунами"},
        {"id": "sewage_contact", "label": "Контакт со сточными водами"},
        {"id": "pathogen_cultures", "label": "Работа с культурами возбудителей"},
        {"id": "infectious_patient_contact", "label": "Контакт с инфекционными пациентами"},
        {"id": "biological_material", "label": "Работа с биологическим материалом"},
        {"id": "fieldwork_in_forest", "label": "Работа в лесной местности"},
        {"id": "tick_exposure", "label": "Риск контакта с клещами"},
    ],

    "outdoor_activities": [
        {"id": "forest", "label": "Пребывание в лесу"},
        {"id": "hunting", "label": "Охота"},
        {"id": "camping", "label": "Кемпинг и палаточный отдых"},
        {"id": "fishing", "label": "Рыбалка"},
        {"id": "hiking", "label": "Походы"},
        {"id": "agricultural_work", "label": "Работы на сельскохозяйственных территориях"},
    ],

    "animal_contacts": [
        {"id": "wild_animals", "label": "Дикие животные"},
        {"id": "rodents", "label": "Грызуны"},
        {"id": "livestock", "label": "Сельскохозяйственные животные"},
        {"id": "pets", "label": "Домашние животные"},
        {"id": "ticks", "label": "Клещи"},
        {"id": "mosquitoes", "label": "Комары"},
    ],

    "contact_diseases": [
        {"id": "measles", "label": "Корь"},
        {"id": "hepatitis_a", "label": "Гепатит A"},
        {"id": "hepatitis_b", "label": "Гепатит B"},
        {"id": "diphtheria", "label": "Дифтерия"},
        {"id": "meningococcal", "label": "Менингококковая инфекция"},
        {"id": "polio", "label": "Полиомиелит"},
        {"id": "varicella", "label": "Ветряная оспа"},
        {"id": "rabies", "label": "Бешенство"},
        {"id": "other", "label": "Другая инфекция"},
    ],

    "medical_risk_factors": [
        {"id": "chronic_lung_disease", "label": "Хронические заболевания лёгких"},
        {"id": "cardiovascular_disease", "label": "Сердечно-сосудистые заболевания"},
        {"id": "diabetes", "label": "Сахарный диабет"},
        {"id": "obesity", "label": "Ожирение"},
        {"id": "immunodeficiency", "label": "Иммунодефицитные состояния"},
        {"id": "hiv", "label": "ВИЧ-инфекция"},
        {"id": "cancer", "label": "Онкологические заболевания"},
        {"id": "autoimmune_disease", "label": "Аутоиммунные заболевания"},
        {"id": "chronic_kidney_disease", "label": "Хронические заболевания почек"},
        {"id": "chronic_liver_disease", "label": "Хронические заболевания печени"},
        {"id": "asplenia", "label": "Отсутствие или нарушение функции селезёнки"},
        {"id": "organ_transplant", "label": "Трансплантация органов"},
    ],

    "past_infections": [
        {"id": "hepatitis_a", "label": "Гепатит A"},
        {"id": "hepatitis_b", "label": "Гепатит B"},
        {"id": "measles", "label": "Корь"},
        {"id": "varicella", "label": "Ветряная оспа"},
        {"id": "mumps", "label": "Эпидемический паротит"},
        {"id": "rubella", "label": "Краснуха"},
        {"id": "pertussis", "label": "Коклюш"},
        {"id": "tuberculosis", "label": "Туберкулёз"},
        {"id": "other", "label": "Другая инфекция"},
    ],

    "known_vaccinations": [
        {"id": "hepatitis_b", "label": "Гепатит B"},
        {"id": "tetanus", "label": "Столбняк"},
        {"id": "diphtheria", "label": "Дифтерия"},
        {"id": "measles", "label": "Корь"},
        {"id": "mumps", "label": "Паротит"},
        {"id": "rubella", "label": "Краснуха"},
        {"id": "polio", "label": "Полиомиелит"},
        {"id": "influenza", "label": "Грипп"},
        {"id": "pneumococcus", "label": "Пневмококковая инфекция"},
        {"id": "tick_borne_encephalitis", "label": "Клещевой энцефалит"},
        {"id": "covid_19", "label": "COVID-19"},
    ],
}


def get_epidemic_risk_options() -> dict:
    """Возвращает все справочники анкеты."""
    return EPIDEMIC_RISK_OPTIONS


def get_epidemic_risk_option_ids(category: str) -> set[str]:
    """Возвращает допустимые ID для указанной категории."""
    options = EPIDEMIC_RISK_OPTIONS.get(category, [])
    return {item["id"] for item in options}
