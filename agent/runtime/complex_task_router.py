class ComplexTaskRouter:
    """
    A lightweight prefilter before invoking the LLM planner.

    The final complexity decision is still made by the planner.
    """

    COMPLEXITY_HINTS = (
        "整理",
        "总结",
        "报告",
        "对比",
        "比较",
        "分析",
        "然后",
        "并且",
        "并检索",
        "前五",
        "前5",
        "相关的新闻",
        "相关资讯",
        "综述",
    )

    def should_evaluate(self, message: str) -> bool:
        text = (message or "").strip()
        if len(text) >= 40:
            return True
        return any(keyword in text for keyword in self.COMPLEXITY_HINTS)
