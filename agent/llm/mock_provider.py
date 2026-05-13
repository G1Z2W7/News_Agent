from agent.llm.base import BaseLLMProvider


class MockLLMProvider(BaseLLMProvider):
    name = "mock"

    async def chat(
        self,
        user_message: str,
        context_messages: list[dict],
        tools: list[dict] | None = None,
        tool_results: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict:
        text = user_message.strip()
        return {
            "type": "final",
            "reply": f"Mock reply: {text}",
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
        """Mock streaming — yields the reply in small chunks."""
        result = await self.chat(
            user_message=user_message,
            context_messages=context_messages,
            tools=tools,
            tool_results=tool_results,
            memory_context=memory_context,
        )
        if result["type"] == "final":
            reply = result["reply"]
            for i in range(0, len(reply), 8):
                yield ("delta", {"content": reply[i:i + 8]})
            yield ("final", result)
        else:
            yield ("final", result)

    async def summarize_messages(
        self,
        existing_summary: str,
        messages: list[dict],
    ) -> str:
        return existing_summary

    async def generate_news_draft(
        self,
        user_message: str,
        current_draft: dict | None = None,
        categories: list[dict] | None = None,
    ) -> dict:
        category_id = None
        if categories:
            category_id = categories[0].get("id")
        return {
            "reply": "我已经根据你的要求生成了一版新闻草稿。",
            "replace": current_draft is None,
            "title": "AI 行业快讯",
            "description": "一篇用于测试的 AI 快讯草稿。",
            "content": f"这是根据你的需求生成的测试草稿：{user_message}",
            "image": current_draft.get("image") if current_draft else None,
            "categoryId": category_id,
            "sourceMode": "template_only",
        }
