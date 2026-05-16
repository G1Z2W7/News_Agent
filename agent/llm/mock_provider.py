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

    async def plan_complex_task(
        self,
        user_message: str,
        context_messages: list[dict],
        memory_context: str | None = None,
    ) -> dict:
        text = user_message.strip()
        if "整理" in text and ("报告" in text or "前五" in text or "前5" in text):
            return {
                "goal": text,
                "complexity": "complex",
                "deliverable": "report",
                "reason": "mock complex task",
                "tasks": [
                    {
                        "id": "t1",
                        "type": "retrieve",
                        "strategy": "public_news_list",
                        "objective": "获取公共新闻列表",
                        "dependencies": [],
                        "executionMode": "serial",
                        "expectedOutput": "news_list",
                        "artifactRefs": [],
                        "retryPolicy": {"maxRetries": 1},
                        "input": {"categoryName": "头条", "pageSize": 5, "sort": "latest"},
                    },
                    {
                        "id": "t2",
                        "type": "read",
                        "strategy": "public_news_batch_detail",
                        "objective": "读取新闻详情",
                        "dependencies": ["t1"],
                        "executionMode": "serial",
                        "expectedOutput": "news_detail_bundle",
                        "artifactRefs": [{"taskId": "t1", "path": "list", "alias": "sourceList"}],
                        "retryPolicy": {"maxRetries": 1},
                        "input": {"fromTask": "t1", "take": "all"},
                    },
                    {
                        "id": "t3",
                        "type": "expand",
                        "strategy": "related_news",
                        "objective": "读取第一条相关新闻",
                        "dependencies": ["t2"],
                        "executionMode": "serial",
                        "expectedOutput": "related_news_bundle",
                        "artifactRefs": [{"taskId": "t2", "path": "list", "alias": "sourceBundle"}],
                        "retryPolicy": {"maxRetries": 1},
                        "input": {"fromTask": "t2", "sourceIndex": 0, "limit": 5},
                    },
                    {
                        "id": "t4",
                        "type": "synthesize",
                        "strategy": "report",
                        "objective": "汇总报告",
                        "dependencies": ["t2", "t3"],
                        "executionMode": "serial",
                        "expectedOutput": "report",
                        "artifactRefs": [
                            {"taskId": "t2", "path": "list", "alias": "newsBundle"},
                            {"taskId": "t3", "path": "relatedNews", "alias": "relatedBundle"},
                        ],
                        "retryPolicy": {"maxRetries": 0},
                        "input": {},
                    },
                ],
            }
        return {
            "goal": text,
            "complexity": "simple",
            "deliverable": None,
            "reason": "mock simple task",
            "tasks": [],
        }

    async def synthesize_complex_task(
        self,
        user_message: str,
        goal: str,
        artifacts: list[dict],
        context_messages: list[dict] | None = None,
        memory_context: str | None = None,
    ) -> dict:
        return {
            "reply": f"Mock complex task report for: {goal}. artifact_count={len(artifacts)}",
            "sections": artifacts,
        }
