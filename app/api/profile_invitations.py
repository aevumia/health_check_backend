
import hashlib
import secrets

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.security import get_current_user

from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.profile_access import ProfileAccess
from app.models.profile_invitation import ProfileInvitation

from app.schemas.profile_invitation import (
    ProfileInvitationCreate,
    ProfileInvitationAccept,
    ProfileInvitationResponse,
    ProfileInvitationCreatedResponse,
    ProfileAccessResponse,
)


router = APIRouter(
    tags=["Семейный доступ"],
)


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def get_owned_profile(
    profile_id: UUID,
    current_user: User,
    db: Session,
) -> HealthProfile:
    profile = db.scalar(
        select(HealthProfile)
        .join(
            ProfileAccess,
            ProfileAccess.profile_id == HealthProfile.id,
        )
        .where(
            HealthProfile.id == profile_id,
            ProfileAccess.user_id == current_user.id,
            ProfileAccess.role == "owner",
        )
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Профиль не найден или вы не являетесь его владельцем",
        )

    return profile


# --------------------------------------------------
# СОЗДАНИЕ ПРИГЛАШЕНИЯ
# --------------------------------------------------

@router.post(
    "/profiles/{profile_id}/invitations",
    response_model=ProfileInvitationCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    profile_id: UUID,
    data: ProfileInvitationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_profile(profile_id, current_user, db)

    invited_email = str(data.invited_email).strip().lower()

    if invited_email == current_user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя пригласить самого себя",
        )

    now = datetime.now(timezone.utc)

    # Проверяем, не имеет ли пользователь уже доступ.
    invited_user = db.scalar(
        select(User).where(
            User.email == invited_email,
        )
    )

    if invited_user:
        existing_access = db.scalar(
            select(ProfileAccess).where(
                ProfileAccess.profile_id == profile_id,
                ProfileAccess.user_id == invited_user.id,
            )
        )

        if existing_access:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="У пользователя уже есть доступ к этому профилю",
            )

    # Не разрешаем создавать несколько активных приглашений
    # на один профиль и один email.
    existing_invitation = db.scalar(
        select(ProfileInvitation).where(
            ProfileInvitation.profile_id == profile_id,
            ProfileInvitation.invited_email == invited_email,
            ProfileInvitation.accepted_at.is_(None),
            ProfileInvitation.revoked_at.is_(None),
            ProfileInvitation.expires_at > now,
        )
    )

    if existing_invitation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Для этого email уже существует активное приглашение",
        )

    # Создаём случайный одноразовый токен.
    token = secrets.token_urlsafe(32)

    invitation = ProfileInvitation(
        profile_id=profile_id,
        invited_email=invited_email,
        role=data.role,
        token_hash=hash_invitation_token(token),
        created_by_user_id=current_user.id,
        expires_at=now + timedelta(
            hours=data.expires_in_hours
        ),
    )

    db.add(invitation)
    db.commit()
    db.refresh(invitation)

    response = ProfileInvitationCreatedResponse(
        **ProfileInvitationResponse.model_validate(
            invitation
        ).model_dump(),
        token=token,
    )

    return response


# --------------------------------------------------
# СПИСОК ПРИГЛАШЕНИЙ
# --------------------------------------------------

@router.get(
    "/profiles/{profile_id}/invitations",
    response_model=list[ProfileInvitationResponse],
)
def get_invitations(
    profile_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_profile(profile_id, current_user, db)

    invitations = db.scalars(
        select(ProfileInvitation)
        .where(
            ProfileInvitation.profile_id == profile_id,
        )
        .order_by(
            ProfileInvitation.created_at.desc()
        )
    ).all()

    return invitations


# --------------------------------------------------
# ПРИНЯТИЕ ПРИГЛАШЕНИЯ
# --------------------------------------------------

@router.post(
    "/invitations/accept",
    response_model=ProfileAccessResponse,
)
def accept_invitation(
    data: ProfileInvitationAccept,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Сначала подтвердите адрес электронной почты",
        )

    token_hash = hash_invitation_token(data.token)

    # Блокируем запись на время принятия приглашения,
    # чтобы один токен нельзя было принять дважды одновременно.
    invitation = db.scalar(
        select(ProfileInvitation)
        .where(
            ProfileInvitation.token_hash == token_hash,
        )
        .with_for_update()
    )

    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Приглашение не найдено",
        )

    now = datetime.now(timezone.utc)

    if invitation.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Приглашение уже использовано",
        )

    if invitation.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Приглашение отменено",
        )

    if invitation.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Срок действия приглашения истёк",
        )

    if invitation.invited_email.lower() != current_user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Приглашение предназначено для другого email",
        )

    # Проверяем, что пригласивший пользователь
    # всё ещё является владельцем профиля.
    inviter_access = db.scalar(
        select(ProfileAccess).where(
            ProfileAccess.profile_id == invitation.profile_id,
            ProfileAccess.user_id == invitation.created_by_user_id,
            ProfileAccess.role == "owner",
        )
    )

    if inviter_access is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Пригласивший пользователь больше не является владельцем профиля",
        )

    existing_access = db.scalar(
        select(ProfileAccess).where(
            ProfileAccess.profile_id == invitation.profile_id,
            ProfileAccess.user_id == current_user.id,
        )
    )

    if existing_access:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="У вас уже есть доступ к этому профилю",
        )

    # Выдаём доступ.
    access = ProfileAccess(
        user_id=current_user.id,
        profile_id=invitation.profile_id,
        role=invitation.role,
    )

    invitation.accepted_at = now

    db.add(access)
    db.commit()
    db.refresh(access)

    return access


# --------------------------------------------------
# ОТМЕНА ПРИГЛАШЕНИЯ
# --------------------------------------------------

@router.delete(
    "/profiles/{profile_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_invitation(
    profile_id: UUID,
    invitation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_profile(profile_id, current_user, db)

    invitation = db.scalar(
        select(ProfileInvitation)
        .where(
            ProfileInvitation.id == invitation_id,
            ProfileInvitation.profile_id == profile_id,
        )
    )

    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Приглашение не найдено",
        )

    if invitation.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Приглашение уже принято",
        )

    if invitation.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Приглашение уже отменено",
        )

    invitation.revoked_at = datetime.now(timezone.utc)

    db.commit()

    return None


# --------------------------------------------------
# ОТЗЫВ ДОСТУПА
# --------------------------------------------------

@router.delete(
    "/profiles/{profile_id}/access/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_profile_access(
    profile_id: UUID,
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_profile(profile_id, current_user, db)

    access = db.scalar(
        select(ProfileAccess).where(
            ProfileAccess.profile_id == profile_id,
            ProfileAccess.user_id == user_id,
        )
    )

    if access is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Доступ пользователя не найден",
        )

    if access.role == "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нельзя отозвать доступ владельца профиля",
        )

    db.delete(access)
    db.commit()

    return None
