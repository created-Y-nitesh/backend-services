# ==========================================================================
# CONFIG — Centralised settings via pydantic-settings
# ==========================================================================
from __future__ import annotations
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── App ──────────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    APP_NAME: str = "Nitesh Digital Studio API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # ── MongoDB ───────────────────────────────────────────────────────────────
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DATABASE: str = "nitesh_studio"

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_SECRET: str = "CHANGE_THIS_IN_PRODUCTION_USE_openssl_rand_hex_64"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_EXPIRE_DAYS: int = 30

    # ── CORS ──────────────────────────────────────────────────────────────────
    # This one API serves two separate browser origins: the public site and
    # the admin console, each deployed to its own host. Both must be listed,
    # because allow_credentials=True forbids the "*" wildcard.
    FRONTEND_URL: str = "http://localhost:3000"
    ADMIN_URL: str = ""
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5500"

    # Cookies. The frontend and the API are on different domains, so the
    # auth cookie is a third-party cookie: SameSite=Lax would never be sent.
    COOKIE_SAMESITE: str = "none"   # "none" | "lax" | "strict"
    COOKIE_SECURE: bool = True

    @property
    def allowed_origins_list(self) -> List[str]:
        origins = {o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip()}
        # FRONTEND_URL and ADMIN_URL are always allowed without having to be
        # repeated in ALLOWED_ORIGINS — forgetting the admin origin there is
        # otherwise an invisible failure that only shows up as a CORS error
        # in the console once the admin host is live.
        for url in (self.FRONTEND_URL, self.ADMIN_URL):
            if url.strip():
                origins.add(url.strip().rstrip("/"))
        return sorted(origins)

    # ── Google Apps Script ────────────────────────────────────────────────────
    GOOGLE_APPS_SCRIPT_URL: str = ""
    GOOGLE_APPS_SCRIPT_SECRET: str = ""

    # ── Telegram ──────────────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ADMIN_CHAT_ID: str = ""

    # ── Gemini AI ─────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_MAX_TOKENS: int = 1024
    GEMINI_TEMPERATURE: float = 0.7

    # ── Payment ───────────────────────────────────────────────────────────────
    PAYMENT_PROVIDER: str = "razorpay"
    PAYMENT_PUBLIC_KEY: str = ""
    PAYMENT_SECRET_KEY: str = ""
    PAYMENT_WEBHOOK_SECRET: str = ""

    # ── Serverless ────────────────────────────────────────────────────────────
    # Index creation runs ~15 createIndexes commands. On a long-lived server
    # that is a one-off startup cost; on Vercel it would run on every cold
    # start and blow the function timeout, so it is opt-in.
    AUTO_CREATE_INDEXES: bool = False
    MONGO_TIMEOUT_MS: int = 8000

    # ── Rate limits ───────────────────────────────────────────────────────────
    RATE_LIMIT_LOGIN: str = "10/minute"
    RATE_LIMIT_SIGNUP: str = "5/minute"
    RATE_LIMIT_CONTACT: str = "5/minute"
    RATE_LIMIT_AI: str = "30/minute"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
