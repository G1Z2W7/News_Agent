import json
import logging
import time
from dataclasses import dataclass
from typing import Any

from crud.agent_tool_call_log import (
    create_tool_call_log,
    finish_tool_call_log_failure,
    finish_tool_call_log_success,
    mark_tool_call_log_confirmation_required,
)
from agent.tools.schemas import ToolObservation

logger = logging.getLogger(__name__)


@dataclass
class ToolExecutionLogContext:
    session_id: str
    user_id: int | None
    run_id: str
    step_no: int
    llm_intent: str | None
    provider: str | None
    message_preview: str | None


class ToolExecutor:
    def __init__(self, tool_registry):
        self.tool_registry = tool_registry

    async def execute_tool_calls(
        self,
        tool_calls: list[dict[str, Any]],
        log_context: ToolExecutionLogContext | None = None,
    ) -> tuple[list[ToolObservation], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
        observations: list[ToolObservation] = []
        tool_debug_records: list[dict[str, Any]] = []
        pending_confirmation: dict[str, Any] | None = None
        db = getattr(self.tool_registry, "db", None)

        for call in tool_calls:
            tool_name = call["name"]
            arguments = call["arguments"]
            tool_call_id = call["id"]
            parse_error = call.get("parse_error")
            log_row = None

            if log_context and db:
                log_row = await create_tool_call_log(
                    db=db,
                    session_id=log_context.session_id,
                    user_id=log_context.user_id,
                    run_id=log_context.run_id,
                    step_no=log_context.step_no,
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                    arguments=arguments,
                    llm_intent=log_context.llm_intent,
                    provider=log_context.provider,
                    message_preview=log_context.message_preview,
                )
                logger.info(
                    "agent_tool_call_start session_id=%s run_id=%s step_no=%s tool_call_id=%s tool_name=%s",
                    log_context.session_id,
                    log_context.run_id,
                    log_context.step_no,
                    tool_call_id,
                    tool_name,
                )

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
                if log_row and db:
                    await finish_tool_call_log_failure(
                        db,
                        log_row,
                        error_message=parse_error,
                        duration_ms=0,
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
                if log_row and db:
                    await finish_tool_call_log_failure(
                        db,
                        log_row,
                        error_message="tool not found",
                        duration_ms=0,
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
                if log_row and db:
                    await mark_tool_call_log_confirmation_required(
                        db,
                        log_row,
                        duration_ms=0,
                    )
                    logger.info(
                        "agent_tool_call_confirmation_required session_id=%s run_id=%s step_no=%s tool_call_id=%s tool_name=%s",
                        log_context.session_id if log_context else "",
                        log_context.run_id if log_context else "",
                        log_context.step_no if log_context else "",
                        tool_call_id,
                        tool.name,
                    )
                break

            exec_start = time.monotonic()
            try:
                result = await tool.execute(arguments)
                duration_ms = int((time.monotonic() - exec_start) * 1000)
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
                if log_row and db:
                    await finish_tool_call_log_success(
                        db,
                        log_row,
                        result=result,
                        duration_ms=duration_ms,
                    )
                if log_context:
                    logger.info(
                        "agent_tool_call_success session_id=%s run_id=%s step_no=%s tool_call_id=%s tool_name=%s duration_ms=%s result=%s",
                        log_context.session_id,
                        log_context.run_id,
                        log_context.step_no,
                        tool_call_id,
                        tool_name,
                        duration_ms,
                        json.dumps(result, ensure_ascii=False, default=str)[:800],
                    )
            except Exception as exc:
                duration_ms = int((time.monotonic() - exec_start) * 1000)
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
                if log_row and db:
                    await finish_tool_call_log_failure(
                        db,
                        log_row,
                        error_message=str(exc),
                        duration_ms=duration_ms,
                    )
                if log_context:
                    logger.warning(
                        "agent_tool_call_failed session_id=%s run_id=%s step_no=%s tool_call_id=%s tool_name=%s duration_ms=%s error=%s",
                        log_context.session_id,
                        log_context.run_id,
                        log_context.step_no,
                        tool_call_id,
                        tool_name,
                        duration_ms,
                        str(exc),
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
