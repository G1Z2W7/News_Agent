import json
from typing import Any

from agent.tools.schemas import ToolObservation


class ToolExecutor:
    def __init__(self, tool_registry):
        self.tool_registry = tool_registry

    async def execute_tool_calls(
        self,
        tool_calls: list[dict[str, Any]],
    ) -> tuple[list[ToolObservation], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
        observations: list[ToolObservation] = []
        tool_debug_records: list[dict[str, Any]] = []
        pending_confirmation: dict[str, Any] | None = None

        for call in tool_calls:
            tool_name = call["name"]
            arguments = call["arguments"]
            tool_call_id = call["id"]
            parse_error = call.get("parse_error")

            if parse_error:
                observation = ToolObservation(
                    toolCallId=tool_call_id,
                    toolName=tool_name,
                    arguments=arguments,
                    success=False,
                    error=parse_error,
                )
                observations.append(observation)
                tool_debug_records.append(
                    {
                        "toolName": tool_name,
                        "success": False,
                        "error": parse_error,
                    }
                )
                continue

            tool = self.tool_registry.get_tool(tool_name)
            if not tool:
                observation = ToolObservation(
                    toolCallId=tool_call_id,
                    toolName=tool_name,
                    arguments=arguments,
                    success=False,
                    error="tool not found",
                )
                observations.append(observation)
                tool_debug_records.append(
                    {
                        "toolName": tool_name,
                        "success": False,
                        "error": "tool not found",
                    }
                )
                continue

            if getattr(tool, "requires_confirmation", False):
                pending_confirmation = {
                    "toolName": tool.name,
                    "arguments": arguments,
                    "confirmationMessage": tool.build_confirmation_message(arguments),
                }
                tool_debug_records.append(
                    {
                        "toolName": tool.name,
                        "success": False,
                        "error": "requires confirmation before execution",
                    }
                )
                break

            try:
                result = await tool.execute(arguments)
                observation = ToolObservation(
                    toolCallId=tool_call_id,
                    toolName=tool_name,
                    arguments=arguments,
                    success=True,
                    result=result,
                )
                tool_debug_records.append(
                    {
                        "toolName": tool_name,
                        "success": True,
                    }
                )
            except Exception as exc:
                observation = ToolObservation(
                    toolCallId=tool_call_id,
                    toolName=tool_name,
                    arguments=arguments,
                    success=False,
                    error=str(exc),
                )
                tool_debug_records.append(
                    {
                        "toolName": tool_name,
                        "success": False,
                        "error": str(exc),
                    }
                )

            observations.append(observation)

        llm_tool_messages = [
            {
                "role": "tool",
                "tool_call_id": item.tool_call_id,
                "content": json.dumps(
                    item.model_dump(mode="json", by_alias=True),
                    ensure_ascii=False,
                    default=str,
                ),
            }
            for item in observations
        ]

        return observations, llm_tool_messages, tool_debug_records, pending_confirmation
