
import os

import grpc

from app.grpc_service.proto import (
    recommendations_pb2,
    recommendations_pb2_grpc,
)


def get_similar_articles(target, candidates, limit=5):

    host = os.getenv("GRPC_HOST", "127.0.0.1")
    port = os.getenv("GRPC_PORT", "50051")

    address = f"{host}:{port}"

    print(
        f"[FASTAPI] Подключение к gRPC: {address}"
    )

    with grpc.insecure_channel(address) as channel:

        stub = (
            recommendations_pb2_grpc
            .RecommendationServiceStub(channel)
        )

        target_data = recommendations_pb2.ArticleData(
            id=target.id,
            title=target.title,
            type=target.type,
            description=target.description or "",
            content=target.content or "",
        )

        candidate_data = [
            recommendations_pb2.ArticleData(
                id=article.id,
                title=article.title,
                type=article.type,
                description=article.description or "",
                content=article.content or "",
            )
            for article in candidates
        ]

        request = (
            recommendations_pb2.SimilarArticlesRequest(
                target=target_data,
                candidates=candidate_data,
                limit=limit,
            )
        )

        print(
            "[FASTAPI] Отправка запроса GetSimilarArticles"
        )

        response = (
            stub.GetSimilarArticles(
                request,
                timeout=5
            )
        )

        print(
            "[FASTAPI] Получен ответ от gRPC. "
            f"Результатов: {len(response.recommendations)}"
        )

        return [
            {
                "article_id": item.article_id,
                "title": item.title,
                "similarity": round(item.similarity, 4),
                "reason": item.reason,
            }
            for item in response.recommendations
        ]
