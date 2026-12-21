
import json
import os

import pika
from dotenv import load_dotenv

load_dotenv()

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://guest:guest@localhost:5672/"
)

EXCHANGE_NAME = "wikin_et.events"


def publish_event(event_type: str, payload: dict) -> bool:
    """
    Публикует событие в RabbitMQ.
    """

    connection = None

    try:
        parameters = pika.URLParameters(RABBITMQ_URL)
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()

        channel.exchange_declare(
            exchange=EXCHANGE_NAME,
            exchange_type="topic",
            durable=True
        )

        message = {
            "event_type": event_type,
            "payload": payload
        }
        channel.confirm_delivery()
        print("Событие обработано")

        channel.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=event_type,
            body=json.dumps(message, ensure_ascii=False),
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json"
            )
        )

        print(f"[RabbitMQ] Опубликовано событие: {event_type}")


        return True

    except Exception as error:
        print(f"[RabbitMQ] Ошибка публикации: {error}")
        return False

    finally:
        if connection is not None and connection.is_open:
            connection.close()
