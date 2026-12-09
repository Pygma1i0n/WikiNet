
import asyncio
import json

from websockets.asyncio.client import connect


USER_ID = 12

WS_URL = f"ws://127.0.0.1:8765/ws/{USER_ID}"


async def main():
    print(f"[Client] Подключение к {WS_URL}")

    async with connect(WS_URL) as websocket:
        print("[Client] Подключение установлено")
        print("[Client] Ожидание уведомлений...")

        async for message in websocket:
            notification = json.loads(message)

            print("\n========== УВЕДОМЛЕНИЕ ==========")
            print(notification["message"])
            print("Тип:", notification["type"])
            print("ID статьи:", notification["article_id"])
            print("================================\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("[Client] Отключение")
