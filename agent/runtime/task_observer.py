from typing import Any


class TaskObserver:
    RETRYABLE_KEYWORDS = ("timeout", "timed out", "temporar", "connection", "429", "rate limit")

    def observe_success(self, primitive: str, strategy: str | None, output: dict[str, Any]) -> dict[str, Any]:
        observation = {
            "status": "success",
            "quality": "enough",
            "empty": False,
            "conflict": False,
            "missingFields": [],
            "riskFlags": [],
            "replanHint": None,
            "failureType": None,
        }

        if primitive in {"retrieve", "read"}:
            items = output.get("list")
            if isinstance(items, list) and not items:
                observation["quality"] = "insufficient"
                observation["empty"] = True
                observation["failureType"] = "fatal" if primitive == "retrieve" else "degradable"
                observation["riskFlags"].append("empty_result")
                observation["replanHint"] = "switch_strategy_or_degrade"
            if primitive == "read" and output.get("missingIds"):
                observation["quality"] = "insufficient"
                observation["failureType"] = "degradable"
                observation["riskFlags"].append("partial_missing_ids")

        if primitive == "expand":
            related = output.get("relatedNews")
            if isinstance(related, list) and not related:
                observation["quality"] = "insufficient"
                observation["empty"] = True
                observation["failureType"] = "degradable"
                observation["riskFlags"].append("empty_related_news")
                observation["replanHint"] = "drop_optional_dependency"

        if primitive in {"analyze", "synthesize", "verify"} and not (output.get("reply") or output.get("verified")):
            observation["quality"] = "insufficient"
            observation["failureType"] = "retryable"
            observation["riskFlags"].append("missing_reply")
            observation["replanHint"] = "retry_or_replace"

        return observation

    def observe_failure(self, primitive: str, strategy: str | None, error_message: str) -> dict[str, Any]:
        failure_type = self.classify_failure(primitive, strategy, error_message)
        replan_hint = None
        if failure_type == "replaceable":
            replan_hint = "replace_task"
        elif failure_type == "degradable":
            replan_hint = "drop_optional_dependency"
        elif failure_type == "retryable":
            replan_hint = "retry"
        return {
            "status": "failed",
            "quality": "insufficient",
            "empty": False,
            "conflict": False,
            "missingFields": [],
            "riskFlags": [failure_type],
            "replanHint": replan_hint,
            "failureType": failure_type,
            "error": error_message[:500],
        }

    def classify_failure(self, primitive: str, strategy: str | None, error_message: str) -> str:
        text = (error_message or "").lower()
        if any(keyword in text for keyword in self.RETRYABLE_KEYWORDS):
            return "retryable"
        if primitive == "expand":
            return "degradable"
        if primitive == "read" and strategy == "public_news_batch_detail":
            return "degradable"
        if primitive in {"read", "retrieve"}:
            return "replaceable"
        return "fatal"
