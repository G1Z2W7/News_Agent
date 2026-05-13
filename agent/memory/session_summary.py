"""
- 判断是否需要生成摘要
- 用 LLM 对较早消息做摘要
"""

from utils.config_utils import (
    AGENT_MEMORY_SUMMARY_TRIGGER_MESSAGES,
    AGENT_MEMORY_RECENT_MESSAGES,
)


class SessionSummaryManager:
    def __init__(self):
        self.trigger_messages = AGENT_MEMORY_SUMMARY_TRIGGER_MESSAGES
        self.recent_messages = AGENT_MEMORY_RECENT_MESSAGES

    def should_summarize(self, messages: list[dict]) -> bool:
        return len(messages) >= self.trigger_messages

    def split_messages(self, messages: list[dict]) -> tuple[list[dict], list[dict]]:
        if len(messages) <= self.recent_messages:
            return messages, []
        return messages[:-self.recent_messages], messages[-self.recent_messages:]

    async def build_summary(
            self,
            llm_provider,
            existing_summary: str,
            messages_to_summarize: list[dict],
    ) -> str:
        if not messages_to_summarize:
            return existing_summary

        return await llm_provider.summarize_messages(
            existing_summary=existing_summary,
            messages=messages_to_summarize,
        )