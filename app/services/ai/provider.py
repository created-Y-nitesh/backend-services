# ==========================================================================
# AI PROVIDER — Gemini 2.0 Flash via REST API
# ==========================================================================
from __future__ import annotations
import json
import logging
from typing import AsyncGenerator

import httpx

from app.core.config import settings
from app.services.ai.base import BaseAIProvider

logger = logging.getLogger(__name__)

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(BaseAIProvider):
    def _model_url(self, stream: bool = False) -> str:
        action = "streamGenerateContent" if stream else "generateContent"
        return f"{GEMINI_BASE}/{settings.GEMINI_MODEL}:{action}?key={settings.GEMINI_API_KEY}"

    def _build_payload(self, messages: list[dict], system: str = "") -> dict:
        contents = []
        if system:
            # Gemini uses systemInstruction for system prompt
            pass  # handled separately

        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": settings.GEMINI_MAX_TOKENS,
                "temperature": settings.GEMINI_TEMPERATURE,
            },
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        return payload

    async def chat(self, messages: list[dict], system: str = "", tools: list[dict] = []) -> str:
        payload = self._build_payload(messages, system)
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(self._model_url(), json=payload)
            r.raise_for_status()
            data = r.json()
            # Extract text from candidates
            try:
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError):
                logger.error("Unexpected Gemini response: %s", data)
                return "I'm having trouble generating a response right now."

    async def stream_chat(self, messages: list[dict], system: str = "") -> AsyncGenerator[str, None]:
        payload = self._build_payload(messages, system)
        async with httpx.AsyncClient(timeout=60) as c:
            async with c.stream("POST", self._model_url(stream=True), json=payload) as resp:
                buffer = ""
                async for chunk in resp.aiter_text():
                    buffer += chunk
                    # Gemini streams newline-delimited JSON arrays
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.strip().lstrip(",").lstrip("[").rstrip("]")
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                            text = obj["candidates"][0]["content"]["parts"][0]["text"]
                            if text:
                                yield text
                        except Exception:
                            pass


def get_ai_provider() -> BaseAIProvider:
    if settings.GEMINI_API_KEY:
        return GeminiProvider()
    raise ValueError("GEMINI_API_KEY not configured.")
