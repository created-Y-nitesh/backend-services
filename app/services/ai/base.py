from __future__ import annotations
from abc import ABC, abstractmethod
from typing import AsyncGenerator


class BaseAIProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict], system: str = "", tools: list[dict] = []) -> str:
        ...

    @abstractmethod
    async def stream_chat(self, messages: list[dict], system: str = "") -> AsyncGenerator[str, None]:
        ...
