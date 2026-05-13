from abc import ABC, abstractmethod
from typing import Any


class BaseAgentTool(ABC):
    name: str = ""
    description: str = ""
    parameters_schema: dict[str, Any] = {}
    read_only: bool = True
    requires_confirmation: bool = False
    confirmation_template: str = ""

    @abstractmethod
    async def execute(self, arguments: dict[str, Any]) -> Any:
        raise NotImplementedError

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }

    def build_confirmation_message(self, arguments: dict[str, Any]) -> str:
        if self.confirmation_template:
            try:
                return self.confirmation_template.format(**arguments)
            except Exception:
                return self.confirmation_template
        return f"是否确认执行操作：{self.name}？"

    def get_meta(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "readOnly": self.read_only,
            "requiresConfirmation": self.requires_confirmation,
        }
