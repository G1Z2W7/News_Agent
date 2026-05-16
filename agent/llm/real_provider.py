from __future__ import annotations

import json
from json import JSONDecodeError
from typing import Any

from openai import AsyncOpenAI

from agent.llm.base import BaseLLMProvider
from agent.llm.langchain_support import (
    LANGCHAIN_AVAILABLE,
    build_langchain_messages,
    normalize_message_content,
    parse_langchain_response,
    read_tool_call_chunks,
)
from agent.llm.prompts import NEWS_AGENT_SYSTEM_PROMPT, SESSION_SUMMARY_PROMPT
from utils.config_utils import (
    AGENT_LLM_MAX_TOKENS,
    AGENT_LLM_TEMPERATURE,
    AGENT_LLM_TIMEOUT_SECONDS,
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
)


class RealLLMProvider(BaseLLMProvider):
    name = "openai_compatible_llm"

    def __init__(self):
        if not LLM_API_KEY:
            raise ValueError("LLM_API_KEY is not configured")
        if not LLM_BASE_URL:
            raise ValueError("LLM_BASE_URL is not configured")
        if not LLM_MODEL:
            raise ValueError("LLM_MODEL is not configured")

        self.client = AsyncOpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            timeout=AGENT_LLM_TIMEOUT_SECONDS,
        )
        self.model = LLM_MODEL
        self._langchain_chat_model = None

    def _build_openai_messages(
        self,
        user_message: str,
        context_messages: list[dict],
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> list[dict]:
        messages = [{"role": "system", "content": NEWS_AGENT_SYSTEM_PROMPT.strip()}]
        if memory_context:
            messages.append({"role": "system", "content": f"[Memory Context]\n{memory_context.strip()}"})

        for item in context_messages:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})

        messages.append({"role": "user", "content": user_message.strip()})

        if tool_results:
            messages.extend(tool_results)

        return messages

    def _get_langchain_model(self, tools: list[object] | None = None):
        if not LANGCHAIN_AVAILABLE:
            return None

        if self._langchain_chat_model is None:
            from langchain_openai import ChatOpenAI

            self._langchain_chat_model = ChatOpenAI(
                api_key=LLM_API_KEY,
                base_url=LLM_BASE_URL,
                model=self.model,
                timeout=AGENT_LLM_TIMEOUT_SECONDS,
                temperature=AGENT_LLM_TEMPERATURE,
                max_tokens=AGENT_LLM_MAX_TOKENS,
            )

        if tools:
            return self._langchain_chat_model.bind_tools(tools)
        return self._langchain_chat_model

    async def chat(
        self,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        if LANGCHAIN_AVAILABLE:
            return await self._chat_with_langchain(
                user_message=user_message,
                context_messages=context_messages,
                tools=tools,
                tool_results=tool_results,
                memory_context=memory_context,
            )

        return await self._chat_with_openai(
            user_message=user_message,
            context_messages=context_messages,
            tools=tools,
            tool_results=tool_results,
            memory_context=memory_context,
        )

    async def _chat_with_langchain(
        self,
        *,
        user_message: str,
        context_messages: list[dict],
        tools: list[object] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        model = self._get_langchain_model(tools=tools)
        messages = build_langchain_messages(
            system_prompt=NEWS_AGENT_SYSTEM_PROMPT,
            user_message=user_message,
            context_messages=context_messages,
            tool_results=tool_results,
            memory_context=memory_context,
        )
        response = await model.ainvoke(messages)
        parsed = parse_langchain_response(response)
        if parsed["type"] == "final" and not parsed.get("reply"):
            parsed["reply"] = "模型暂时没有返回有效内容，请稍后重试。"
        return parsed

    async def _chat_with_openai(
        self,
        *,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        messages = self._build_openai_messages(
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
                "reply": "模型暂时没有返回有效内容，请稍后重试。",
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
                        "function": {"name": call.function.name, "arguments": raw_arguments},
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

        reply = (message.content or "").strip() or "模型暂时没有返回有效内容，请稍后重试。"
        return {"type": "final", "reply": reply, "intent": "chat"}

    async def chat_stream(
        self,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ):
        if LANGCHAIN_AVAILABLE:
            async for event in self._chat_stream_with_langchain(
                user_message=user_message,
                context_messages=context_messages,
                tools=tools,
                tool_results=tool_results,
                memory_context=memory_context,
            ):
                yield event
            return

        async for event in self._chat_stream_with_openai(
            user_message=user_message,
            context_messages=context_messages,
            tools=tools,
            tool_results=tool_results,
            memory_context=memory_context,
        ):
            yield event

    async def _chat_stream_with_langchain(
        self,
        *,
        user_message: str,
        context_messages: list[dict],
        tools: list[object] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ):
        model = self._get_langchain_model(tools=tools)
        messages = build_langchain_messages(
            system_prompt=NEWS_AGENT_SYSTEM_PROMPT,
            user_message=user_message,
            context_messages=context_messages,
            tool_results=tool_results,
            memory_context=memory_context,
        )

        content_buffer = ""
        tool_call_buffers: dict[int, dict[str, str]] = {}

        async for chunk in model.astream(messages):
            content = normalize_message_content(getattr(chunk, "content", ""))
            if content:
                content_buffer += content
                yield ("delta", {"content": content})

            for tool_chunk in read_tool_call_chunks(chunk):
                index = int(tool_chunk.get("index") or 0)
                if index not in tool_call_buffers:
                    tool_call_buffers[index] = {"id": "", "name": "", "arguments": ""}
                buffer = tool_call_buffers[index]
                if tool_chunk.get("id"):
                    buffer["id"] = str(tool_chunk["id"])
                if tool_chunk.get("name"):
                    buffer["name"] += str(tool_chunk["name"])
                if tool_chunk.get("args"):
                    buffer["arguments"] += str(tool_chunk["args"])

        if tool_call_buffers:
            tool_calls = []
            assistant_tool_calls = []
            for _idx, buf in sorted(tool_call_buffers.items(), key=lambda item: item[0]):
                raw_arguments = buf["arguments"] or "{}"
                try:
                    arguments = json.loads(raw_arguments)
                    parse_error = None
                except JSONDecodeError:
                    arguments = {}
                    parse_error = f"invalid tool arguments json: {raw_arguments[:120]}"

                tool_calls.append(
                    {
                        "id": buf["id"],
                        "name": buf["name"],
                        "arguments": arguments,
                        "raw_arguments": raw_arguments,
                        "parse_error": parse_error,
                    }
                )
                assistant_tool_calls.append(
                    {
                        "id": buf["id"],
                        "type": "function",
                        "function": {"name": buf["name"], "arguments": raw_arguments},
                    }
                )

            yield (
                "final",
                {
                    "type": "tool_calls",
                    "tool_calls": tool_calls,
                    "assistant_message": {
                        "role": "assistant",
                        "content": content_buffer.strip(),
                        "tool_calls": assistant_tool_calls,
                    },
                    "intent": "tool_call",
                },
            )
            return

        reply = content_buffer.strip() or "模型暂时没有返回有效内容，请稍后重试。"
        yield ("final", {"type": "final", "reply": reply, "intent": "chat"})

    async def _chat_stream_with_openai(
        self,
        *,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ):
        messages = self._build_openai_messages(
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
        tool_call_buffers: dict[int, dict[str, str]] = {}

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
                        tool_call_buffers[idx] = {"id": tc.id or "", "name": "", "arguments": ""}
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
                for _idx, buf in sorted(tool_call_buffers.items(), key=lambda item: item[0]):
                    raw_arguments = buf["arguments"] or "{}"
                    try:
                        arguments = json.loads(raw_arguments)
                        parse_error = None
                    except JSONDecodeError:
                        arguments = {}
                        parse_error = f"invalid tool arguments json: {raw_arguments[:120]}"

                    tool_calls.append(
                        {
                            "id": buf["id"],
                            "name": buf["name"],
                            "arguments": arguments,
                            "raw_arguments": raw_arguments,
                            "parse_error": parse_error,
                        }
                    )
                    assistant_tool_calls.append(
                        {
                            "id": buf["id"],
                            "type": "function",
                            "function": {"name": buf["name"], "arguments": raw_arguments},
                        }
                    )

                yield (
                    "final",
                    {
                        "type": "tool_calls",
                        "tool_calls": tool_calls,
                        "assistant_message": {
                            "role": "assistant",
                            "content": content_buffer.strip(),
                            "tool_calls": assistant_tool_calls,
                        },
                        "intent": "tool_call",
                    },
                )
                return

        reply = content_buffer.strip() or "模型暂时没有返回有效内容，请稍后重试。"
        yield ("final", {"type": "final", "reply": reply, "intent": "chat"})

    async def summarize_messages(
        self,
        existing_summary: str,
        messages: list[dict],
    ) -> str:
        conversation_text = "\n".join(
            f"{item['role']}: {item['content']}" for item in messages if item.get("content")
        )

        summary_messages = [
            {"role": "system", "content": SESSION_SUMMARY_PROMPT.strip()},
            {
                "role": "user",
                "content": (
                    f"Existing summary:\n{existing_summary or '(empty)'}\n\n"
                    f"New conversation turns to compress:\n{conversation_text}\n\n"
                    "Return an updated working memory summary."
                ),
            },
        ]

        content = await self._invoke_text_messages(summary_messages, temperature=0.3, max_tokens=800)
        return content or existing_summary or ""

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
                    "你必须只返回一个 JSON 对象，不要输出代码块，也不要输出额外解释。"
                    "JSON 字段固定为：reply, replace, title, description, content, image, categoryId, sourceMode。"
                    "其中 replace 为布尔值。"
                    "categoryId 必须优先从给定分类列表中选择。"
                    "如果某个字段当前无法确定，返回 null。"
                    "如果用户是在修改已有草稿，请尽量保留未提及的字段。"
                    "sourceMode 只能是 user_material、rewrite_existing、template_only 之一。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"可用分类列表：\n{categories_text}\n\n"
                    f"当前草稿：\n{current_draft_text}\n\n"
                    f"用户要求：\n{user_message}\n\n"
                    "只返回 JSON。"
                ),
            },
        ]

        content = await self._invoke_text_messages(prompt_messages, temperature=0.3, max_tokens=AGENT_LLM_MAX_TOKENS)
        if not content:
            return {
                "reply": "我没能生成有效草稿，请补充更具体的写作要求。",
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

    async def plan_complex_task(
        self,
        user_message: str,
        context_messages: list[dict],
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        conversation_text = "\n".join(
            f"{item.get('role')}: {item.get('content')}"
            for item in context_messages[-6:]
            if item.get("content")
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "你是一个复杂任务规划器。"
                    "你必须判断当前用户请求是否属于复杂任务。"
                    "如果不是复杂任务，返回一个 JSON："
                    '{"goal":"...","complexity":"simple","deliverable":null,"reason":"...","tasks":[]}'
                    "如果是复杂任务，必须返回一个 JSON 对象，不要输出代码块，也不要输出额外解释。"
                    "JSON 字段固定为：goal, complexity, deliverable, reason, tasks。"
                    "其中 complexity 只能是 simple 或 complex。"
                    "tasks 中每个任务字段固定为：id, type, objective, dependencies, executionMode, expectedOutput, input。"
                    "executionMode 只能是 serial 或 parallel。"
                    "允许的 type 只有：public_news_list, public_news_detail, public_news_batch_detail, related_news_expand, analyze_bundle, report_synthesis。"
                    "对于“头条前五 + 相关新闻 + 报告”这类请求，优先拆成 3 到 4 个任务。"
                    "如果用户说的是公共新闻分类，input 里优先使用 categoryName，而不是 categoryId。"
                ),
            }
        ]
        if memory_context:
            messages.append({"role": "system", "content": f"[Memory Context]\n{memory_context.strip()}"})
        if conversation_text:
            messages.append({"role": "user", "content": f"最近对话上下文：\n{conversation_text}"})
        messages.append({"role": "user", "content": f"请规划这个请求：\n{user_message}\n\n只返回 JSON。"})

        content = await self._invoke_text_messages(messages, temperature=0.2, max_tokens=AGENT_LLM_MAX_TOKENS)
        parsed = self._parse_json_object(content or "")
        if parsed:
            return parsed
        return {
            "goal": user_message.strip(),
            "complexity": "simple",
            "deliverable": None,
            "reason": "planner 返回内容无法解析，回退为简单任务。",
            "tasks": [],
        }

    async def synthesize_complex_task(
        self,
        user_message: str,
        goal: str,
        artifacts: list[dict[str, Any]],
        context_messages: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        artifacts_text = json.dumps(artifacts, ensure_ascii=False, default=str)
        messages = [
            {
                "role": "system",
                "content": (
                    "你是一个复杂任务结果汇总助手。"
                    "请基于给定 artifacts 输出一份面向用户的最终结果。"
                    "你必须只返回一个 JSON 对象，不要输出代码块，也不要输出额外解释。"
                    "JSON 字段固定为：reply, sections。"
                    "reply 是最终给用户的完整结果。"
                    "sections 是可选的结构化摘要数组。"
                    "不要暴露内部 task id、tool id 或系统实现细节。"
                ),
            }
        ]
        if memory_context:
            messages.append({"role": "system", "content": f"[Memory Context]\n{memory_context.strip()}"})
        messages.append(
            {
                "role": "user",
                "content": (
                    f"用户原始请求：\n{user_message}\n\n"
                    f"任务目标：\n{goal}\n\n"
                    f"中间产物 artifacts：\n{artifacts_text}\n\n"
                    "请输出最终汇总 JSON。"
                ),
            }
        )

        content = await self._invoke_text_messages(messages, temperature=0.3, max_tokens=AGENT_LLM_MAX_TOKENS)
        parsed = self._parse_json_object(content or "")
        if parsed:
            parsed.setdefault("reply", "复杂任务已完成。")
            return parsed
        return {
            "reply": content or "复杂任务已完成，但模型没有返回结构化汇总结果。",
            "sections": [],
        }

    async def _invoke_text_messages(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
    ) -> str:
        if LANGCHAIN_AVAILABLE:
            model = self._get_langchain_model()
            prompt_messages = []
            for item in messages:
                role = item.get("role")
                content = item.get("content", "")
                if role == "system":
                    from langchain_core.messages import SystemMessage

                    prompt_messages.append(SystemMessage(content=content))
                else:
                    from langchain_core.messages import HumanMessage

                    prompt_messages.append(HumanMessage(content=content))
            response = await model.ainvoke(prompt_messages)
            return normalize_message_content(getattr(response, "content", "")).strip()

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        choice = response.choices[0] if response.choices else None
        if not choice or not choice.message or not choice.message.content:
            return ""
        return choice.message.content.strip()

    def _parse_json_object(self, text: str) -> dict[str, Any] | None:
        try:
            return json.loads(text)
        except JSONDecodeError:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        snippet = text[start : end + 1]
        try:
            return json.loads(snippet)
        except JSONDecodeError:
            return None
