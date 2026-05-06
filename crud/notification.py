from typing import Optional

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.comment import Comment
from models.news import News
from models.notification import Notification
from models.users import User


#查询新闻发布者
async def get_news_publisher_user_id(db:AsyncSession,news_id:int):
    stmt=select(News.publisher_user_id).where(News.id==news_id)
    result=await db.execute(stmt)
    return result.scalar_one_or_none()

#创建基础通知
async def create_notification(
        db:AsyncSession,
        recipient_user_id:int,
        sender_user_id:int,
        type:str,
        news_id:int,
        comment_id:int,
        target_comment_id:Optional[int]=None,
        root_comment_id:Optional[int]=None,
        content:str="",
):
    stmt = select(Notification).where(
        Notification.recipient_user_id == recipient_user_id,
        Notification.type == type,
        Notification.comment_id == comment_id
    )
    result = await db.execute(stmt)
    exists = result.scalar_one_or_none()

    if exists:
        return exists
    notification=Notification(
        recipient_user_id=recipient_user_id,
        sender_user_id=sender_user_id,
        type=type,
        news_id=news_id,
        comment_id=comment_id,
        target_comment_id=target_comment_id,
        root_comment_id=root_comment_id,
        content=content,
        is_read=False,
    )
    db.add(notification)
    await db.commit()
    await db.refresh(notification)

    return notification


#评论新闻通知
async def create_comment_news_notification(
        db:AsyncSession,
        sender_user:User,
        news_id:int,
        comment_id:int,
        content:str,
):
    recipient_user_id=await get_news_publisher_user_id(db,news_id)
    if not recipient_user_id:
        return None
    if recipient_user_id == sender_user.id:
        return None
    sender_name = sender_user.nickname or sender_user.username
    notify_content=f"{sender_name}评论了你:{content}"

    return await create_notification(
        db,
        recipient_user_id=recipient_user_id,
        sender_user_id=sender_user.id,
        type="comment_news",
        news_id=news_id,
        comment_id=comment_id,
        content=notify_content,
    )

#回复评论通知
async def create_reply_comment_notification(
        db:AsyncSession,
        sender_user:User,
        parent_comment: Comment,
        new_comment: Comment,
        content: str
):
    recipient_user_id=parent_comment.user_id
    if recipient_user_id == sender_user.id:
        return None

    sender_name = sender_user.nickname or sender_user.username
    notify_content=f"{sender_name}回复了你:{content}"

    return await create_notification(
        db,
        recipient_user_id=recipient_user_id,
        sender_user_id=sender_user.id,
        type="reply_comment",
        news_id=new_comment.news_id,
        comment_id=new_comment.id,
        target_comment_id=parent_comment.id,
        root_comment_id=new_comment.root_id,
        content=notify_content,
    )

#获取通知列表
async def get_notification_list(
        db:AsyncSession,
        user_id:int,
        page:int=1,
        page_size:int=10,
):
    count_stmt=select(func.count(Notification.id)).where(Notification.recipient_user_id==user_id)
    count_result=await db.execute(count_stmt)
    total=count_result.scalar_one()

    offset=(page-1)*page_size

    stmt=(
        select(Notification)
        .where(Notification.recipient_user_id==user_id)
        .order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result=await db.execute(stmt)
    rows=result.scalars().all()
    return rows,total


#未读数量
async def get_unread_count(db:AsyncSession,user_id:int,):
    stmt=select(func.count(Notification.id)).where(Notification.recipient_user_id==user_id, Notification.is_read==False)
    result=await db.execute(stmt)
    return result.scalar_one()


#标记单条已读
async def mark_notification_read(db:AsyncSession,user_id:int,notification_id:int,):
    stmt=(
        update(Notification).where(Notification.recipient_user_id==user_id, Notification.id==notification_id)
        .values(is_read=True)
    )
    result=await db.execute(stmt)
    await db.commit()
    return result.rowcount>0


#全部标记已读
async def mark_all_notification_read(db: AsyncSession, user_id: int):
    stmt = (
        update(Notification)
        .where(Notification.recipient_user_id == user_id)
        .values(is_read=True)
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0


