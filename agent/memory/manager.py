from agent.memory.profile_builder import UserProfileMemoryBuilder
from agent.memory.session_summary import SessionSummaryManager
from utils.config_utils import (
    AGENT_MEMORY_ENABLE_SUMMARY,
    AGENT_MEMORY_ENABLE_PROFILE,
)


class AgentMemoryManager:
    def __init__(self, llm_provider):
        self.llm_provider = llm_provider
        self.summary_manager = SessionSummaryManager()

    async def build_memory_context(
            self,
            session_store,
            session_id: str,
            messages: list[dict],
            db,
            current_user=None,
    ) -> dict:
        summary_text = ""
        profile_text = ""

        if AGENT_MEMORY_ENABLE_SUMMARY:
            summary_text = await session_store.get_summary(session_id)

        if AGENT_MEMORY_ENABLE_PROFILE and current_user:
            profile_builder = UserProfileMemoryBuilder(
                db=db,
                current_user=current_user,
            )
            profile_text = await profile_builder.build_profile_text()

        parts = []
        if summary_text:
            parts.append("[Session Summary]\n" + summary_text)
        if profile_text:
            parts.append("[User Preference Profile]\n" + profile_text)

        return {
            "memory_context": "\n\n".join(parts).strip(),
            "session_summary_used": bool(summary_text),
            "user_profile_used": bool(profile_text),
        }

    async def update_after_reply(
            self,
            session_store,
            session_id: str,
            messages: list[dict],
    ):
        if not AGENT_MEMORY_ENABLE_SUMMARY:
            return

        last_count = await session_store.get_summarized_count(session_id)
        new_messages = messages[last_count:]

        if not self.summary_manager.should_summarize(new_messages):
            return

        messages_to_summarize, _recent = self.summary_manager.split_messages(new_messages)
        if not messages_to_summarize:
            return

        existing_summary = await session_store.get_summary(session_id)
        new_summary = await self.summary_manager.build_summary(
            llm_provider=self.llm_provider,
            existing_summary=existing_summary,
            messages_to_summarize=messages_to_summarize,
        )
        await session_store.set_summary(session_id, new_summary)
        await session_store.set_summarized_count(session_id, last_count + len(messages_to_summarize))