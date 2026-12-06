import json
from typing import Any

from app.config.settings import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def declare_topology(channel) -> None:  # noqa: ANN001
    """Durable work queue plus a dead-letter queue for jobs that exhaust retries."""
    settings = get_settings()
    exchange = await channel.declare_exchange("document.dlx", durable=True)
    dead_letter = await channel.declare_queue(settings.rabbitmq_dlq, durable=True)
    await dead_letter.bind(exchange, routing_key=settings.rabbitmq_dlq)
    await channel.declare_queue(
        settings.rabbitmq_queue,
        durable=True,
        arguments={
            "x-dead-letter-exchange": "document.dlx",
            "x-dead-letter-routing-key": settings.rabbitmq_dlq,
        },
    )


async def publish_document_job(payload: dict[str, Any]) -> bool:
    """Return False when RabbitMQ cannot accept the job. The outbox row stays pending."""
    settings = get_settings()
    try:
        import aio_pika
    except ImportError:
        logger.warning("aio-pika is not installed; the outbox will retry later")
        return False
    try:
        connection = await aio_pika.connect_robust(settings.rabbitmq_url, timeout=2)
    except Exception:
        logger.warning("RabbitMQ is not reachable; document job stays in the outbox")
        return False
    try:
        channel = await connection.channel()
        await declare_topology(channel)
        message = aio_pika.Message(
            body=json.dumps(payload).encode(),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            content_type="application/json",
        )
        await channel.default_exchange.publish(message, routing_key=settings.rabbitmq_queue)
    except Exception:
        logger.warning("RabbitMQ publish failed; document job stays in the outbox")
        return False
    finally:
        await connection.close()
    return True
