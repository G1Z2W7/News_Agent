"""
- 先抽象统一接口
- 后续可以换真实模型实现
- Service 只依赖抽象，不依赖具体厂商
"""

from abc import ABC, abstractmethod
from typing import Any


class BaseLLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def chat(
        self,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
        multimodal_context: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def summarize_messages(
        self,
        existing_summary: str,
        messages: list[dict],
    ) -> str:
        raise NotImplementedError

    async def chat_stream(
        self,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
        multimodal_context: str | None = None,
    ):
        """Yield SSE event tuples: (event_type, payload_dict)."""
        raise NotImplementedError

    @abstractmethod
    async def generate_news_draft(
        self,
        user_message: str,
        current_draft: dict | None = None,
        categories: list[dict] | None = None,
        multimodal_context: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def analyze_image(
        self,
        *,
        user_message: str,
        image_url: str | None = None,
        image_data_url: str | None = None,
        mime_type: str | None = None,
        attachment_name: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def generate_cover_image_prompt(
        self,
        *,
        draft: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def generate_image(
        self,
        *,
        prompt: str,
        size: str = "1024x1024",
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def plan_complex_task(
        self,
        user_message: str,
        context_messages: list[dict],
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def synthesize_complex_task(
        self,
        user_message: str,
        goal: str,
        artifacts: list[dict[str, Any]],
        context_messages: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError
