import aio_pika

from utils.config_utils import (
    RABBITMQ_URL,
    RABBITMQ_EXCHANGE,
    RABBITMQ_QUEUE,
    RABBITMQ_ROUTING_KEY,
    RABBITMQ_FAVORITE_ROUTING_KEY,
    RABBITMQ_RETRY_QUEUE,
    RABBITMQ_DEAD_LETTER_QUEUE,
    RABBITMQ_RETRY_ROUTING_KEY,
    RABBITMQ_DEAD_LETTER_ROUTING_KEY,
    RABBITMQ_RETRY_TTL_MS,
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

    main_queue = await channel.declare_queue(
        RABBITMQ_QUEUE,
        durable=True
    )

    retry_queue = await channel.declare_queue(
        RABBITMQ_RETRY_QUEUE,
        durable=True,
        arguments={
            "x-message-ttl": RABBITMQ_RETRY_TTL_MS,
            "x-dead-letter-exchange": RABBITMQ_EXCHANGE,
            "x-dead-letter-routing-key": RABBITMQ_ROUTING_KEY,
        }
    )

    dead_letter_queue = await channel.declare_queue(
        RABBITMQ_DEAD_LETTER_QUEUE,
        durable=True
    )

    await main_queue.bind(exchange, routing_key=RABBITMQ_ROUTING_KEY)
    await main_queue.bind(exchange, routing_key=RABBITMQ_FAVORITE_ROUTING_KEY)
    await retry_queue.bind(exchange, routing_key=RABBITMQ_RETRY_ROUTING_KEY)
    await dead_letter_queue.bind(exchange, routing_key=RABBITMQ_DEAD_LETTER_ROUTING_KEY)

    return connection, channel, exchange, main_queue