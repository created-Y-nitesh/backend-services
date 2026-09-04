# ==========================================================================
# AUTH ROUTES — no email dependencies
# ==========================================================================
from __future__ import annotations
from typing import Optional

from fastapi import APIRouter, Response, Request, Cookie, Body
from pydantic import BaseModel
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

class RefreshRequest(BaseModel):
    """The refresh token normally travels in an HttpOnly cookie. Browsers
    that block third-party cookies (Safari by default, Chrome increasingly)
    never send it, since the frontend and this API are on different
    domains — so it may also be posted in the body."""
    refresh_token: Optional[str] = None


def _set_cookies(response: Response, access_token: str, refresh_token: str | None = None) -> None:
    kw = cookie_kwargs()
    response.set_cookie(COOKIE_ACCESS, access_token,
                        max_age=settings.JWT_ACCESS_EXPIRE_MINUTES * 60, **kw)
    if refresh_token is not None:
        response.set_cookie(COOKIE_REFRESH, refresh_token,
                            max_age=settings.JWT_REFRESH_EXPIRE_DAYS * 86400, **kw)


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
    # The tokens are also returned in the body so the frontend can fall back
    # to `Authorization: Bearer` when the cross-site cookie is blocked.
    return {"success": True, "data": {
        "user_id": result["user_id"],
        "role": result["role"],
        "access_token": result["access_token"],
        "refresh_token": result["refresh_token"],
        "token_type": "bearer",
        "expires_in": settings.JWT_ACCESS_EXPIRE_MINUTES * 60,
    }}


@router.post("/logout")
async def logout(response: Response, db: DB,
                 body: RefreshRequest | None = Body(default=None),
                 refresh_token: str | None = Cookie(default=None, alias=COOKIE_REFRESH)):
    token = refresh_token or (body.refresh_token if body else None)
    if token:
        await AuthService(db).logout(token)
    # delete_cookie must repeat the attributes the cookie was set with
    # (path/samesite/secure) or the browser keeps the original cookie.
    kw = cookie_kwargs()
    kw.pop("httponly", None)
    response.delete_cookie(COOKIE_ACCESS, **kw)
    response.delete_cookie(COOKIE_REFRESH, **kw)
    return {"success": True, "data": {"message": "Logged out successfully."}}


@router.post("/refresh")
async def refresh(response: Response, db: DB,
                  body: RefreshRequest | None = Body(default=None),
                  refresh_token: str | None = Cookie(default=None, alias=COOKIE_REFRESH)):
    token = refresh_token or (body.refresh_token if body else None)
    if not token:
        from app.core.exceptions import UnauthorizedError
        raise UnauthorizedError("No refresh token.")
    result = await AuthService(db).refresh(token)
    _set_cookies(response, result["access_token"])
    return {"success": True, "data": {
        "user_id": result["user_id"],
        "role": result["role"],
        "access_token": result["access_token"],
        "token_type": "bearer",
        "expires_in": settings.JWT_ACCESS_EXPIRE_MINUTES * 60,
    }}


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
