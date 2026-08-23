# ==========================================================================
# CONFIG — Centralised settings
# ==========================================================================
from __future__ import annotations
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ── App ──────────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    APP_NAME: str = "Nitesh Digital Studio API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # ── MongoDB ───────────────────────────────────────────────────────────────
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DATABASE: str = "nitesh_studio"

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_SECRET: str = "CHANGE_THIS_IN_PRODUCTION"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_EXPIRE_DAYS: int = 30

    # ── CORS / Domains ────────────────────────────────────────────────────────
    FRONTEND_URL: str = "https://tech-by-niteshh.xo.je"
    ADMIN_URL: str = "https://admin.tech-by-niteshh.xo.je"
    # Comma-separated list of allowed CORS origins
    ALLOWED_ORIGINS: str = (
        "https://tech-by-niteshh.xo.je,"
        "https://admin.tech-by-niteshh.xo.je,"
        "http://localhost:5500,"
        "http://127.0.0.1:5500"
    )

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    # ── Google Apps Script ────────────────────────────────────────────────────
    GOOGLE_APPS_SCRIPT_URL: str = ""
    GOOGLE_APPS_SCRIPT_SECRET: str = ""

    # ── Telegram ──────────────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ADMIN_CHAT_ID: str = ""

    # ── Gemini AI ─────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_MAX_TOKENS: int = 1024
    GEMINI_TEMPERATURE: float = 0.7

    # ── Payment ───────────────────────────────────────────────────────────────
    PAYMENT_PROVIDER: str = "razorpay"
    PAYMENT_PUBLIC_KEY: str = ""
    PAYMENT_SECRET_KEY: str = ""
    PAYMENT_WEBHOOK_SECRET: str = ""

    # ── Rate limits ───────────────────────────────────────────────────────────
    RATE_LIMIT_LOGIN: str = "10/minute"
    RATE_LIMIT_SIGNUP: str = "5/minute"
    RATE_LIMIT_CONTACT: str = "5/minute"
    RATE_LIMIT_AI: str = "30/minute"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
