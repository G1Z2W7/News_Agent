from abc import ABC, abstractmethod
from typing import Any

from pydantic import Field, create_model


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

    def to_langchain_tool(self) -> Any:
        try:
            from langchain_core.tools import StructuredTool
        except ImportError:
            return self.to_openai_tool()

        args_schema = self._build_langchain_args_schema()

        async def _runner(**kwargs):
            return await self.execute(kwargs)

        try:
            return StructuredTool.from_function(
                coroutine=_runner,
                name=self.name,
                description=self.description,
                args_schema=args_schema,
            )
        except Exception:
            return self.to_openai_tool()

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

    def _build_langchain_args_schema(self):
        properties = (self.parameters_schema or {}).get("properties", {}) or {}
        required = set((self.parameters_schema or {}).get("required", []) or [])
        fields: dict[str, tuple[Any, Any]] = {}

        for name, spec in properties.items():
            annotation = self._map_json_schema_type(spec)
            default = ... if name in required else None
            description = spec.get("description") if isinstance(spec, dict) else None
            if description:
                field = Field(default=default, description=description)
            else:
                field = default
            fields[name] = (annotation, field)

        model_name = "".join(part.capitalize() for part in self.name.replace(".", "_").split("_")) + "Args"
        return create_model(model_name, **fields)

    def _map_json_schema_type(self, spec: dict[str, Any] | None) -> Any:
        if not isinstance(spec, dict):
            return Any

        json_type = spec.get("type")
        if json_type == "integer":
            return int
        if json_type == "number":
            return float
        if json_type == "boolean":
            return bool
        if json_type == "array":
            item_spec = spec.get("items") if isinstance(spec.get("items"), dict) else {}
            item_type = self._map_json_schema_type(item_spec)
            return list[item_type]
        if json_type == "object":
            return dict[str, Any]
        return str
