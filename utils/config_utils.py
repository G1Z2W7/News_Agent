import os
from pathlib import Path

from dotenv import load_dotenv

env_path=Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

ASYNC_DATABASE_URL=os.getenv("ASYNC_DATABASE_URL")
REDIS_HOST=os.getenv("REDIS_HOST")
REDIS_PORT=os.getenv("REDIS_PORT")
REDIS_DB=os.getenv("REDIS_DB")
