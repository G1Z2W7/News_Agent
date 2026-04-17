from datetime import datetime
from typing import Optional

from sqlalchemy import Index, Integer, String, Enum, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = 'user'
    #创建索引
    __table_args__ = (
        Index('idx_user_username', 'username'),
        Index('idx_phone', 'phone'),
    )

    id:Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True,nullable=False,comment="用户ID")
    username:Mapped[str]=mapped_column(String(50),nullable=False,comment="用户名")
    password:Mapped[str]=mapped_column(String(255),nullable=False,comment="密码(加密存储)")
    nickname:Mapped[Optional[str]]=mapped_column(String(50),comment="昵称")
    avatar:Mapped[Optional[str]]=mapped_column(String(255),comment="头像URL",default="https://fastly.jsdelivr.net/npm/@vant/assets/cat.jpeg")
    gender:Mapped[Optional[str]]=mapped_column(Enum('male','female','unknown'),comment="性别",default='unknown')
    bio:Mapped[Optional[str]]=mapped_column(String(500),comment="个人简介",default="这个人很懒，什么都没有写")
    phone:Mapped[Optional[str]]=mapped_column(String(20),unique=True,comment="手机号")
    created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.now,comment="创建时间")
    updated_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.now,onupdate=datetime.now,comment="更新时间")



class UserToken(Base):
    __tablename__ = 'user_token'
    __table_args__ = (
        Index('idx_user_token', 'token'),
        Index('idx_user_token_user_id', 'user_id'),
    )
    id:Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True,comment="用户令牌ID")
    user_id:Mapped[int]=mapped_column(Integer,ForeignKey('user.id'),nullable=False,comment="用户ID")
    token:Mapped[str]=mapped_column(String(255),unique=True,nullable=False,comment="用户令牌")
    expires_at:Mapped[datetime]=mapped_column(DateTime,nullable=False,comment="过期时间")
    created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.now,comment="创建时间")




