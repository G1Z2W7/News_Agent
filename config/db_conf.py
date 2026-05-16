from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession, create_async_engine

# 数据库URL
from utils.config_utils import ASYNC_DATABASE_URL, AGENT_DB_ECHO

# 创建异步引擎
engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=AGENT_DB_ECHO,
    pool_size=10,
    max_overflow=20,
)

# 创建异步会话工厂
AsyncSessionLocal=async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# 依赖项，用于获取异步会话
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
