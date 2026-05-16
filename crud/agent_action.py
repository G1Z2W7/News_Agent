import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_action import AgentPendingAction


async def create_pending_action(
        db: AsyncSession,
        action_id: str,
        user_id: int,
        agent_session_id: int,
        tool_name: str,
        arguments: dict,
        confirmation_message: str,
) -> AgentPendingAction:
    action = AgentPendingAction(
        action_id=action_id,
        user_id=user_id,
        agent_session_id=agent_session_id,
        tool_name=tool_name,
        arguments_json=json.dumps(arguments, ensure_ascii=False),
        confirmation_message=confirmation_message,
        status="pending",
    )
    db.add(action)
    await db.commit()
    await db.refresh(action)
    return action


async def get_pending_action_by_action_id(
        db: AsyncSession,
        action_id: str,
) -> AgentPendingAction | None:
    stmt = select(AgentPendingAction).where(AgentPendingAction.action_id == action_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_user_pending_action(
        db: AsyncSession,
        user_id: int,
        action_id: str,
) -> AgentPendingAction | None:
    stmt = select(AgentPendingAction).where(
        AgentPendingAction.user_id == user_id,
        AgentPendingAction.action_id == action_id,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def mark_action_confirmed(
        db: AsyncSession,
        action: AgentPendingAction,
) -> AgentPendingAction:
    action.confirmed_at = datetime.now()
    await db.commit()
    await db.refresh(action)
    return action


async def mark_action_executing(
        db: AsyncSession,
        action: AgentPendingAction,
) -> AgentPendingAction:
    now = datetime.now()
    action.status = "executing"
    action.confirmed_at = now
    action.executing_at = now
    action.error_message = None
    await db.commit()
    await db.refresh(action)
    return action


async def mark_action_cancelled(
        db: AsyncSession,
        action: AgentPendingAction,
) -> AgentPendingAction:
    action.status = "cancelled"
    action.cancelled_at = datetime.now()
    await db.commit()
    await db.refresh(action)
    return action


async def mark_action_executed(
        db: AsyncSession,
        action: AgentPendingAction,
        result: dict | None = None,
) -> AgentPendingAction:
    action.status = "executed"
    action.executed_at = datetime.now()
    action.error_message = None
    action.execution_result_json = json.dumps(result, ensure_ascii=False, default=str) if result is not None else None
    await db.commit()
    await db.refresh(action)
    return action


async def mark_action_failed(
        db: AsyncSession,
        action: AgentPendingAction,
        error_message: str,
        result: dict | None = None,
) -> AgentPendingAction:
    action.status = "failed"
    action.failed_at = datetime.now()
    action.error_message = error_message[:4000]
    action.execution_result_json = json.dumps(result, ensure_ascii=False, default=str) if result is not None else None
    await db.commit()
    await db.refresh(action)
    return action


async def expire_pending_actions_by_session_and_tool(
        db: AsyncSession,
        agent_session_id: int,
        tool_name: str,
) -> int:
    stmt = select(AgentPendingAction).where(
        AgentPendingAction.agent_session_id == agent_session_id,
        AgentPendingAction.tool_name == tool_name,
        AgentPendingAction.status == "pending",
    )
    result = await db.execute(stmt)
    actions = list(result.scalars().all())
    for action in actions:
        action.status = "expired"
        action.cancelled_at = datetime.now()
    if actions:
        await db.commit()
    return len(actions)
