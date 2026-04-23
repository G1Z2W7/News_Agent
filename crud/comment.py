from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.comment import Comment
from models.news import News
from models.users import User


#校验新闻是否存在
async def get_news_by_id(db:AsyncSession, news_id:int):
    stmt=select(News).where(News.id==news_id)
    result=await db.execute(stmt)
    return result.scalar_one_or_none()


#按ID查询评论
async def get_comments_by_id(db:AsyncSession, comment_id:int):
    stmt=select(Comment).where(Comment.id==comment_id)
    result=await db.execute(stmt)
    return result.scalar_one_or_none()


#新增评论
async def create_comment(
        db:AsyncSession,
        user_id:int,
        news_id:int,
        content:str,
        parent_id:Optional[int]=None,
):
    content=content.strip()
    if not content:
        raise ValueError("评论内容不能为空")

    news=await get_news_by_id(db, news_id)
    if not news:
        raise ValueError("新闻不存在")

    root_id=None
    if parent_id is not None:
        parent_comment=await get_comments_by_id(db, parent_id)
        if not parent_comment:
            raise ValueError("父评论不存在")
        if parent_comment.news_id!=news_id:
            raise ValueError("父评论所属新闻与当前新闻不一致")
        if parent_comment.status=="deleted":
            raise ValueError("父评论已被删除")
        if parent_comment.parent_id is None:
            root_id=parent_comment.id
        else:
            root_id=parent_comment.root_id

    comment=Comment(
        user_id=user_id,
        news_id=news_id,
        parent_id=parent_id,
        root_id=root_id,
        content=content,
        status="normal",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    return comment


#获取一级评论列表
async def get_comment_list(db:AsyncSession, news_id:int,skip:int=0,limit:int=10):
    count_stmt=select(func.count(Comment.id)).where(Comment.news_id==news_id,Comment.parent_id.is_(None))
    count_result=await db.execute(count_stmt)
    total=count_result.scalar_one_or_none()
    stmt=(
        select(Comment,User.username,User.nickname,User.avatar)
        .join(User,Comment.user_id==User.id)
        .where(Comment.news_id==news_id,Comment.parent_id.is_(None))
        .order_by(Comment.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result=await db.execute(stmt)
    rows=result.all()
    return rows,total

#获取某一条一级评论的回复数
async def get_comment_reply_count(db:AsyncSession, root_id:int):
    stmt=select(func.count(Comment.id)).where(Comment.root_id==root_id)
    result=await db.execute(stmt)
    return result.scalar_one()

#获取回复列表
async def get_comment_reply_list(db:AsyncSession, comment_id:int,skip:int=0,limit:int=10):
    count_stmt=select(
        func.count(Comment.id)
    ).where(Comment.root_id==comment_id)
    count_result=await db.execute(count_stmt)
    total=count_result.scalar_one()
    stmt=(
        select(Comment,User.username,User.nickname,User.avatar)
        .join(User,Comment.user_id==User.id)
        .where(Comment.root_id==comment_id)
        .order_by(Comment.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    result=await db.execute(stmt)
    rows=result.all()
    return rows,total

async def delete_comment(db:AsyncSession, comment_id:int,user_id:int):
    comment=await get_comments_by_id(db, comment_id)
    if not comment:
        raise ValueError("评论不存在")
    if comment.user_id!=user_id:
        raise ValueError("您没有权限删除该评论")
    if comment.status=="deleted":
        raise ValueError("该评论已被删除")
    comment.status="deleted"
    comment.content=""
    comment.updated_at=datetime.now()
    await db.commit()
    await db.refresh(comment)
    return True


async def get_reply_map_by_root_ids(db: AsyncSession, root_ids:
list[int]):
    if not root_ids:
        return {}

    stmt = (
        select(Comment, User.username, User.nickname, User.avatar)
        .join(User, Comment.user_id == User.id)
        .where(Comment.root_id.in_(root_ids))
        .order_by(Comment.created_at.asc())
    )

    result = await db.execute(stmt)
    rows = result.all()

    reply_map = {}
    for row in rows:
        comment_obj, username, nickname, avatar = row
        reply_map.setdefault(comment_obj.root_id, []).append(row)

    return reply_map
