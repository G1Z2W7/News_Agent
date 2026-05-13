import logging
import time
from dataclasses import dataclass, field
from typing import Any

from agent.runtime.tool_executor import ToolExecutor
from utils.config_utils import (
    AGENT_REACT_MAX_STEPS,
    AGENT_REACT_MAX_TOOL_CALLS_PER_STEP,
)

logger = logging.getLogger(__name__)


@dataclass
class ReActRunResult:
    reply: str
    intent: str
    tool_debug_records: list[dict[str, Any]] = field(default_factory=list)
    steps: int = 0
    requires_confirmation: bool = False
    pending_confirmation: dict[str, Any] | None = None


class ReActRuntime:
    def __init__(self, llm_provider, tool_registry):
        self.llm_provider = llm_provider
        self.tool_registry = tool_registry
        self.tool_executor = ToolExecutor(tool_registry)
        self.max_steps = AGENT_REACT_MAX_STEPS
        self.max_tool_calls_per_step = AGENT_REACT_MAX_TOOL_CALLS_PER_STEP

    async def run(
            self,
            user_message: str,
            context_messages: list[dict],
            memory_context: str | None = None,
    ) -> ReActRunResult:
        tool_debug_records: list[dict[str, Any]] = []
        accumulated_tool_messages: list[dict[str, Any]] = []

        for step in range(1, self.max_steps + 1):
            step_start = time.monotonic()
            llm_result = await self.llm_provider.chat(
                user_message=user_message,
                context_messages=context_messages,
                tools=self.tool_registry.get_openai_tools(),
                tool_results=accumulated_tool_messages or None,
                memory_context=memory_context,
            )
            step_llm_ms = int((time.monotonic() - step_start) * 1000)

            if llm_result["type"] == "final":
                logger.info(
                    "react_step=%d type=final intent=%s elapsed_ms=%d reply_len=%d",
                    step, llm_result["intent"], step_llm_ms, len(llm_result.get("reply", "")),
                )
                return ReActRunResult(
                    reply=llm_result["reply"],
                    intent=llm_result["intent"],
                    tool_debug_records=tool_debug_records,
                    steps=step,
                )

            tool_calls = llm_result.get("tool_calls", [])
            if not tool_calls:
                logger.warning("react_step=%d type=empty_tool_calls elapsed_ms=%d", step, step_llm_ms)
                return ReActRunResult(
                    reply="模型没有返回最终答案，也没有给出可执行工具调用。",
                    intent="react_error",
                    tool_debug_records=tool_debug_records,
                    steps=step,
                )

            tool_calls = tool_calls[: self.max_tool_calls_per_step]
            assistant_message = llm_result.get("assistant_message")

            tool_names = [tc["name"] for tc in tool_calls]
            logger.info(
                "react_step=%d type=tool_calls count=%d names=%s elapsed_ms=%d",
                step, len(tool_calls), tool_names, step_llm_ms,
            )

            exec_start = time.monotonic()
            _observations, llm_tool_messages, step_debug_records, pending_confirmation = (
                await self.tool_executor.execute_tool_calls(tool_calls)
            )
            exec_ms = int((time.monotonic() - exec_start) * 1000)
            tool_debug_records.extend(step_debug_records)

            for rec in step_debug_records:
                if rec.get("error"):
                    logger.warning(
                        "react_step=%d tool=%s success=%s error=%s elapsed_ms=%d",
                        step, rec["toolName"], rec["success"], rec.get("error"), exec_ms,
                    )
                else:
                    logger.info(
                        "react_step=%d tool=%s success=%s elapsed_ms=%d",
                        step, rec["toolName"], rec["success"], exec_ms,
                    )

            if pending_confirmation:
                logger.info(
                    "react_step=%d confirmation_required tool=%s",
                    step, pending_confirmation["toolName"],
                )
                return ReActRunResult(
                    reply="我准备为你执行一个需要确认的操作，请先确认。",
                    intent="pending_confirmation",
                    tool_debug_records=tool_debug_records,
                    steps=step,
                    requires_confirmation=True,
                    pending_confirmation=pending_confirmation,
                )

            if assistant_message:
                accumulated_tool_messages.append(assistant_message)
            accumulated_tool_messages.extend(llm_tool_messages)

        logger.warning("react max_steps=%d reached", self.max_steps)
        return ReActRunResult(
            reply="已达到最大推理步数限制，当前停止执行。你可以缩小问题范围后重试。",
            intent="react_max_steps",
            tool_debug_records=tool_debug_records,
            steps=self.max_steps,
        )

    async def run_with_stream(
            self,
            user_message: str,
            context_messages: list[dict],
            memory_context: str | None = None,
    ):
        """Run ReAct loop and yield SSE-ready event tuples.

        Yields:
            ("delta", {"content": str}) for streaming text chunks.
            ("final_result", ReActRunResult) when complete.
        """
        tool_debug_records: list[dict[str, Any]] = []
        accumulated_tool_messages: list[dict[str, Any]] = []

        for step in range(1, self.max_steps + 1):
            step_start = time.monotonic()
            llm_result = await self.llm_provider.chat(
                user_message=user_message,
                context_messages=context_messages,
                tools=self.tool_registry.get_openai_tools(),
                tool_results=accumulated_tool_messages or None,
                memory_context=memory_context,
            )
            step_llm_ms = int((time.monotonic() - step_start) * 1000)

            if llm_result["type"] == "final":
                logger.info(
                    "react_stream step=%d type=final intent=%s elapsed_ms=%d",
                    step, llm_result["intent"], step_llm_ms,
                )
                # Stream the final reply text
                full_reply = llm_result["reply"]
                chunk_size = 10
                for i in range(0, len(full_reply), chunk_size):
                    yield ("delta", {"content": full_reply[i:i + chunk_size]})
                yield ("final_result", ReActRunResult(
                    reply=full_reply,
                    intent=llm_result["intent"],
                    tool_debug_records=tool_debug_records,
                    steps=step,
                ))
                return

            tool_calls = llm_result.get("tool_calls", [])
            if not tool_calls:
                logger.warning("react_stream step=%d type=empty_tool_calls elapsed_ms=%d", step, step_llm_ms)
                reply = "模型没有返回最终答案，也没有给出可执行工具调用。"
                for i in range(0, len(reply), 10):
                    yield ("delta", {"content": reply[i:i + 10]})
                yield ("final_result", ReActRunResult(
                    reply=reply,
                    intent="react_error",
                    tool_debug_records=tool_debug_records,
                    steps=step,
                ))
                return

            tool_calls = tool_calls[: self.max_tool_calls_per_step]
            assistant_message = llm_result.get("assistant_message")

            tool_names = [tc["name"] for tc in tool_calls]
            logger.info(
                "react_stream step=%d type=tool_calls count=%d names=%s elapsed_ms=%d",
                step, len(tool_calls), tool_names, step_llm_ms,
            )

            exec_start = time.monotonic()
            _observations, llm_tool_messages, step_debug_records, pending_confirmation = (
                await self.tool_executor.execute_tool_calls(tool_calls)
            )
            exec_ms = int((time.monotonic() - exec_start) * 1000)
            tool_debug_records.extend(step_debug_records)

            for rec in step_debug_records:
                if rec.get("error"):
                    logger.warning(
                        "react_stream step=%d tool=%s success=%s error=%s elapsed_ms=%d",
                        step, rec["toolName"], rec["success"], rec.get("error"), exec_ms,
                    )

            if pending_confirmation:
                logger.info(
                    "react_stream step=%d confirmation_required tool=%s",
                    step, pending_confirmation["toolName"],
                )
                reply = "我准备为你执行一个需要确认的操作，请先确认。"
                for i in range(0, len(reply), 10):
                    yield ("delta", {"content": reply[i:i + 10]})
                yield ("final_result", ReActRunResult(
                    reply=reply,
                    intent="pending_confirmation",
                    tool_debug_records=tool_debug_records,
                    steps=step,
                    requires_confirmation=True,
                    pending_confirmation=pending_confirmation,
                ))
                return

            if assistant_message:
                accumulated_tool_messages.append(assistant_message)
            accumulated_tool_messages.extend(llm_tool_messages)

        logger.warning("react_stream max_steps=%d reached", self.max_steps)
        reply = "已达到最大推理步数限制，当前停止执行。你可以缩小问题范围后重试。"
        for i in range(0, len(reply), 10):
            yield ("delta", {"content": reply[i:i + 10]})
        yield ("final_result", ReActRunResult(
            reply=reply,
            intent="react_max_steps",
            tool_debug_records=tool_debug_records,
            steps=self.max_steps,
        ))
