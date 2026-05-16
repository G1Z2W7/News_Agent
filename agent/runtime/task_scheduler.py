from typing import Any


class TaskScheduler:
    def get_ready_nodes(self, nodes: list[Any], node_map: dict[str, Any]) -> list[Any]:
        pending_nodes = [item for item in nodes if item.status == "pending"]
        ready_nodes = [item for item in pending_nodes if self._is_ready(item, node_map)]
        return ready_nodes

    def group_parallelizable_nodes(self, ready_nodes: list[Any]) -> list[list[Any]]:
        if not ready_nodes:
            return []
        batches: list[list[Any]] = []
        parallel_batch: list[Any] = []
        for node in ready_nodes:
            if getattr(node, "execution_mode", "serial") == "parallel":
                parallel_batch.append(node)
                continue
            if parallel_batch:
                batches.append(parallel_batch)
                parallel_batch = []
            batches.append([node])
        if parallel_batch:
            batches.append(parallel_batch)
        return batches

    def _is_ready(self, node, node_map: dict[str, Any]) -> bool:
        import json

        dependencies = json.loads(node.dependencies_json) if node.dependencies_json else []
        for dep in dependencies:
            dep_node = node_map.get(dep)
            if not dep_node or dep_node.status not in {"succeeded", "cancelled"}:
                return False
        return True
