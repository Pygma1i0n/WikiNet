
import asyncio
import json
import os
from urllib.parse import urlparse

import aio_pika
from dotenv import load_dotenv
from http import HTTPStatus
from websockets.asyncio.server import serve

load_dotenv()

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://guest:guest@localhost:5672/"
)

WS_HOST = os.getenv("WEBSOCKET_HOST", "127.0.0.1")
WS_PORT = int(os.getenv("WEBSOCKET_PORT", "8765"))

EXCHANGE_NAME = "wikin_et.events"
EVENT_QUEUE_NAME = "wikin_et.events.notifications"
USER_QUEUE_PREFIX = "wikin_et.user."

# user_id -> множество WebSocket-соединений
connected_clients = {}

# user_id -> consumer_tag
active_consumers = {}

# Канал RabbitMQ
rabbit_channel = None


def get_user_queue_name(user_id: int) -> str:
    """Возвращает имя персональной очереди пользователя."""
    return f"{USER_QUEUE_PREFIX}{user_id}"


async def create_user_queue(user_id: int):
    """
    Создаёт постоянную очередь пользователя.
    Если очередь уже существует, RabbitMQ вернёт её.
    """

    queue_name = get_user_queue_name(user_id)

    queue = await rabbit_channel.declare_queue(
        queue_name,
        durable=True,
        auto_delete=False
    )

    return queue


async def send_notification(
    user_id: int,
    notification: dict
):
    """
    Кладёт уведомление в персональную очередь пользователя.
    Неважно, подключён пользователь или нет.
    """

    queue_name = get_user_queue_name(user_id)

    await create_user_queue(user_id)

    message = aio_pika.Message(
        body=json.dumps(
            notification,
            ensure_ascii=False
        ).encode("utf-8"),
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        content_type="application/json"
    )

    await rabbit_channel.default_exchange.publish(
        message,
        routing_key=queue_name
    )

    print(
        f"[RabbitMQ] Уведомление помещено в очередь "
        f"{queue_name}"
    )


async def handle_user_notification(
    message: aio_pika.IncomingMessage,
    user_id: int
):
    """
    Получает уведомление из персональной очереди
    и отправляет его подключённым WebSocket-клиентам.

    ACK отправляется только после успешной отправки.
    """

    async with message.process(requeue=True):
        clients = connected_clients.get(user_id, set())

        if not clients:
            raise RuntimeError(
                f"Пользователь {user_id} отключился"
            )

        notification = json.loads(
            message.body.decode("utf-8")
        )

        message_text = json.dumps(
            notification,
            ensure_ascii=False
        )
        results = await asyncio.gather(
            *(client.send(message_text) for client in clients),
            return_exceptions=True
        )

        successful = sum(
            not isinstance(result, Exception)
            for result in results
        )

        for result in results:
            if isinstance(result, Exception):
                print(
                    f"[WebSocket] Ошибка отправки: {result}"
                )

        if successful == 0:
            raise RuntimeError(
                f"Не удалось отправить уведомление "
                f"пользователю {user_id}"
            )

        print(
            f"[Notification] Уведомление доставлено "
            f"пользователю {user_id}"
        )




async def start_user_consumer(user_id: int):
    """
    Запускает обработку персональной очереди
    при подключении пользователя.
    """

    if user_id in active_consumers:
        return

    queue = await create_user_queue(user_id)

    consumer_tag = await queue.consume(
        lambda message: handle_user_notification(
            message,
            user_id
        )
    )

    active_consumers[user_id] = consumer_tag

    print(
        f"[RabbitMQ] Запущен consumer пользователя {user_id}"
    )


async def stop_user_consumer(user_id: int):
    """
    Останавливает обработку персональной очереди,
    когда пользователь отключает все WebSocket-соединения.
    """

    consumer_tag = active_consumers.pop(user_id, None)

    if consumer_tag is None:
        return

    queue = await create_user_queue(user_id)

    await queue.cancel(consumer_tag)

    print(
        f"[RabbitMQ] Остановлен consumer пользователя {user_id}"
    )


