import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.users import User, UserToken
from schemas.users import UserRequest, UserUpdateRequest
from utils import security
from utils.security import get_hash_password, verify_password


#根据用户名查询数据库
async def get_user_by_username(db: AsyncSession, username: str):
    query= select(User).where(User.username == username)
    result=await db.execute(query)
    return result.scalar_one_or_none()


#创建用户
async def create_user(db: AsyncSession, user_data:UserRequest):
    #线密码加密
    hashed_password = get_hash_password(user_data.password)
    #创建用户
    user = User(
        username=user_data.username,
        password=hashed_password,
    )
    #添加到数据库会话
    db.add(user)
    await db.commit()
    await db.refresh(user)  # 刷新用户对象,确保返回的是最新数据
    return user


#生成Token
async def create_token(db: AsyncSession, user_id: int):
    #生成Token+过期时间->查询数据库中是否有相同用户的Token->如果有,则更新过期时间->如果没有,则创建新的Token
    token = str(uuid.uuid4())
    expire = datetime.now() + timedelta(days=7)
    query= select(UserToken).where(UserToken.user_id == user_id)
    result=await db.execute(query)
    user_token=result.scalar_one_or_none()
    if user_token:
        user_token.token=token
        user_token.expires_at=expire
    else:
        user_token=UserToken(
            user_id=user_id,
            token=token,
            expires_at=expire
        )
        db.add(user_token)
    await db.commit()
    return token


async def authenticate_user(db: AsyncSession, username: str, password: str):
    user = await get_user_by_username(db, username)
    if not user:
        return None
    if not verify_password(password, user.password):
        return None
    return user


#根据Token查询用户:验证 Token -> 查询用户
async def get_user_by_token(db: AsyncSession, token: str):
    query= select(UserToken).where(UserToken.token == token)
    result=await db.execute(query)
    db_token = result.scalar_one_or_none()
    if not db_token:
        return None
    if db_token.expires_at < datetime.now():
        return None
    query= select(User).where(User.id == db_token.user_id)
    result=await db.execute(query)
    user = result.scalar_one_or_none()
    return user


#更新用户信息
async def update_user(db: AsyncSession, user_name: str, user_data:UserUpdateRequest):
    #values(字段=值,字段=值)，但user_data是Pydantic模型类，不能直接赋值，先得到字典-> **解包
    #没有设置值的字段,则不会更新 添加exclude_unset=True,   exclude_none=True
    query=update(User).where(User.username == user_name).values(**user_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    ))
    result=await db.execute(query)
    await db.commit()
    #检查更新
    if result.rowcount == 0:
        raise HTTPException(status_code=404,detail="用户不存在")
    #返回更新后的用户信息
    updated_user = await get_user_by_username(db, user_name)
    return updated_user


#修改密码
#思路：验证用户密码->新密码加密->更新用户密码
async def change_password(db: AsyncSession, user: User, old_password: str, new_password: str):
     if not security.verify_password(old_password, user.password):
         return None
     #新密码加密
     hashed_password = get_hash_password(new_password)
     #更新用户密码
     user.password = hashed_password
     db.add(user)   # 由SQLAlchemy真正接管这个User对象，确保数据库操作生效,确保更新 规避session过期或关闭导致的不能提交的问题
     await db.commit()
     await db.refresh(user)  # 刷新用户对象,确保返回的是最新数据
     return True


