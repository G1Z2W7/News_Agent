from abc import ABC, abstractmethod
from uuid import uuid4


class BaseSessionStore(ABC):
    @abstractmethod
    async def get_or_create_session(
            self,
            session_id: str | None,
            user_id: int | None = None,
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    async def get_messages(self, session_id: str) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    async def append_message(self, session_id: str, role: str, content: str):
        raise NotImplementedError

    @abstractmethod
    async def replace_messages(self, session_id: str, messages: list[dict]):
        """Deprecated: messages are no longer deleted. Kept for interface compatibility."""
        raise NotImplementedError

    @abstractmethod
    async def get_summary(self, session_id: str) -> str:
        raise NotImplementedError

    @abstractmethod
    async def set_summary(self, session_id: str, summary: str):
        raise NotImplementedError

    @abstractmethod
    async def get_summarized_count(self, session_id: str) -> int:
        raise NotImplementedError

    @abstractmethod
    async def set_summarized_count(self, session_id: str, count: int):
        raise NotImplementedError


class InMemorySessionStore(BaseSessionStore):
    def __init__(self):
        self._messages: dict[str, list[dict]] = {}
        self._summaries: dict[str, str] = {}
        self._summarized_counts: dict[str, int] = {}

    async def create_session(self) -> str:
        session_id = uuid4().hex
        self._messages[session_id] = []
        self._summaries[session_id] = ""
        return session_id

    async def get_or_create_session(
            self,
            session_id: str | None,
            user_id: int | None = None,
    ) -> str:
        if session_id and session_id in self._messages:
            return session_id
        return await self.create_session()

    async def get_messages(self, session_id: str) -> list[dict]:
        return list(self._messages.get(session_id, []))

    async def append_message(self, session_id: str, role: str, content: str):
        self._messages.setdefault(session_id, []).append(
            {
                "role": role,
                "content": content,
            }
        )

    async def replace_messages(self, session_id: str, messages: list[dict]):
        self._messages[session_id] = messages

    async def get_summary(self, session_id: str) -> str:
        return self._summaries.get(session_id, "")

    async def set_summary(self, session_id: str, summary: str):
        self._summaries[session_id] = summary

    async def get_summarized_count(self, session_id: str) -> int:
        return self._summarized_counts.get(session_id, 0)

    async def set_summarized_count(self, session_id: str, count: int):
        self._summarized_counts[session_id] = count