async def websocket_handler(websocket):
    """
    WebSocket-подключение.
    Адресат указывается в URL: /ws/{user_id}
    """

    path = urlparse(websocket.request.path).path
    parts = path.strip("/").split("/")

    if len(parts) != 2 or parts[0] != "ws":
        await websocket.close(
            code=1008,
            reason="Expected /ws/{user_id}"
        )
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        await websocket.close(
            code=1008,
            reason="Invalid user_id"
        )
        return

    clients = connected_clients.setdefault(user_id, set())

    first_connection = len(clients) == 0

    clients.add(websocket)

    print(
        f"[WebSocket] Подключён пользователь {user_id}"
    )

    try:
        if first_connection:
            await start_user_consumer(user_id)

        await websocket.wait_closed()

    finally:
        clients = connected_clients.get(user_id, set())
        clients.discard(websocket)

        if not clients:
            connected_clients.pop(user_id, None)
            await stop_user_consumer(user_id)

        print(
            f"[WebSocket] Отключён пользователь {user_id}"
        )


async def handle_rabbit_event(
    message: aio_pika.IncomingMessage
):
    """
    Получает событие от FastAPI,
    формирует уведомление и помещает его
    в персональную очередь получателя.
    """

    async with message.process(requeue=True):

        event = json.loads(
            message.body.decode("utf-8")
        )

        event_type = event["event_type"]
        payload = event["payload"]

        print(
            f"[RabbitMQ] Получено событие: {event_type}"
        )

        if event_type == "article.commented":
            notification = {
                "type": "article_commented",
                "message": f"К вашей статье «{payload['article_title']}» добавлен комментарий.",
                "article_id": payload["article_id"],
                "comment_id": payload["comment_id"],
                "user_id": payload["user_id"],
            }

        elif event_type == "article.rejected":
            notification = {
                "type": "article_rejected",
                "message": f"Ваша статья «{payload['article_title']}» отклонена.",
                "article_id": payload["article_id"],
            }

        elif event_type == "article.published":

            notification = {
                "type": "article_published",
                "message": (
                    f"Ваша статья "
                    f"«{payload['article_title']}» опубликована"
                ),
                "article_id": payload["article_id"]
            }

        else:
            print(
                f"[Notification] Неизвестное событие: {event_type}"
            )
            return

        user_id = int(payload["author_id"])
        await send_notification(
            user_id,
            notification
        )


def health_check(connection, request):
    if request.path == "/health":
        return connection.respond(HTTPStatus.OK, "ok")


async def main():
    global rabbit_channel

    print("[Notification] Запуск сервиса уведомлений")

    connection = await aio_pika.connect_robust(
        RABBITMQ_URL
    )

    rabbit_channel = await connection.channel()

    await rabbit_channel.set_qos(
        prefetch_count=10
    )

    exchange = await rabbit_channel.declare_exchange(
        EXCHANGE_NAME,
        aio_pika.ExchangeType.TOPIC,
        durable=True
    )

    # Общая очередь событий от FastAPI.
    event_queue = await rabbit_channel.declare_queue(
        EVENT_QUEUE_NAME,
        durable=True
    )

    # При обновлении старая привязка могла сохраниться в томе RabbitMQ.
    await event_queue.unbind(exchange, routing_key="article.rated")
    await event_queue.bind(exchange, routing_key="article.commented")
    await event_queue.bind(exchange, routing_key="article.rejected")

    await event_queue.bind(
        exchange,
        routing_key="article.published"
    )

    await event_queue.consume(
        handle_rabbit_event
    )

    print(
        "[RabbitMQ] Ожидание событий от FastAPI"
    )

    async with serve(
        websocket_handler,
        WS_HOST,
        WS_PORT,
        process_request=health_check
    ):
        print(
            f"[WebSocket] Сервер запущен: "
            f"ws://{WS_HOST}:{WS_PORT}"
        )

        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("[Notification] Остановка сервиса")
