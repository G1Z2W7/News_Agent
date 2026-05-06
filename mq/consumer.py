import asyncio
import json

import aio_pika
from sqlalchemy import select

from config.db_conf import AsyncSessionLocal
from crud import comment as comment_crud
from crud import notification as notification_crud
from models.users import User
from mq.rabbitmq import setup_comment_notification_queue


async def get_user_by_id(db, user_id: int):
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def handle_comment_created(payload: dict):
    async with AsyncSessionLocal() as db:
        sender_user_id = payload.get("senderUserId")
        parent_id = payload.get("parentId")
        comment_id = payload.get("commentId")
        news_id = payload.get("newsId")
        content = payload.get("content", "")

        sender_user = await get_user_by_id(db, sender_user_id)
        if not sender_user:
            return

            # 一级评论：通知新闻发布者
        if parent_id is None:
            await notification_crud.create_comment_news_notification(
                db=db,
                sender_user=sender_user,
                news_id=news_id,
                comment_id=comment_id,
                content=content
            )
            return

            # 回复评论：通知被回复评论的作者
        parent_comment = await comment_crud.get_comments_by_id(db, parent_id)
        new_comment = await comment_crud.get_comments_by_id(db, comment_id)

        if not parent_comment or not new_comment:
            return

        await notification_crud.create_reply_comment_notification(
            db=db,
            sender_user=sender_user,
            parent_comment=parent_comment,
            new_comment=new_comment,
            content=content
        )


async def on_message(message: aio_pika.IncomingMessage):
    async with message.process():
        payload = json.loads(message.body.decode("utf-8"))
        event = payload.get("event")

        if event == "comment.created":
            await handle_comment_created(payload)


async def start_comment_notification_consumer():
    connection, channel, _exchange, queue = await setup_comment_notification_queue()

    await queue.consume(on_message)

    print("Comment notification consumer started")

    try:
        await asyncio.Future()
    finally:
        await channel.close()
        await connection.close()

if __name__ == "__main__":
    asyncio.run(start_comment_notification_consumer())