GENERIC_COMPLEX_TASK_TYPES = {
    "retrieve",
    "read",
    "expand",
    "analyze",
    "synthesize",
    "verify",
}

LEGACY_COMPLEX_TASK_TYPES = {
    "public_news_list",
    "public_news_detail",
    "public_news_batch_detail",
    "related_news_expand",
    "analyze_bundle",
    "report_synthesis",
}

ALLOWED_COMPLEX_TASK_TYPES = GENERIC_COMPLEX_TASK_TYPES | LEGACY_COMPLEX_TASK_TYPES

COMPLEX_TASK_STRATEGIES: dict[str, set[str]] = {
    "retrieve": {"public_news_list"},
    "read": {"public_news_detail", "public_news_batch_detail"},
    "expand": {"related_news"},
    "analyze": {"bundle_summary"},
    "synthesize": {"report"},
    "verify": {"artifact_review"},
}

LEGACY_TYPE_TO_SPEC: dict[str, tuple[str, str]] = {
    "public_news_list": ("retrieve", "public_news_list"),
    "public_news_detail": ("read", "public_news_detail"),
    "public_news_batch_detail": ("read", "public_news_batch_detail"),
    "related_news_expand": ("expand", "related_news"),
    "analyze_bundle": ("analyze", "bundle_summary"),
    "report_synthesis": ("synthesize", "report"),
}

TERMINAL_COMPLEX_TASK_TYPES = {
    "analyze",
    "synthesize",
    "verify",
    "analyze_bundle",
    "report_synthesis",
}

EXECUTION_MODES = {"serial", "parallel"}


def is_supported_task_type(task_type: str) -> bool:
    return task_type in ALLOWED_COMPLEX_TASK_TYPES


def is_generic_task_type(task_type: str) -> bool:
    return task_type in GENERIC_COMPLEX_TASK_TYPES


def resolve_task_signature(task_type: str, strategy: str | None = None) -> tuple[str, str | None]:
    if task_type in LEGACY_TYPE_TO_SPEC:
        return LEGACY_TYPE_TO_SPEC[task_type]
    return task_type, strategy


def is_supported_strategy(task_type: str, strategy: str | None) -> bool:
    primitive, resolved_strategy = resolve_task_signature(task_type, strategy)
    if primitive not in GENERIC_COMPLEX_TASK_TYPES:
        return False
    allowed = COMPLEX_TASK_STRATEGIES.get(primitive) or set()
    return resolved_strategy in allowed
