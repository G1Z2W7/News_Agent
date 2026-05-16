import logging
from typing import Any

from agent.schemas.task import ComplexTaskPlan

logger = logging.getLogger(__name__)


class TaskPlanner:
    def __init__(self, llm_provider):
        self.llm_provider = llm_provider

    async def plan(
        self,
        user_message: str,
        context_messages: list[dict],
        memory_context: str | None = None,
    ) -> dict[str, Any]:
        plan = await self.llm_provider.plan_complex_task(
            user_message=user_message,
            context_messages=context_messages,
            memory_context=memory_context,
        )
        logger.info(
            "task_planner generated complexity=%s task_count=%s",
            plan.get("complexity"),
            len(plan.get("tasks") or []),
        )
        return plan

    def normalize(self, raw_plan: dict[str, Any]) -> ComplexTaskPlan:
        return ComplexTaskPlan.model_validate(raw_plan)

    def build_fallback_plan(self, user_message: str) -> dict[str, Any] | None:
        text = (user_message or "").strip()
        if not text:
            return None

        if ("前五" in text or "前5" in text) and "相关" in text and "报告" in text:
            return {
                "goal": text,
                "complexity": "complex",
                "deliverable": "report",
                "reason": "fallback planner: top news digest workflow",
                "tasks": [
                    {
                        "id": "t1",
                        "type": "retrieve",
                        "strategy": "public_news_list",
                        "objective": "获取头条分类下前五条公共新闻",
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
                        "objective": "读取前五条公共新闻详情",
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
                        "objective": "获取第一条新闻的相关新闻",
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
                        "objective": "基于新闻详情和相关新闻生成报告",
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

        if "整理" in text and "报告" in text and ("新闻" in text or "资讯" in text):
            return {
                "goal": text,
                "complexity": "complex",
                "deliverable": "report",
                "reason": "fallback planner: generic public news report workflow",
                "tasks": [
                    {
                        "id": "t1",
                        "type": "retrieve",
                        "strategy": "public_news_list",
                        "objective": "获取相关公共新闻列表",
                        "dependencies": [],
                        "executionMode": "serial",
                        "expectedOutput": "news_list",
                        "artifactRefs": [],
                        "retryPolicy": {"maxRetries": 1},
                        "input": {"pageSize": 5, "sort": "latest"},
                    },
                    {
                        "id": "t2",
                        "type": "read",
                        "strategy": "public_news_batch_detail",
                        "objective": "读取公共新闻详情",
                        "dependencies": ["t1"],
                        "executionMode": "serial",
                        "expectedOutput": "news_detail_bundle",
                        "artifactRefs": [{"taskId": "t1", "path": "list", "alias": "sourceList"}],
                        "retryPolicy": {"maxRetries": 1},
                        "input": {"fromTask": "t1", "take": "all"},
                    },
                    {
                        "id": "t3",
                        "type": "synthesize",
                        "strategy": "report",
                        "objective": "生成汇总报告",
                        "dependencies": ["t2"],
                        "executionMode": "serial",
                        "expectedOutput": "report",
                        "artifactRefs": [{"taskId": "t2", "path": "list", "alias": "newsBundle"}],
                        "retryPolicy": {"maxRetries": 0},
                        "input": {},
                    },
                ],
            }

        return None
