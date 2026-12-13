
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    is_active: bool
    email_verified: bool

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# Подтверждение электронной почты
class EmailVerificationRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)


# Повторная отправка письма подтверждения
class EmailVerificationResend(BaseModel):
    email: EmailStr


# Запрос на восстановление пароля
class PasswordResetRequest(BaseModel):
    email: EmailStr


# Подтверждение сброса пароля
class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


# Универсальный ответ
class MessageResponse(BaseModel):
    message: str
