
import os
import time
from concurrent import futures

import grpc
from sqlalchemy.exc import SQLAlchemyError

from app.database.database import SessionLocal
from app.database.crud.article import get_recommendation_data

from app.grpc_service.proto import (
    recommendations_pb2,
    recommendations_pb2_grpc,
)

from app.grpc_service.recommendation import (
    find_similar_articles,
)


# Необязательная пауза для демонстрации на защите.
DEMO_DELAY = float(os.getenv("GRPC_DEMO_DELAY", "0"))


class RecommendationService(
    recommendations_pb2_grpc.RecommendationServiceServicer
):

    def GetSimilarArticles(self, request, context):

        limit = request.limit or 5
        if not 1 <= limit <= 20:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "limit должен быть от 1 до 20")

        print(f"[gRPC] Запрос в DB Service: id={request.article_id}, limit={limit}", flush=True)
        try:
            with SessionLocal() as db:
                target, candidates = get_recommendation_data(db, request.article_id)
        except SQLAlchemyError as error:
            print(f"[gRPC] Ошибка БД: {error}", flush=True)
            context.abort(grpc.StatusCode.UNAVAILABLE, "База данных недоступна")

        if target is None:
            context.abort(grpc.StatusCode.NOT_FOUND, "Статья не найдена")

        print(f"[gRPC] Получено кандидатов: {len(candidates)}", flush=True)
        results = find_similar_articles(target, candidates, limit)
        # Заголовок нужен для прежнего JSON-ответа даже при пустой выдаче.
        context.send_initial_metadata((("article-title-bin", target.title.encode("utf-8")),))
        for index, item in enumerate(results, start=1):
            if index > 1 and DEMO_DELAY > 0:
                time.sleep(DEMO_DELAY)
            if not context.is_active():
                return
            print(f"[gRPC] Отправка {index}/{len(results)}: {item['title']}", flush=True)
            yield recommendations_pb2.SimilarArticle(**item)


def serve():

    host = os.getenv("GRPC_HOST", "127.0.0.1")
    port = os.getenv("GRPC_PORT", "50051")

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    recommendations_pb2_grpc.add_RecommendationServiceServicer_to_server(
        RecommendationService(),
        server
    )

    address = f"{host}:{port}"

    server.add_insecure_port(address)

    server.start()

    print(
        f"[gRPC SERVER] Сервер запущен на {address}"
    )

    server.wait_for_termination()


if __name__ == "__main__":
    serve()
