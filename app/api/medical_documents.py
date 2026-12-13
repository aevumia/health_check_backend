import uuid
from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    Response,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db

from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess
from app.models.medical_document import MedicalDocument

from app.schemas.medical_document import MedicalDocumentResponse


router = APIRouter(
    prefix="/profiles/{profile_id}/documents",
    tags=["Medical Documents"],
)


# --------------------------------------------------
# Настройки файлового хранилища
# --------------------------------------------------

UPLOAD_DIR = Path("uploads/medical_documents")

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

CATEGORIES = {
    "Анализы",
    "Заключения врачей",
    "Обследования",
    "Справки",
    "Прочее",
}


# --------------------------------------------------
# Проверка доступа к профилю
# --------------------------------------------------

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
            detail="Недостаточно прав для изменения документов",
        )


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


def get_document_or_404(
    document_id: UUID,
    profile_id: UUID,
    db: Session,
) -> MedicalDocument:

    document = db.scalar(
        select(MedicalDocument).where(
            MedicalDocument.id == document_id,
            MedicalDocument.profile_id == profile_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Документ не найден",
        )

    return document


# --------------------------------------------------
# Проверка содержимого файла
# --------------------------------------------------

def validate_file_content(
    content: bytes,
    extension: str,
):

    if extension == ".pdf":
        valid = content.startswith(b"%PDF-")

    elif extension in (".jpg", ".jpeg"):
        valid = content.startswith(b"\xff\xd8\xff")

    elif extension == ".png":
        valid = content.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    elif extension == ".webp":
        valid = (
            len(content) >= 12
            and content[:4] == b"RIFF"
            and content[8:12] == b"WEBP"
        )

    else:
        valid = False

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Содержимое файла не соответствует его формату",
        )


# --------------------------------------------------
# GET: список документов
# --------------------------------------------------

@router.get(
    "",
    response_model=list[MedicalDocumentResponse],
)
def get_documents(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    get_profile_access(
        profile_id,
        current_user,
        db,
    )

    get_profile_or_404(profile_id, db)

    documents = db.scalars(
        select(MedicalDocument)
        .where(
            MedicalDocument.profile_id == profile_id
        )
        .order_by(
            MedicalDocument.created_at.desc()
        )
    ).all()

    return documents


# --------------------------------------------------
# POST: загрузка документа
# --------------------------------------------------

@router.post(
    "",
    response_model=MedicalDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    profile_id: UUID,

    title: str = Form(min_length=1, max_length=255),
    category: str = Form(...),
    document_date: date | None = Form(default=None),
    notes: str | None = Form(default=None),

    file: UploadFile = File(...),

    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    access = get_profile_access(
        profile_id,
        current_user,
        db,
    )

    check_edit_permission(access)

    get_profile_or_404(profile_id, db)

    if category not in CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Недопустимая категория документа",
        )

    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Разрешены только PDF, JPG, PNG и WEBP",
        )

    expected_mime_type = ALLOWED_TYPES[extension]

    if file.content_type != expected_mime_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Тип файла не соответствует расширению",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Файл пуст",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Размер файла не должен превышать 10 МБ",
        )

    validate_file_content(
        content,
        extension,
    )

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    storage_key = f"{uuid.uuid4()}{extension}"

    file_path = UPLOAD_DIR / storage_key

    try:
        file_path.write_bytes(content)

        document = MedicalDocument(
            profile_id=profile_id,
            title=title.strip(),
            category=category,
            storage_key=storage_key,
            mime_type=expected_mime_type,
            file_size=len(content),
            document_date=document_date,
            notes=notes,
        )

        db.add(document)
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise

    finally:
        await file.close()

    return document


# --------------------------------------------------
# GET: скачивание документа
# --------------------------------------------------

@router.get(
    "/{document_id}/download",
)
def download_document(
    profile_id: UUID,
    document_id: UUID,

    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    get_profile_access(
        profile_id,
        current_user,
        db,
    )

    document = get_document_or_404(
        document_id,
        profile_id,
        db,
    )

    file_path = UPLOAD_DIR / document.storage_key

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Файл не найден в хранилище",
        )

    extension = file_path.suffix

    return FileResponse(
        path=file_path,
        media_type=document.mime_type or "application/octet-stream",
        filename=f"{document.title}{extension}",
        content_disposition_type="attachment",
    )


# --------------------------------------------------
# DELETE: удаление документа
# --------------------------------------------------

@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    profile_id: UUID,
    document_id: UUID,

    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    access = get_profile_access(
        profile_id,
        current_user,
        db,
    )

    check_edit_permission(access)

    document = get_document_or_404(
        document_id,
        profile_id,
        db,
    )

    file_path = UPLOAD_DIR / document.storage_key

    if file_path.is_file():
        file_path.unlink()

    db.delete(document)
    db.commit()

    if file_path.is_file():
        try:
            file_path.unlink()
        except OSError:
            pass

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )