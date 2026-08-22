# ==========================================================================
# AUTH ROUTES — no email dependencies
# ==========================================================================
from __future__ import annotations
from fastapi import APIRouter, Response, Request, Cookie
from app.api.dependencies import DB, CurrentUser
from app.core.security import COOKIE_ACCESS, COOKIE_REFRESH, cookie_kwargs
from app.core.config import settings
from app.core.limiter import limiter
from app.schemas.auth import (
    SignupRequest, LoginRequest, ForgotPasswordRequest,
    ResetPasswordRequest, ProfileUpdateRequest, ChangePasswordRequest,
)
from app.services.auth import AuthService
from app.core.exceptions import ValidationError

router = APIRouter(prefix="/auth", tags=["auth"])

_SECURE = settings.APP_ENV == "production"


def _set_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    kw = cookie_kwargs(secure=_SECURE)
    response.set_cookie(COOKIE_ACCESS, access_token, max_age=settings.JWT_ACCESS_EXPIRE_MINUTES * 60, **kw)
    response.set_cookie(COOKIE_REFRESH, refresh_token, max_age=settings.JWT_REFRESH_EXPIRE_DAYS * 86400, **kw)


@router.post("/signup", status_code=201)
@limiter.limit(settings.RATE_LIMIT_SIGNUP)
async def signup(request: Request, body: SignupRequest, db: DB):
    svc = AuthService(db)
    result = await svc.signup(
        name=body.name, email=body.email, password=body.password,
        telegram_username=body.telegram_username, company=body.company,
    )
    return {"success": True, "data": {"user_id": result["user_id"],
            "message": "Account created successfully. You can now log in."}}


@router.post("/login")
@limiter.limit(settings.RATE_LIMIT_LOGIN)
async def login(request: Request, body: LoginRequest, response: Response, db: DB):
    svc = AuthService(db)
    result = await svc.login(email=body.email, password=body.password)
    _set_cookies(response, result["access_token"], result["refresh_token"])
    return {"success": True, "data": {"user_id": result["user_id"], "role": result["role"]}}


@router.post("/logout")
async def logout(response: Response, db: DB,
                 refresh_token: str | None = Cookie(default=None, alias=COOKIE_REFRESH)):
    if refresh_token:
        await AuthService(db).logout(refresh_token)
    response.delete_cookie(COOKIE_ACCESS)
    response.delete_cookie(COOKIE_REFRESH)
    return {"success": True, "data": {"message": "Logged out successfully."}}


@router.post("/refresh")
async def refresh(response: Response, db: DB,
                  refresh_token: str | None = Cookie(default=None, alias=COOKIE_REFRESH)):
    if not refresh_token:
        from app.core.exceptions import UnauthorizedError
        raise UnauthorizedError("No refresh token.")
    result = await AuthService(db).refresh(refresh_token)
    kw = cookie_kwargs(secure=_SECURE)
    response.set_cookie(COOKIE_ACCESS, result["access_token"], max_age=settings.JWT_ACCESS_EXPIRE_MINUTES * 60, **kw)
    return {"success": True, "data": {"user_id": result["user_id"], "role": result["role"]}}


@router.get("/me")
async def me(user_id: CurrentUser, db: DB):
    svc = AuthService(db)
    user = await svc.get_current_user(user_id)
    return {"success": True, "data": user}


@router.put("/profile")
async def update_profile(body: ProfileUpdateRequest, user_id: CurrentUser, db: DB):
    svc = AuthService(db)
    user = await svc.update_profile(user_id, body.model_dump(exclude_unset=True, by_alias=False))
    return {"success": True, "data": user}


@router.post("/change-password")
async def change_password(body: ChangePasswordRequest, user_id: CurrentUser, db: DB):
    await AuthService(db).change_password(user_id, body.current_password, body.new_password)
    return {"success": True, "data": {"message": "Password changed successfully."}}


@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, db: DB):
    # Without email: just return success; token could be delivered via Telegram or manual
    await AuthService(db).forgot_password(body.email)
    return {"success": True, "data": {"message": "If this email is registered, you will receive reset instructions."}}


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: DB):
    await AuthService(db).reset_password(body.token, body.password)
    return {"success": True, "data": {"message": "Password reset successfully."}}
