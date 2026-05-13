"""负责上下文记忆剪裁"""
class ContextMemoryManager:
    def __init__(self, max_messages: int = 10):
        self.max_messages = max_messages

    def trim_messages(self, messages: list[dict]) -> list[dict]:
        if len(messages) <= self.max_messages:
            return messages
        return messages[-self.max_messages:]