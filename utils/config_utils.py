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


