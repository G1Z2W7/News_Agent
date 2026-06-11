from __future__ import annotations

import json
from typing import Any

LANGCHAIN_AVAILABLE = False
LANGGRAPH_AVAILABLE = False

try:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
    from langchain_openai import ChatOpenAI

    LANGCHAIN_AVAILABLE = True
except ImportError:
    AIMessage = HumanMessage = SystemMessage = ToolMessage = None
    ChatOpenAI = None

try:
    from langgraph.graph import END, START, StateGraph

    LANGGRAPH_AVAILABLE = True
except ImportError:
    END = START = StateGraph = None


def build_langchain_messages(
    *,
    system_prompt: str,
    user_message: str,
    context_messages: list[dict],
    tool_results: list[dict] | None = None,
    memory_context: str | None = None,
    multimodal_context: str | None = None,
) -> list[Any]:
    if not LANGCHAIN_AVAILABLE:
        raise RuntimeError("LangChain is not installed")

    messages: list[Any] = [SystemMessage(content=system_prompt.strip())]
    if memory_context:
        messages.append(SystemMessage(content=f"[Memory Context]\n{memory_context.strip()}"))
    if multimodal_context:
        messages.append(SystemMessage(content=f"[Source Materials]\n{multimodal_context.strip()}"))

    for item in context_messages:
        converted = convert_message_dict_to_langchain(item)
        if converted is not None:
            messages.append(converted)

    messages.append(HumanMessage(content=user_message.strip()))

    for item in tool_results or []:
        converted = convert_message_dict_to_langchain(item)
        if converted is not None:
            messages.append(converted)

    return messages


def convert_message_dict_to_langchain(item: dict[str, Any]) -> Any | None:
    if not LANGCHAIN_AVAILABLE:
        raise RuntimeError("LangChain is not installed")

    role = item.get("role")
    content = normalize_message_content(item.get("content"))
    if role == "user":
        return HumanMessage(content=content)
    if role == "assistant":
        tool_calls = item.get("tool_calls") or []
        normalized_calls = []
        for call in tool_calls:
            function = call.get("function") or {}
            raw_arguments = function.get("arguments") or "{}"
            try:
                args = json.loads(raw_arguments)
            except json.JSONDecodeError:
                args = {}
            normalized_calls.append(
                {
                    "name": function.get("name") or "",
                    "args": args,
                    "id": call.get("id") or "",
                    "type": "tool_call",
                }
            )
        if normalized_calls:
            return AIMessage(content=content, tool_calls=normalized_calls)
        return AIMessage(content=content)
    if role == "tool":
        return ToolMessage(
            content=content,
            tool_call_id=item.get("tool_call_id") or item.get("toolCallId") or "",
        )
    if role == "system":
        return SystemMessage(content=content)
    return None


def normalize_message_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    chunks.append(text)
            elif isinstance(item, str):
                chunks.append(item)
        return "".join(chunks)
    if content is None:
        return ""
    return str(content)


def parse_langchain_response(response: Any) -> dict[str, Any]:
    content = normalize_message_content(getattr(response, "content", ""))
    tool_calls = getattr(response, "tool_calls", None) or []
    if tool_calls:
        normalized_calls = []
        assistant_tool_calls = []
        for call in tool_calls:
            name = call.get("name") if isinstance(call, dict) else getattr(call, "name", "")
            args = call.get("args") if isinstance(call, dict) else getattr(call, "args", {})
            tool_call_id = call.get("id") if isinstance(call, dict) else getattr(call, "id", "")
            raw_arguments = json.dumps(args or {}, ensure_ascii=False)
            normalized_calls.append(
                {
                    "id": tool_call_id or "",
                    "name": name or "",
                    "arguments": args or {},
                    "raw_arguments": raw_arguments,
                    "parse_error": None,
                }
            )
            assistant_tool_calls.append(
                {
                    "id": tool_call_id or "",
                    "type": "function",
                    "function": {
                        "name": name or "",
                        "arguments": raw_arguments,
                    },
                }
            )
        return {
            "type": "tool_calls",
            "tool_calls": normalized_calls,
            "assistant_message": {
                "role": "assistant",
                "content": content,
                "tool_calls": assistant_tool_calls,
            },
            "intent": "tool_call",
        }

    return {
        "type": "final",
        "reply": content,
        "intent": "chat",
    }


def read_tool_call_chunks(chunk: Any) -> list[dict[str, Any]]:
    chunks = getattr(chunk, "tool_call_chunks", None) or []
    result: list[dict[str, Any]] = []
    for item in chunks:
        if isinstance(item, dict):
            result.append(item)
            continue
        result.append(
            {
                "id": getattr(item, "id", None),
                "name": getattr(item, "name", None),
                "args": getattr(item, "args", None),
                "index": getattr(item, "index", None),
            }
        )
    return result
