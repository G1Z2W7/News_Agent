import aio_pika

from utils.config_utils import (
    RABBITMQ_URL,
    RABBITMQ_EXCHANGE,
    RABBITMQ_QUEUE,
    RABBITMQ_ROUTING_KEY,
)


async def get_rabbitmq_connection():
    return await aio_pika.connect_robust(RABBITMQ_URL)


async def get_rabbitmq_channel():
    connection = await get_rabbitmq_connection()
    channel = await connection.channel()
    return connection, channel


async def setup_comment_notification_queue():
    connection, channel = await get_rabbitmq_channel()

    exchange = await channel.declare_exchange(
        RABBITMQ_EXCHANGE,
        aio_pika.ExchangeType.DIRECT,
        durable=True
    )

    queue = await channel.declare_queue(
        RABBITMQ_QUEUE,
        durable=True
    )

    await queue.bind(exchange, routing_key=RABBITMQ_ROUTING_KEY)

    return connection, channel, exchange, queue