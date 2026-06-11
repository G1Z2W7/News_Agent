import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from agent.runtime.agent_action_service import AgentActionService
from agent.runtime.agent_draft_service import AgentDraftService
from agent.runtime.agent_service import AgentService
from agent.runtime.agent_session_service import AgentSessionService
from agent.schemas.chat import AgentChatRequest
from agent.schemas.session import AgentSessionCreateRequest
from models.users import User
from utils.auth import get_current_user, get_optional_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/agent", tags=["agent"])
logger = logging.getLogger(__name__)

agent_service = AgentService()
agent_session_service = AgentSessionService()
agent_action_service = AgentActionService()
agent_draft_service = AgentDraftService()


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(jsonable_encoder(payload), ensure_ascii=False)}\n\n"


@router.post("/chat")
async def agent_chat(
        data: AgentChatRequest,
        current_user: User | None = Depends(get_optional_current_user),
):
    if current_user is None:
        return success_response(
            message="请先登录后再使用新闻智能助手",
            data=agent_service.build_login_required_response(data.session_id),
        )

    try:
        result = await agent_service.chat(
            session_id=data.session_id,
            message=data.message,
            current_user=current_user,
            attachments=data.attachments,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception:
        logger.exception("agent_chat failed")
        raise HTTPException(status_code=500, detail="新闻智能助手调用模型失败")

    return success_response(
        message="新闻智能助手回复成功",
        data=result,
    )


@router.post("/chat/stream")
async def agent_chat_stream(
        data: AgentChatRequest,
        current_user: User | None = Depends(get_optional_current_user),
):
    async def event_generator():
        try:
            async for event_type, payload in agent_service.chat_stream(
                session_id=data.session_id,
                message=data.message,
                current_user=current_user,
                attachments=data.attachments,
            ):
                yield _sse_event(event_type, payload)
                if event_type == "message_chunk":
                    await asyncio.sleep(0)
        except PermissionError as exc:
            yield _sse_event("error", {"message": str(exc)})
        except ValueError as exc:
            yield _sse_event("error", {"message": str(exc)})
        except Exception:
            logger.exception("agent_chat_stream failed")
            yield _sse_event("error", {"message": "新闻智能助手调用模型失败"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.get("/sessions")
async def list_agent_sessions(
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_session_service.list_sessions(current_user.id)
    except Exception:
        raise HTTPException(status_code=500, detail="获取会话列表失败")

    return success_response(
        message="获取会话列表成功",
        data=result,
    )


@router.post("/sessions")
async def create_agent_session(
        data: AgentSessionCreateRequest,
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_session_service.create_session(
            user_id=current_user.id,
            title=data.title,
        )
    except Exception:
        raise HTTPException(status_code=500, detail="新建会话失败")

    return success_response(
        message="新建会话成功",
        data=result,
    )


@router.get("/sessions/{session_id}/messages")
async def get_agent_session_messages(
        session_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_session_service.get_session_messages(
            user_id=current_user.id,
            session_id=session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="获取会话消息失败")

    return success_response(
        message="获取会话消息成功",
        data=result,
    )


@router.delete("/sessions/{session_id}")
async def delete_agent_session(
        session_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        deleted = await agent_session_service.delete_session(
            user_id=current_user.id,
            session_id=session_id,
        )
    except Exception:
        raise HTTPException(status_code=500, detail="删除会话失败")

    if not deleted:
        raise HTTPException(status_code=404, detail="当前会话不存在或无权删除")

    return success_response(
        message="删除会话成功",
        data={"sessionId": session_id},
    )


@router.get("/sessions/{session_id}/draft")
async def get_agent_session_draft(
        session_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_draft_service.get_current_draft_response(
            current_user=current_user,
            session_id=session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="获取草稿失败")

    return success_response(
        message="获取当前草稿成功",
        data=result,
    )


@router.delete("/sessions/{session_id}/draft")
async def clear_agent_session_draft(
        session_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        deleted = await agent_draft_service.clear_current_draft(
            current_user=current_user,
            session_id=session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="清空草稿失败")

    return success_response(
        message="清空当前草稿成功",
        data={
            "sessionId": session_id,
            "cleared": deleted,
        },
    )


@router.post("/actions/{action_id}/confirm")
async def confirm_agent_action(
        action_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_action_service.confirm_action(
            current_user=current_user,
            action_id=action_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="确认执行失败")

    return success_response(
        message="确认执行成功" if result.success else "确认执行失败",
        data=result,
    )


@router.post("/actions/{action_id}/cancel")
async def cancel_agent_action(
        action_id: str,
        current_user: User = Depends(get_current_user),
):
    try:
        result = await agent_action_service.cancel_action(
            current_user=current_user,
            action_id=action_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="取消操作失败")

    return success_response(
        message="操作已取消",
        data=result,
    )
