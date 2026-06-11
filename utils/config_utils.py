import os
from pathlib import Path

from dotenv import load_dotenv

env_path=Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

ASYNC_DATABASE_URL=os.getenv("ASYNC_DATABASE_URL")
REDIS_HOST=os.getenv("REDIS_HOST")
REDIS_PORT=os.getenv("REDIS_PORT")
REDIS_DB=os.getenv("REDIS_DB")

RABBITMQ_URL = os.getenv("RABBITMQ_URL")
RABBITMQ_EXCHANGE = os.getenv("RABBITMQ_EXCHANGE")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE")
RABBITMQ_ROUTING_KEY = os.getenv("RABBITMQ_ROUTING_KEY")

RABBITMQ_FAVORITE_ROUTING_KEY = os.getenv("RABBITMQ_FAVORITE_ROUTING_KEY")

RABBITMQ_RETRY_QUEUE = os.getenv("RABBITMQ_RETRY_QUEUE")
RABBITMQ_DEAD_LETTER_QUEUE = os.getenv("RABBITMQ_DEAD_LETTER_QUEUE")
RABBITMQ_RETRY_ROUTING_KEY = os.getenv("RABBITMQ_RETRY_ROUTING_KEY")
RABBITMQ_DEAD_LETTER_ROUTING_KEY = os.getenv("RABBITMQ_DEAD_LETTER_ROUTING_KEY")
RABBITMQ_MAX_RETRY = int(os.getenv("RABBITMQ_MAX_RETRY", "3"))
RABBITMQ_RETRY_TTL_MS = int(os.getenv("RABBITMQ_RETRY_TTL_MS", "10000"))


LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("QWEN_API_KEY")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or os.getenv("QWEN_BASE_URL")
LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("QWEN_MODEL")
IMAGE_GEN_MODEL = os.getenv("IMAGE_GEN_MODEL") or os.getenv("QWEN_IMAGE_MODEL") or LLM_MODEL
APP_PUBLIC_BASE_URL = os.getenv("APP_PUBLIC_BASE_URL", "").rstrip("/")
AGENT_DB_ECHO = os.getenv("AGENT_DB_ECHO", "false").lower() == "true"

AGENT_DEFAULT_SCENE = os.getenv("AGENT_DEFAULT_SCENE", "news_assistant")
AGENT_MAX_CONTEXT_MESSAGES = int(os.getenv("AGENT_MAX_CONTEXT_MESSAGES", "12"))
AGENT_MAX_TOOL_RETRY = int(os.getenv("AGENT_MAX_TOOL_RETRY", "2"))
AGENT_ENABLE_STREAMING = os.getenv("AGENT_ENABLE_STREAMING", "false").lower() == "true"
AGENT_LLM_TIMEOUT_SECONDS = float(os.getenv("AGENT_LLM_TIMEOUT_SECONDS", "30"))
AGENT_LLM_TEMPERATURE = float(os.getenv("AGENT_LLM_TEMPERATURE", "0.7"))
AGENT_LLM_MAX_TOKENS = int(os.getenv("AGENT_LLM_MAX_TOKENS", "1000"))

AGENT_REACT_MAX_STEPS = int(os.getenv("AGENT_REACT_MAX_STEPS", "5"))
AGENT_REACT_MAX_TOOL_CALLS_PER_STEP = int(os.getenv("AGENT_REACT_MAX_TOOL_CALLS_PER_STEP", "3"))

"""
- 是否开启摘要记忆
- 是否开启偏好画像
- 消息超过多少条开始做摘要
- 摘要后保留多少最近消息
- 构造长期画像时最多读取多少收藏 / 历史 / 搜索记录
"""

AGENT_MEMORY_ENABLE_SUMMARY = os.getenv("AGENT_MEMORY_ENABLE_SUMMARY", "true").lower() == "true"
AGENT_MEMORY_ENABLE_PROFILE = os.getenv("AGENT_MEMORY_ENABLE_PROFILE", "true").lower() == "true"
AGENT_MEMORY_SUMMARY_TRIGGER_MESSAGES = int(os.getenv("AGENT_MEMORY_SUMMARY_TRIGGER_MESSAGES", "8"))
AGENT_MEMORY_RECENT_MESSAGES = int(os.getenv("AGENT_MEMORY_RECENT_MESSAGES", "4"))
AGENT_MEMORY_MAX_FAVORITE_ITEMS = int(os.getenv("AGENT_MEMORY_MAX_FAVORITE_ITEMS", "10"))
AGENT_MEMORY_MAX_HISTORY_ITEMS = int(os.getenv("AGENT_MEMORY_MAX_HISTORY_ITEMS", "10"))
AGENT_MEMORY_MAX_SEARCH_ITEMS = int(os.getenv("AGENT_MEMORY_MAX_SEARCH_ITEMS", "10"))

AGENT_SESSION_STORE_BACKEND = os.getenv("AGENT_SESSION_STORE_BACKEND", "database")

APP_CORS_ORIGINS = [
    item.strip()
    for item in os.getenv(
        "APP_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if item.strip()
]
