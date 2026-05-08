import asyncio
import json
import logging

import aio_pika
from sqlalchemy import select

from config.db_conf import AsyncSessionLocal
from crud import comment as comment_crud
from crud import notification as notification_crud
from models.users import User
from mq.rabbitmq import setup_comment_notification_queue
from utils.config_utils import (
    RABBITMQ_DEAD_LETTER_ROUTING_KEY,
    RABBITMQ_FAVORITE_ROUTING_KEY,
    RABBITMQ_MAX_RETRY,
    RABBITMQ_RETRY_ROUTING_KEY,
    RABBITMQ_ROUTING_KEY,
)

logger = logging.getLogger(__name__)

mq_connection = None
mq_channel = None
mq_exchange = None


async def get_user_by_id(db, user_id: int):
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


def parse_message_payload(raw_body: bytes):
    payload = json.loads(raw_body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    event = payload.get("event")
    if not event:
        raise ValueError("payload missing event")

    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("payload missing data")

    return payload


def build_retry_payload(payload: dict):
    new_payload = dict(payload)
    new_payload["retryCount"] = int(payload.get("retryCount", 0)) + 1
    return new_payload


def should_retry(payload: dict):
    retry_count = int(payload.get("retryCount", 0))
    return retry_count < RABBITMQ_MAX_RETRY


async def publish_retry_message(payload: dict):
    message = aio_pika.Message(
        body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        content_type="application/json",
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
    )
    await mq_exchange.publish(message, routing_key=RABBITMQ_RETRY_ROUTING_KEY)


async def publish_dead_letter_message(payload: dict, reason: str):
    dead_payload = dict(payload)
    dead_payload["deadLetterReason"] = reason

    message = aio_pika.Message(
        body=json.dumps(dead_payload, ensure_ascii=False).encode("utf-8"),
        content_type="application/json",
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
    )
    await mq_exchange.publish(message, routing_key=RABBITMQ_DEAD_LETTER_ROUTING_KEY)


async def handle_comment_created(data: dict, event_meta: dict):
    async with AsyncSessionLocal() as db:
        sender_user_id = data.get("senderUserId")
        parent_id = data.get("parentId")
        comment_id = data.get("commentId")
        news_id = data.get("newsId")
        content = data.get("content", "")

        sender_user = await get_user_by_id(db, sender_user_id)
        if not sender_user:
            logger.warning(
                "skip message: sender user not found, eventId=%s, senderUserId=%s",
                event_meta.get("eventId"),
                sender_user_id,
            )
            return

        if parent_id is None:
            result = await notification_crud.create_comment_news_notification(
                db=db,
                sender_user=sender_user,
                news_id=news_id,
                comment_id=comment_id,
                content=content,
            )
            logger.info(
                "comment_news handled, eventId=%s, commentId=%s, created=%s",
                event_meta.get("eventId"),
                comment_id,
                result is not None,
            )
            return

        parent_comment = await comment_crud.get_comments_by_id(db, parent_id)
        new_comment = await comment_crud.get_comments_by_id(db, comment_id)

        if not parent_comment:
            logger.warning(
                "skip message: parent comment not found, eventId=%s, parentId=%s",
                event_meta.get("eventId"),
                parent_id,
            )
            return

        if not new_comment:
            logger.warning(
                "skip message: new comment not found, eventId=%s, commentId=%s",
                event_meta.get("eventId"),
                comment_id,
            )
            return

        result = await notification_crud.create_reply_comment_notification(
            db=db,
            sender_user=sender_user,
            parent_comment=parent_comment,
            new_comment=new_comment,
            content=content,
        )
        logger.info(
            "reply_comment handled, eventId=%s, commentId=%s, created=%s",
            event_meta.get("eventId"),
            comment_id,
            result is not None,
        )


async def handle_favorite_created(data: dict, event_meta: dict):
    async with AsyncSessionLocal() as db:
        sender_user_id = data.get("senderUserId")
        news_id = data.get("newsId")
        favorite_id = data.get("favoriteId")

        sender_user = await get_user_by_id(db, sender_user_id)
        if not sender_user:
            logger.warning(
                "skip favorite message: sender user not found, eventId=%s, senderUserId=%s",
                event_meta.get("eventId"),
                sender_user_id,
            )
            return

        if not news_id or not favorite_id:
            logger.warning(
                "skip favorite message: invalid data, eventId=%s, newsId=%s, favoriteId=%s",
                event_meta.get("eventId"),
                news_id,
                favorite_id,
            )
            return

        result = await notification_crud.create_favorite_news_notification(
            db=db,
            sender_user=sender_user,
            news_id=news_id,
            favorite_id=favorite_id,
        )
        logger.info(
            "favorite_news handled, eventId=%s, favoriteId=%s, created=%s",
            event_meta.get("eventId"),
            favorite_id,
            result is not None,
        )


async def on_message(message: aio_pika.IncomingMessage):
    try:
        payload = parse_message_payload(message.body)
    except Exception:
        logger.exception("invalid mq message body=%s", message.body)
        try:
            raw_text = message.body.decode("utf-8", errors="ignore")
        except Exception:
            raw_text = ""
        await publish_dead_letter_message(
            {
                "eventId": None,
                "event": "unknown",
                "eventVersion": 1,
                "publishedAt": None,
                "retryCount": 0,
                "data": {"raw": raw_text},
            },
            reason="invalid_payload",
        )
        await message.ack()
        return

    event = payload.get("event")
    event_id = payload.get("eventId")
    retry_count = int(payload.get("retryCount", 0))
    data = payload.get("data") or {}

    logger.info(
        "mq message received, eventId=%s, event=%s, retryCount=%s",
        event_id,
        event,
        retry_count,
    )

    try:
        if event == "comment.created":
            await handle_comment_created(data, payload)
            await message.ack()
            return

        if event == "favorite.created":
            await handle_favorite_created(data, payload)
            await message.ack()
            return

        logger.warning(
            "unsupported mq event, eventId=%s, event=%s",
            event_id,
            event,
        )
        await publish_dead_letter_message(payload, reason="unsupported_event")
        await message.ack()
    except Exception:
        logger.exception(
            "mq consume failed, eventId=%s, event=%s, retryCount=%s",
            event_id,
            event,
            retry_count,
        )

        if should_retry(payload):
            retry_payload = build_retry_payload(payload)
            await publish_retry_message(retry_payload)
            await message.ack()
            return

        await publish_dead_letter_message(payload, reason="max_retry_exceeded")
        await message.ack()


async def start_comment_notification_consumer():
    global mq_connection, mq_channel, mq_exchange

    mq_connection, mq_channel, mq_exchange, queue = await setup_comment_notification_queue()
    await queue.consume(on_message)

    logger.info(
        "Notification consumer started, queue=%s, routingKeys=%s,%s",
        queue.name,
        RABBITMQ_ROUTING_KEY,
        RABBITMQ_FAVORITE_ROUTING_KEY,
    )

    try:
        await asyncio.Future()
    finally:
        await mq_channel.close()
        await mq_connection.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(start_comment_notification_consumer())
