from typing import Any

from agent.runtime.agent_draft_service import AgentDraftService
from agent.tools.base import BaseAgentTool


class DraftGetCurrentTool(BaseAgentTool):
    name = "draft.get_current"
    description = "Get the current structured publishing draft in this chat session."
    parameters_schema = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    def __init__(self, current_user, session_id: str | None):
        self.current_user = current_user
        self.session_id = session_id
        self.draft_service = AgentDraftService()

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user or not self.session_id:
            raise ValueError("current user and session id are required")

        draft = await self.draft_service.get_current_draft(
            current_user=self.current_user,
            session_id=self.session_id,
        )
        return draft.model_dump(mode="json", by_alias=True) if draft else None


class DraftUpdateTool(BaseAgentTool):
    name = "draft.update"
    description = "Create or update the current structured publishing draft in this chat session."
    read_only = False
    parameters_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"},
            "content": {"type": "string"},
            "image": {"type": "string"},
            "categoryId": {"type": "integer"},
            "sourceNewsId": {"type": "integer"},
            "sourceNewsTitle": {"type": "string"},
            "sourceMode": {
                "type": "string",
                "enum": ["user_material", "rewrite_existing", "template_only"],
            },
            "replace": {"type": "boolean", "default": False},
        },
        "required": [],
    }

    def __init__(self, current_user, session_id: str | None):
        self.current_user = current_user
        self.session_id = session_id
        self.draft_service = AgentDraftService()

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user or not self.session_id:
            raise ValueError("current user and session id are required")

        replace = bool(arguments.get("replace", False))
        patch = {
            key: arguments.get(key)
            for key in ["title", "description", "content", "image", "categoryId", "sourceNewsId", "sourceNewsTitle", "sourceMode"]
            if key in arguments
        }
        draft = await self.draft_service.update_current_draft(
            current_user=self.current_user,
            session_id=self.session_id,
            patch=patch,
            replace=replace,
        )
        return draft.model_dump(mode="json", by_alias=True)


class DraftClearTool(BaseAgentTool):
    name = "draft.clear"
    description = "Clear the current publishing draft in this chat session."
    read_only = False
    parameters_schema = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    def __init__(self, current_user, session_id: str | None):
        self.current_user = current_user
        self.session_id = session_id
        self.draft_service = AgentDraftService()

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user or not self.session_id:
            raise ValueError("current user and session id are required")

        deleted = await self.draft_service.clear_current_draft(
            current_user=self.current_user,
            session_id=self.session_id,
        )
        return {"cleared": deleted}
