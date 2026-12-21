import asyncio
import json

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake


# Укажи ID автора статьи, для которого запускаешь демонстрацию.
USER_ID = 7
WS_URL = f"ws://127.0.0.1:8000/ws/{USER_ID}"


async def main():
    print(f"Подключение к {WS_URL}")
    async with connect(WS_URL, proxy=None) as websocket:
        print(f"Подключён клиент пользователя {USER_ID}.")
        print("Ожидание уведомлений...")
        async for message in websocket:
            notification = json.loads(message)
            print("\n========== УВЕДОМЛЕНИЕ ==========")
            print(notification["message"])
            print("Тип:", notification["type"])
            print("ID статьи:", notification["article_id"])
            print("================================")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nКлиент отключён.")
    except (OSError, InvalidHandshake, ConnectionClosed) as exc:
        print(f"Соединение с сервисом уведомлений недоступно: {exc}")
