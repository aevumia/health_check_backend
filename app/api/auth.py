
import hashlib
import logging
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.limiter import limiter
from app.core.config import settings
from app.core.email import send_email
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

from app.db.session import get_db

from app.models.user import User
from app.models.email_token import EmailToken

from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
    EmailVerificationRequest,
    EmailVerificationResend,
    PasswordResetRequest,
    PasswordResetConfirm,
    MessageResponse,
)


logger = logging.getLogger(__name__)
_DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_urlsafe(32)
)

router = APIRouter(
    prefix="/auth",
    tags=["Авторизация"],
)


# =====================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# =====================================================

def _hash_token(token: str) -> str:
    """Возвращает SHA-256 хеш токена."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _create_and_send_email_token(
    db: Session,
    user: User,
    purpose: str,
) -> None:
    """Создаёт одноразовый токен и отправляет письмо."""

    now = datetime.now(timezone.utc)

    if purpose == "verification":
        expires_at = now + timedelta(
            hours=settings.email_verification_expire_hours
        )

        subject = "Подтверждение электронной почты — Health Check"

        message = (
            "Здравствуйте!\n\n"
            "Для подтверждения электронной почты используйте токен:\n\n"
        )

    elif purpose == "password_reset":
        expires_at = now + timedelta(
            minutes=settings.password_reset_expire_minutes
        )

        subject = "Восстановление пароля — Health Check"

        message = (
            "Здравствуйте!\n\n"
            "Для восстановления пароля используйте токен:\n\n"
        )

    else:
        raise ValueError("Неизвестное назначение токена")

    try:
        # Аннулируем предыдущие неиспользованные токены.
        previous_tokens = db.scalars(
            select(EmailToken).where(
                EmailToken.user_id == user.id,
                EmailToken.purpose == purpose,
                EmailToken.used_at.is_(None),
            )
        ).all()

        for previous_token in previous_tokens:
            previous_token.used_at = now

        # Генерируем новый случайный токен.
        raw_token = secrets.token_urlsafe(32)

        email_token = EmailToken(
            user_id=user.id,
            token_hash=_hash_token(raw_token),
            purpose=purpose,
            expires_at=expires_at,
        )

        db.add(email_token)

        # Сохраняем токен до отправки письма.
        db.commit()

    except Exception:
        db.rollback()

        logger.exception(
            "Failed to create email token: purpose=%s user_id=%s",
            purpose,
            user.id,
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Не удалось обработать запрос. Попробуйте позже.",
        )

    try:
        send_email(
            to_email=user.email,
            subject=subject,
            body=(
                message
                + raw_token
                + "\n\n"
                + f"Срок действия: {expires_at.strftime('%d.%m.%Y %H:%M UTC')}.\n"
                + "Если вы не запрашивали это действие, проигнорируйте письмо."
            ),
        )

    except Exception:
        logger.exception(
            "Failed to send email: purpose=%s user_id=%s",
            purpose,
            user.id,
        )

        # Аннулируем токен, который не удалось доставить.
        try:
            email_token.used_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception(
                "Failed to invalidate undelivered email token: user_id=%s",
                user.id,
            )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Не удалось отправить письмо. Попробуйте позже.",
        )


def _get_credentials_exception() -> HTTPException:
    """Универсальная ошибка авторизации."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Неверный email или пароль",
    )


# =====================================================
# РЕГИСТРАЦИЯ
# =====================================================

@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/hour")
def register(
    request: Request,
    data: UserRegister,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким email уже существует",
        )

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        is_active=True,
        email_verified=False,
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким email уже существует",
        )

    # Отправляем письмо подтверждения.
    _create_and_send_email_token(
        db=db,
        user=user,
        purpose="verification",
    )

    access_token = create_access_token(
        user.id,
        user.token_version,
    )

    return TokenResponse(
        access_token=access_token,
        user=user,
    )


# =====================================================
# АВТОРИЗАЦИЯ
# =====================================================

@router.post(
    "/login",
    response_model=TokenResponse,
)
@limiter.limit("5/minute")
def login(
    request: Request,
    data: UserLogin,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    user = db.scalar(
        select(User)
        .where(User.email == email)
        .with_for_update()
    )

    credentials_exception = _get_credentials_exception()

    # Если пользователь не найден, выполняем фиктивную
    # проверку пароля, чтобы уменьшить разницу во времени.
    if user is None:
        verify_password(
            data.password,
            _DUMMY_PASSWORD_HASH,
        )
        raise credentials_exception

    if not user.is_active:
        raise credentials_exception

    now = datetime.now(timezone.utc)

    # Проверяем временную блокировку.
    if user.locked_until is not None:

        if user.locked_until > now:
            raise credentials_exception

        user.failed_login_attempts = 0
        user.locked_until = None

    # Проверяем пароль.
    if not verify_password(
        data.password,
        user.password_hash,
    ):
        user.failed_login_attempts += 1

        # Пять неудачных попыток — блокировка на 15 минут.
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)

        db.commit()

        raise credentials_exception

    # Успешный вход — сбрасываем счётчик.
    user.failed_login_attempts = 0
    user.locked_until = None

    db.commit()

    access_token = create_access_token(
        user.id,
        user.token_version,
    )

    return TokenResponse(
        access_token=access_token,
        user=user,
    )


