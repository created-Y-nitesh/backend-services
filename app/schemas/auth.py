from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    # Aliases let the frontend send either snake_case or the camelCase
    # names used in frontend/js/pages/signup.js (fullName, telegramUsername)
    # without the API surface splitting into two conventions.
    model_config = {"populate_by_name": True}

    name: str = Field(alias="fullName")
    email: EmailStr
    password: str
    confirm_password: Optional[str] = Field(default=None, alias="confirmPassword")
    telegram_username: Optional[str] = Field(default=None, alias="telegramUsername")
    company: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: Optional[str], info) -> Optional[str]:
        # Optional: the frontend already validates the match client-side
        # before submit. If the caller does send it, enforce it server-side.
        if v is not None and "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v

    @field_validator("name")
    @classmethod
    def name_length(cls, v: str) -> str:
        if len(v.strip()) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return v.strip()


class ProfileUpdateRequest(BaseModel):
    model_config = {"populate_by_name": True}

    name: Optional[str] = Field(default=None, alias="fullName")
    telegram_username: Optional[str] = Field(default=None, alias="telegramUsername")
    company: Optional[str] = None
    country: Optional[str] = None
    phone: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    model_config = {"populate_by_name": True}

    current_password: str = Field(alias="currentPassword")
    new_password: str = Field(alias="newPassword")

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str
    confirm_password: str

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str


class UserPublicSchema(BaseModel):
    id: str
    name: str
    email: str
    role: str
    telegram_username: Optional[str] = None
    company: Optional[str] = None
    avatar_url: Optional[str] = None
    is_verified: bool
    created_at: str
