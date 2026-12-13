
from fastapi import APIRouter, HTTPException, Query

from app.data.examination_directory import (
    EXAMINATION_DIRECTORY,
    get_examination_directory,
)


router = APIRouter(
    prefix="/examination-catalog",
    tags=["Каталог обследований"],
)


@router.get("/")
def get_examination_catalog(
    category: str | None = Query(default=None),
):
    """Возвращает общий каталог обследований."""

    if category:
        available_categories = {
            item["category"]
            for item in EXAMINATION_DIRECTORY
        }

        if category not in available_categories:
            raise HTTPException(
                status_code=400,
                detail="Неизвестная категория обследований.",
            )

    items = get_examination_directory(category)

    return {
        "status": "success",
        "count": len(items),
        "categories": [
            "Анализы",
            "Врачи",
            "Инструментальная диагностика",
            "Профилактические осмотры",
        ],
        "items": items,
    }