# =====================================================
# ТЕКУЩИЙ ПОЛЬЗОВАТЕЛЬ
# =====================================================

@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


# =====================================================
# ВЫХОД ИЗ АККАУНТА
# =====================================================

@router.post(
    "/logout",
    response_model=MessageResponse,
)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Отзываем все активные JWT пользователя.
    current_user.token_version += 1

    db.commit()

    return MessageResponse(
        message="Выход выполнен. Все активные сессии завершены.",
    )


# =====================================================
# ПОДТВЕРЖДЕНИЕ ЭЛЕКТРОННОЙ ПОЧТЫ
# =====================================================

@router.post(
    "/verify-email",
    response_model=MessageResponse,
)
@limiter.limit("10/minute")
def verify_email(
    request: Request,
    data: EmailVerificationRequest,
    db: Session = Depends(get_db),
):
    token_hash = _hash_token(data.token)

    email_token = db.scalar(
        select(EmailToken)
        .where(
            EmailToken.token_hash == token_hash,
            EmailToken.purpose == "verification",
        )
        .with_for_update()
    )

    now = datetime.now(timezone.utc)

    if (
        email_token is None
        or email_token.used_at is not None
        or email_token.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Токен недействителен или срок его действия истёк",
        )

    user = db.get(User, email_token.user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не удалось подтвердить электронную почту",
        )

    user.email_verified = True
    email_token.used_at = now

    db.commit()

    return MessageResponse(
        message="Электронная почта успешно подтверждена",
    )


# =====================================================
# ПОВТОРНАЯ ОТПРАВКА ПИСЬМА ПОДТВЕРЖДЕНИЯ
# =====================================================

@router.post(
    "/resend-verification",
    response_model=MessageResponse,
)
@limiter.limit("3/hour")
def resend_verification(
    request: Request,
    data: EmailVerificationResend,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user and user.is_active and not user.email_verified:
        _create_and_send_email_token(
            db=db,
            user=user,
            purpose="verification",
        )

    return MessageResponse(
        message=(
            "Если аккаунт существует и почта ещё не подтверждена, "
            "письмо будет отправлено."
        ),
    )


# =====================================================
# ЗАПРОС НА ВОССТАНОВЛЕНИЕ ПАРОЛЯ
# =====================================================

@router.post(
    "/password-reset/request",
    response_model=MessageResponse,
)
@limiter.limit("3/hour")
def request_password_reset(
    request: Request,
    data: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user and user.is_active:
        _create_and_send_email_token(
            db=db,
            user=user,
            purpose="password_reset",
        )

    return MessageResponse(
        message=(
            "Если аккаунт с таким email существует, "
            "инструкция по восстановлению пароля будет отправлена."
        ),
    )


# =====================================================
# ПОДТВЕРЖДЕНИЕ СБРОСА ПАРОЛЯ
# =====================================================

@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
)
@limiter.limit("5/minute")
def confirm_password_reset(
    request: Request,
    data: PasswordResetConfirm,
    db: Session = Depends(get_db),
):
    token_hash = _hash_token(data.token)

    email_token = db.scalar(
        select(EmailToken)
        .where(
            EmailToken.token_hash == token_hash,
            EmailToken.purpose == "password_reset",
        )
        .with_for_update()
    )

    now = datetime.now(timezone.utc)

    if (
        email_token is None
        or email_token.used_at is not None
        or email_token.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Токен недействителен или срок его действия истёк",
        )

    user = db.get(User, email_token.user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Невозможно восстановить пароль этого аккаунта",
        )

    # Устанавливаем новый пароль.
    user.password_hash = hash_password(data.new_password)

    # Отзываем все существующие JWT.
    user.token_version += 1

    # Сбрасываем блокировку входа.
    user.failed_login_attempts = 0
    user.locked_until = None

    # Помечаем использованный токен.
    email_token.used_at = now

    # Аннулируем остальные токены восстановления пароля.
    other_tokens = db.scalars(
        select(EmailToken).where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == "password_reset",
            EmailToken.id != email_token.id,
            EmailToken.used_at.is_(None),
        )
    ).all()

    for other_token in other_tokens:
        other_token.used_at = now

    db.commit()

    return MessageResponse(
        message="Пароль успешно изменён",
    )
