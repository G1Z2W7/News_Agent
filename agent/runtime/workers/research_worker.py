import json
from typing import Any

from crud.news_cache import get_categories
from agent.runtime.task_types import resolve_task_signature
from agent.runtime.tool_executor import ToolExecutionLogContext
from agent.schemas.worker import WorkerExecutionContext, WorkerExecutionResult
from agent.runtime.workers.base_worker import BaseWorker


class ResearchWorker(BaseWorker):
    worker_type = "research_worker"
    supported_primitives = {"retrieve", "read", "expand"}

    async def execute(
        self,
        context: WorkerExecutionContext,
        *,
        node: Any,
        completed_outputs: dict[str, dict[str, Any]],
        step_no: int,
    ) -> WorkerExecutionResult:
        primitive, strategy = resolve_task_signature(context.primitive, context.strategy)
        input_payload = context.input_payload or {}

        if primitive == "retrieve" and strategy == "public_news_list":
            tool_arguments = await self._build_public_news_list_arguments(input_payload, context)
            output = await self._execute_single_tool(node, context, step_no, "news.list", tool_arguments)
            observation = self.task_observer.observe_success(primitive, strategy, output)
            return WorkerExecutionResult(status="succeeded", output=output, observation=observation)

        if primitive == "read" and strategy == "public_news_detail":
            news_id = self._resolve_single_news_id(node, input_payload, completed_outputs)
            output = await self._execute_single_tool(node, context, step_no, "news.get_detail", {"newsId": news_id})
            observation = self.task_observer.observe_success(primitive, strategy, output)
            return WorkerExecutionResult(status="succeeded", output=output, observation=observation)

        if primitive == "read" and strategy == "public_news_batch_detail":
            news_ids = self._resolve_news_ids(node, input_payload, completed_outputs)
            output = await self._execute_single_tool(node, context, step_no, "news.batch_get_detail", {"newsIds": news_ids})
            observation = self.task_observer.observe_success(primitive, strategy, output)
            return WorkerExecutionResult(status="succeeded", output=output, observation=observation)

        if primitive == "expand" and strategy == "related_news":
            source_news_id = self._resolve_single_news_id(node, input_payload, completed_outputs)
            detail = await self._execute_single_tool(node, context, step_no, "news.get_detail", {"newsId": source_news_id})
            related_limit = int(input_payload.get("limit", 5) or 5)
            related_news = (detail.get("relatedNews") or [])[:related_limit]
            output = {
                "sourceNews": {
                    "id": detail.get("id"),
                    "title": detail.get("title"),
                    "description": detail.get("description"),
                },
                "relatedNews": related_news,
                "total": len(related_news),
            }
            observation = self.task_observer.observe_success(primitive, strategy, output)
            return WorkerExecutionResult(status="succeeded", output=output, observation=observation)

        raise ValueError(f"unsupported research worker primitive: {context.primitive}/{context.strategy}")

    async def _build_public_news_list_arguments(self, input_payload: dict[str, Any], context: WorkerExecutionContext) -> dict[str, Any]:
        arguments = {
            "keyword": input_payload.get("keyword"),
            "page": int(input_payload.get("page", 1) or 1),
            "pageSize": int(input_payload.get("pageSize", 5) or 5),
            "sort": input_payload.get("sort", "latest") or "latest",
        }
        category_name = (input_payload.get("categoryName") or "").strip()
        category_id = input_payload.get("categoryId")
        if category_id is not None:
            arguments["categoryId"] = int(category_id)
            return arguments
        if category_name:
            categories = await get_categories(self.tool_executor.tool_registry.db, skip=0, limit=100)
            for item in categories or []:
                item_name = (item.get("name") or "").strip()
                if item_name == category_name or category_name in item_name:
                    arguments["categoryId"] = int(item["id"])
                    break
        return arguments

    async def _execute_single_tool(
        self,
        node: Any,
        context: WorkerExecutionContext,
        step_no: int,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        tool_call_id = f"{node.node_key}_{tool_name}"
        observations, _tool_messages, debug_records, pending_confirmation = await self.tool_executor.execute_tool_calls(
            [{
                "id": tool_call_id,
                "name": tool_name,
                "arguments": arguments,
            }],
            log_context=ToolExecutionLogContext(
                session_id=self.tool_executor.tool_registry.session_id or "",
                user_id=self.tool_executor.tool_registry.current_user.id if self.tool_executor.tool_registry.current_user else None,
                run_id=context.task_run_id,
                step_no=step_no,
                llm_intent=f"{context.primitive}:{context.strategy or 'default'}",
                provider=self.llm_provider.name,
                message_preview=(context.objective or "")[:200],
            ),
        )
        if pending_confirmation:
            raise ValueError(f"complex tasks do not allow confirmation-required tool: {tool_name}")
        if not debug_records:
            raise ValueError(f"tool {tool_name} returned no execution record")
        if debug_records[0].get("error"):
            raise ValueError(debug_records[0]["error"])
        observation = observations[0]
        return observation.result or {}

    def _resolve_news_ids(self, node: Any, input_payload: dict[str, Any], completed_outputs: dict[str, dict[str, Any]]) -> list[int]:
        explicit_ids = input_payload.get("newsIds")
        if isinstance(explicit_ids, list) and explicit_ids:
            return [int(item) for item in explicit_ids[:10]]

        referenced_value = self._resolve_primary_reference_value(node, completed_outputs)
        take = input_payload.get("take", "all")
        if referenced_value is not None:
            return self._extract_news_ids_from_reference(referenced_value, take)

        from_task = input_payload.get("fromTask")
        if not from_task:
            raise ValueError("batch detail node missing fromTask or artifactRefs")
        upstream = completed_outputs.get(from_task) or {}
        items = upstream.get("list") or []
        return self._extract_news_ids_from_reference(items, take)

    def _resolve_single_news_id(self, node: Any, input_payload: dict[str, Any], completed_outputs: dict[str, dict[str, Any]]) -> int:
        if input_payload.get("newsId") is not None:
            return int(input_payload["newsId"])

        source_index = int(input_payload.get("sourceIndex", 0) or 0)
        referenced_value = self._resolve_primary_reference_value(node, completed_outputs)
        if referenced_value is not None:
            return self._extract_single_news_id_from_reference(referenced_value, source_index)

        from_task = input_payload.get("fromTask")
        if not from_task:
            raise ValueError("task missing newsId, fromTask or artifactRefs")
        upstream = completed_outputs.get(from_task) or {}
        if "list" in upstream and isinstance(upstream["list"], list):
            return self._extract_single_news_id_from_reference(upstream["list"], source_index)
        raise ValueError(f"unable to resolve news id from upstream task {from_task}")

    def _extract_news_ids_from_reference(self, value: Any, take: Any) -> list[int]:
        if not isinstance(value, list) or not value:
            raise ValueError("upstream artifact does not contain news list")
        if take == "all":
            return [int(item["id"]) for item in value[:10] if isinstance(item, dict) and item.get("id") is not None]
        if isinstance(take, list):
            result: list[int] = []
            for idx in take:
                if 0 <= idx < len(value) and isinstance(value[idx], dict) and value[idx].get("id") is not None:
                    result.append(int(value[idx]["id"]))
            return result
        raise ValueError("invalid take parameter for batch detail node")

    def _extract_single_news_id_from_reference(self, value: Any, source_index: int) -> int:
        if isinstance(value, list):
            if not value or source_index >= len(value):
                raise ValueError(f"upstream artifact missing index {source_index}")
            item = value[source_index]
            if not isinstance(item, dict) or item.get("id") is None:
                raise ValueError("upstream artifact missing news id")
            return int(item["id"])
        if isinstance(value, dict) and value.get("id") is not None:
            return int(value["id"])
        raise ValueError("unable to resolve news id from artifactRef")

    def _resolve_primary_reference_value(self, node: Any, completed_outputs: dict[str, dict[str, Any]]) -> Any:
        refs = self._parse_artifact_refs(node)
        if not refs:
            return None
        first_ref = refs[0]
        upstream = completed_outputs.get(first_ref["taskId"]) or {}
        return self._extract_artifact_path(upstream, first_ref.get("path"))

    def _parse_artifact_refs(self, node: Any) -> list[dict[str, Any]]:
        if not getattr(node, "artifact_refs_json", None):
            return []
        try:
            value = json.loads(node.artifact_refs_json)
            return value if isinstance(value, list) else []
        except json.JSONDecodeError:
            return []

    def _extract_artifact_path(self, payload: Any, path: str | None) -> Any:
        if not path:
            return payload
        current = payload
        for part in path.split("."):
            if isinstance(current, dict):
                current = current.get(part)
                continue
            if isinstance(current, list) and part.isdigit():
                idx = int(part)
                current = current[idx] if 0 <= idx < len(current) else None
                continue
            return None
        return current
