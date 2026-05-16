import json
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_tool_call_log import AgentToolCallLog


def _safe_json_dumps(value: Any, max_length: int = 8000) -> str | None:
    if value is None:
        return None
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= max_length:
        return text
    return text[:max_length] + "...(truncated)"


async def create_tool_call_log(
        db: AsyncSession,
        *,
        session_id: str,
        user_id: int | None,
        run_id: str,
        step_no: int,
        tool_call_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None,
        llm_intent: str | None,
        provider: str | None,
        message_preview: str | None,
        status: str = "started",
) -> AgentToolCallLog:
    row = AgentToolCallLog(
        session_id=session_id,
        user_id=user_id,
        run_id=run_id,
        step_no=step_no,
        tool_call_id=tool_call_id,
        tool_name=tool_name,
        tool_arguments_json=_safe_json_dumps(arguments),
        status=status,
        llm_intent=llm_intent,
        provider=provider,
        message_preview=(message_preview or "")[:255] or None,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def finish_tool_call_log_success(
        db: AsyncSession,
        row: AgentToolCallLog,
        *,
        result: Any,
        duration_ms: int | None = None,
) -> AgentToolCallLog:
    row.status = "success"
    row.result_json = _safe_json_dumps(result)
    row.error_message = None
    row.duration_ms = duration_ms
    row.finished_at = datetime.now()
    await db.commit()
    await db.refresh(row)
    return row


async def finish_tool_call_log_failure(
        db: AsyncSession,
        row: AgentToolCallLog,
        *,
        error_message: str,
        result: Any = None,
        duration_ms: int | None = None,
) -> AgentToolCallLog:
    row.status = "failed"
    row.result_json = _safe_json_dumps(result)
    row.error_message = (error_message or "")[:4000] or None
    row.duration_ms = duration_ms
    row.finished_at = datetime.now()
    await db.commit()
    await db.refresh(row)
    return row


async def mark_tool_call_log_confirmation_required(
        db: AsyncSession,
        row: AgentToolCallLog,
        *,
        duration_ms: int | None = None,
) -> AgentToolCallLog:
    row.status = "confirmation_required"
    row.duration_ms = duration_ms
    row.finished_at = datetime.now()
    await db.commit()
    await db.refresh(row)
    return row
