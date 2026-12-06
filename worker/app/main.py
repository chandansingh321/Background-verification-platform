import asyncio
import json
import logging
import os
import subprocess
import sys
from typing import Any

from app.config import get_settings
from app.pipeline import open_client, process_payload

logger = logging.getLogger("worker")


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [worker] %(message)s",
    )


async def _mark_outbox(database: Any, outbox_id: str, status: str) -> None:
    from datetime import UTC, datetime

    await database.outbox.update_one(
        {"public_id": outbox_id},
        {"$set": {"status": status, "updated_at": datetime.now(UTC)}},
    )


async def _handle_payload(database: Any, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Return a payload to republish, or None when the job is finished."""
    settings = get_settings()
    try:
        await process_payload(database, payload)
    except Exception:
        logger.exception("Document job failed")
        attempts = int(payload.get("attempts") or 0) + 1
        payload["attempts"] = attempts
        if attempts >= settings.rabbitmq_retry_limit:
            if payload.get("outbox_id"):
                await _mark_outbox(database, str(payload["outbox_id"]), "dead")
            return None
        return payload
    if payload.get("outbox_id"):
        await _mark_outbox(database, str(payload["outbox_id"]), "processed")
    return None


async def _consume(database: Any) -> None:
    import aio_pika

    settings = get_settings()
    connection = await aio_pika.connect_robust(settings.rabbitmq_url, timeout=3)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=settings.rabbitmq_prefetch)
    exchange = await channel.declare_exchange("document.dlx", durable=True)
    dead_letter = await channel.declare_queue(settings.rabbitmq_dlq, durable=True)
    await dead_letter.bind(exchange, routing_key=settings.rabbitmq_dlq)
    queue = await channel.declare_queue(
        settings.rabbitmq_queue,
        durable=True,
        arguments={
            "x-dead-letter-exchange": "document.dlx",
            "x-dead-letter-routing-key": settings.rabbitmq_dlq,
        },
    )

    async with queue.iterator() as messages:
        async for message in messages:
            try:
                payload = json.loads(message.body.decode())
                retry = await _handle_payload(database, payload)
                if retry is not None:
                    republish = aio_pika.Message(
                        body=json.dumps(retry).encode(),
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                        content_type="application/json",
                    )
                    await channel.default_exchange.publish(republish, routing_key=settings.rabbitmq_queue)
                await message.ack()
            except Exception:
                logger.exception("Could not handle a queue message")
                await message.nack(requeue=False)


async def _poll_outbox(database: Any) -> None:
    logger.warning("RabbitMQ is unavailable. Processing jobs from the MongoDB outbox.")
    while True:
        row = await database.outbox.find_one_and_update(
            {"status": "pending"},
            {"$set": {"status": "processing"}, "$inc": {"attempts": 1}},
        )
        if row is None:
            await asyncio.sleep(2)
            continue
        payload = row["payload"]
        payload["attempts"] = row.get("attempts", 1)
        try:
            await process_payload(database, payload)
            await _mark_outbox(database, row["public_id"], "processed")
        except Exception:
            logger.exception("Outbox job failed")
            status = "dead" if int(row.get("attempts", 1)) >= get_settings().rabbitmq_retry_limit else "pending"
            await _mark_outbox(database, row["public_id"], status)


async def run() -> None:
    settings = get_settings()
    _configure_logging(settings.log_level)
    client = open_client(settings)
    database = client[settings.mongodb_db_name]
    try:
        await _consume(database)
    except Exception:
        logger.warning("Could not consume RabbitMQ")
        await _poll_outbox(database)
    finally:
        await client.close()


def main() -> None:
    settings = get_settings()
    if os.environ.get("WORKER_CHILD") != "1" and settings.worker_count > 1:
        children = []
        for _ in range(settings.worker_count):
            env = os.environ.copy()
            env["WORKER_CHILD"] = "1"
            children.append(subprocess.Popen([sys.executable, "-m", "app.main"], env=env))
        for child in children:
            child.wait()
        return
    asyncio.run(run())


if __name__ == "__main__":
    main()
