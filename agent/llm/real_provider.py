import json
from json import JSONDecodeError
from typing import Any

from openai import AsyncOpenAI

from agent.llm.base import BaseLLMProvider
from agent.llm.prompts import NEWS_AGENT_SYSTEM_PROMPT
from utils.config_utils import (
    QWEN_API_KEY,
    QWEN_BASE_URL,
    QWEN_MODEL,
    AGENT_LLM_TIMEOUT_SECONDS,
    AGENT_LLM_TEMPERATURE,
    AGENT_LLM_MAX_TOKENS,
)


class RealLLMProvider(BaseLLMProvider):
    name = "qwen_openai_compatible"

    def __init__(self):
        if not QWEN_API_KEY:
            raise ValueError("QWEN_API_KEY is not configured")
        if not QWEN_BASE_URL:
            raise ValueError("QWEN_BASE_URL is not configured")
        if not QWEN_MODEL:
            raise ValueError("QWEN_MODEL is not configured")

        self.client = AsyncOpenAI(
            api_key=QWEN_API_KEY,
            base_url=QWEN_BASE_URL,
            timeout=AGENT_LLM_TIMEOUT_SECONDS,
        )
        self.model = QWEN_MODEL

    def _build_messages(
            self,
            user_message: str,
            context_messages: list[dict],
            tool_results: list[dict] | None = None,
            memory_context: str | None = None,
    ) -> list[dict]:
        messages = [
            {
                "role": "system",
                "content": NEWS_AGENT_SYSTEM_PROMPT.strip(),
            }
        ]
        if memory_context:
            messages.append(
                {
                    "role": "system",
                    "content": f"[Memory Context]\n{memory_context.strip()}",
                }
            )

        for item in context_messages:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append(
                    {
                        "role": role,
                        "content": content,
                    }
                )

        messages.append(
            {
                "role": "user",
                "content": user_message.strip(),
            }
        )

        if tool_results:
            messages.extend(tool_results)

        return messages

    async def chat(
            self,
            user_message: str,
            context_messages: list[dict],
            tools: list[dict] | None = None,
            tool_results: list[dict] | None = None,
            memory_context: str | None = None,
    ) -> dict[str, Any]:
        messages = self._build_messages(
            user_message=user_message,
            context_messages=context_messages,
            tool_results=tool_results,
            memory_context=memory_context,
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools or None,
            temperature=AGENT_LLM_TEMPERATURE,
            max_tokens=AGENT_LLM_MAX_TOKENS,
        )

        choice = response.choices[0] if response.choices else None
        if not choice or not choice.message:
            return {
                "type": "final",
                "reply": "The model returned no valid content. Please try again later.",
                "intent": "chat",
            }

        message = choice.message

        if getattr(message, "tool_calls", None):
            tool_calls = []
            assistant_tool_calls = []

            for call in message.tool_calls:
                raw_arguments = call.function.arguments or "{}"
                try:
                    arguments = json.loads(raw_arguments)
                    parse_error = None
                except JSONDecodeError as exc:
                    arguments = {}
                    parse_error = f"invalid tool arguments json: {exc}"

                tool_calls.append(
                    {
                        "id": call.id,
                        "name": call.function.name,
                        "arguments": arguments,
                        "raw_arguments": raw_arguments,
                        "parse_error": parse_error,
                    }
                )
                assistant_tool_calls.append(
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": raw_arguments,
                        },
                    }
                )

            return {
                "type": "tool_calls",
                "tool_calls": tool_calls,
                "assistant_message": {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": assistant_tool_calls,
                },
                "intent": "tool_call",
            }

        reply = (message.content or "").strip()
        if not reply:
            reply = "当前模型没有返回有效内容，请稍后再试。"

        return {
            "type": "final",
            "reply": reply,
            "intent": "chat",
        }

    async def chat_stream(
            self,
            user_message: str,
            context_messages: list[dict],
            tools: list[dict] | None = None,
            tool_results: list[dict] | None = None,
            memory_context: str | None = None,
    ):
        """Yield (event_type, payload) tuples for SSE streaming."""
        messages = self._build_messages(
            user_message=user_message,
            context_messages=context_messages,
            tool_results=tool_results,
            memory_context=memory_context,
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools or None,
            temperature=AGENT_LLM_TEMPERATURE,
            max_tokens=AGENT_LLM_MAX_TOKENS,
            stream=True,
        )

        content_buffer = ""
        tool_call_buffers: dict[int, dict] = {}

        async for chunk in response:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta
            finish_reason = chunk.choices[0].finish_reason

            if delta and delta.content:
                content_buffer += delta.content
                yield ("delta", {"content": delta.content})

            if delta and delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_call_buffers:
                        tool_call_buffers[idx] = {
                            "id": tc.id or "",
                            "name": "",
                            "arguments": "",
                        }
                    buf = tool_call_buffers[idx]
                    if tc.id:
                        buf["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            buf["name"] += tc.function.name
                        if tc.function.arguments:
                            buf["arguments"] += tc.function.arguments

            if finish_reason == "tool_calls" and tool_call_buffers:
                tool_calls = []
                assistant_tool_calls = []
                for buf in sorted(tool_call_buffers.values(), key=lambda x: int(x["id"]) if x["id"].isdigit() else 0):
                    raw_arguments = buf["arguments"] or "{}"
                    try:
                        arguments = json.loads(raw_arguments)
                        parse_error = None
                    except JSONDecodeError:
                        arguments = {}
                        parse_error = f"invalid tool arguments json: {raw_arguments[:120]}"

                    tool_calls.append({
                        "id": buf["id"],
                        "name": buf["name"],
                        "arguments": arguments,
                        "raw_arguments": raw_arguments,
                        "parse_error": parse_error,
                    })
                    assistant_tool_calls.append({
                        "id": buf["id"],
                        "type": "function",
                        "function": {
                            "name": buf["name"],
                            "arguments": raw_arguments,
                        },
                    })

                yield ("final", {
                    "type": "tool_calls",
                    "tool_calls": tool_calls,
                    "assistant_message": {
                        "role": "assistant",
                        "content": content_buffer.strip(),
                        "tool_calls": assistant_tool_calls,
                    },
                    "intent": "tool_call",
                })
                return

        reply = content_buffer.strip()
        if not reply:
            reply = "当前模型没有返回有效内容，请稍后再试。"

        yield ("final", {
            "type": "final",
            "reply": reply,
            "intent": "chat",
        })

    async def summarize_messages(
            self,
            existing_summary: str,
            messages: list[dict],
    ) -> str:
        from agent.llm.prompts import SESSION_SUMMARY_PROMPT

        conversation_text = "\n".join(
            f"{item['role']}: {item['content']}"
            for item in messages
            if item.get("content")
        )

        summary_messages = [
            {
                "role": "system",
                "content": SESSION_SUMMARY_PROMPT.strip(),
            },
            {
                "role": "user",
                "content": (
                    f"Existing summary:\n{existing_summary or '(empty)'}\n\n"
                    f"New conversation turns to compress:\n{conversation_text}\n\n"
                    "Return an updated working memory summary."
                ),
            },
        ]

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=summary_messages,
            temperature=0.3,
            max_tokens=800,
        )

        choice = response.choices[0] if response.choices else None
        if not choice or not choice.message or not choice.message.content:
            return existing_summary or ""

        return choice.message.content.strip()

    async def generate_news_draft(
            self,
            user_message: str,
            current_draft: dict | None = None,
            categories: list[dict] | None = None,
    ) -> dict[str, Any]:
        categories_text = json.dumps(categories or [], ensure_ascii=False)
        current_draft_text = json.dumps(current_draft or {}, ensure_ascii=False)
        prompt_messages = [
            {
                "role": "system",
                "content": (
                    "你是一个新闻写作助手。"
                    "请根据用户要求生成或修改一份结构化新闻草稿。"
                    "你必须只返回一个 JSON 对象，不要输出代码块，不要输出额外解释。"
                    "JSON 字段固定为："
                    "reply, replace, title, description, content, image, categoryId, sourceMode。"
                    "其中 replace 为布尔值。"
                    "categoryId 必须优先从给定分类列表中选择。"
                    "如果某个字段当前无法确定，返回 null。"
                    "如果用户是在修改已有草稿，请尽量保留未提到的字段。"
                    "sourceMode 只能是 user_material、rewrite_existing、template_only 三者之一。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"可用分类列表：\n{categories_text}\n\n"
                    f"当前草稿：\n{current_draft_text}\n\n"
                    f"用户要求：\n{user_message}\n\n"
                    "返回 JSON。"
                ),
            },
        ]

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=prompt_messages,
            temperature=0.3,
            max_tokens=AGENT_LLM_MAX_TOKENS,
        )
        choice = response.choices[0] if response.choices else None
        content = (choice.message.content or "").strip() if choice and choice.message else ""
        if not content:
            return {
                "reply": "我没能生成有效草稿，请你补充更具体的写作要求。",
                "replace": current_draft is None,
                "title": current_draft.get("title") if current_draft else None,
                "description": current_draft.get("description") if current_draft else None,
                "content": current_draft.get("content") if current_draft else None,
                "image": current_draft.get("image") if current_draft else None,
                "categoryId": current_draft.get("categoryId") if current_draft else None,
                "sourceMode": current_draft.get("sourceMode") if current_draft else "template_only",
            }

        parsed = self._parse_json_object(content)
        if not parsed:
            return {
                "reply": content,
                "replace": current_draft is None,
                "title": current_draft.get("title") if current_draft else None,
                "description": current_draft.get("description") if current_draft else None,
                "content": current_draft.get("content") if current_draft else None,
                "image": current_draft.get("image") if current_draft else None,
                "categoryId": current_draft.get("categoryId") if current_draft else None,
                "sourceMode": current_draft.get("sourceMode") if current_draft else "template_only",
            }

        parsed.setdefault("reply", "我已经更新了当前新闻草稿。")
        parsed.setdefault("replace", current_draft is None)
        parsed.setdefault("sourceMode", "template_only")
        return parsed

    def _parse_json_object(self, text: str) -> dict[str, Any] | None:
        try:
            return json.loads(text)
        except JSONDecodeError:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        snippet = text[start:end + 1]
        try:
            return json.loads(snippet)
        except JSONDecodeError:
            return None
