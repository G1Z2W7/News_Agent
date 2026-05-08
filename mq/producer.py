import json
import uuid
from datetime import datetime

import aio_pika

from mq.rabbitmq import setup_comment_notification_queue
from utils.config_utils import RABBITMQ_FAVORITE_ROUTING_KEY, RABBITMQ_ROUTING_KEY


async def publish_comment_created_event(comment):
    connection, channel, exchange, _queue = await setup_comment_notification_queue()

    try:
        payload = {
            "eventId": uuid.uuid4().hex,
            "event": "comment.created",
            "eventVersion": 1,
            "publishedAt": datetime.now().isoformat(),
            "retryCount": 0,
            "data": {
                "commentId": comment.id,
                "newsId": comment.news_id,
                "senderUserId": comment.user_id,
                "parentId": comment.parent_id,
                "rootId": comment.root_id,
                "content": comment.content,
                "createdAt": comment.created_at.isoformat(),
            },
        }

        message = aio_pika.Message(
            body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )

        await exchange.publish(message, routing_key=RABBITMQ_ROUTING_KEY)
    finally:
        await channel.close()
        await connection.close()


async def publish_favorite_created_event(favorite):
    connection, channel, exchange, _queue = await setup_comment_notification_queue()

    try:
        payload = {
            "eventId": uuid.uuid4().hex,
            "event": "favorite.created",
            "eventVersion": 1,
            "publishedAt": datetime.now().isoformat(),
            "retryCount": 0,
            "data": {
                "favoriteId": favorite.id,
                "newsId": favorite.news_id,
                "senderUserId": favorite.user_id,
                "createdAt": favorite.created_at.isoformat(),
            },
        }

        message = aio_pika.Message(
            body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )

        await exchange.publish(message, routing_key=RABBITMQ_FAVORITE_ROUTING_KEY)
    finally:
        await channel.close()
        await connection.close()
