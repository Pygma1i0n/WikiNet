
import os
from concurrent import futures

import grpc

from app.grpc_service.proto import (
    recommendations_pb2,
    recommendations_pb2_grpc,
)

from app.grpc_service.recommendation import (
    find_similar_articles,
)


class RecommendationService(
    recommendations_pb2_grpc.RecommendationServiceServicer
):

    def GetSimilarArticles(self, request, context):

        print(
            f"[gRPC SERVER] Получен запрос. "
            f"Исходная статья: {request.target.id}"
        )

        print(
            f"[gRPC SERVER] Получено кандидатов: "
            f"{len(request.candidates)}"
        )

        results = find_similar_articles(
            request.target,
            request.candidates,
            request.limit
        )

        response = (
            recommendations_pb2.SimilarArticlesResponse()
        )

        for item in results:

            recommendation = (
                response.recommendations.add()
            )

            recommendation.article_id = item["article_id"]
            recommendation.title = item["title"]
            recommendation.similarity = item["similarity"]
            recommendation.reason = item["reason"]

        print(
            f"[gRPC SERVER] Найдено похожих статей: "
            f"{len(response.recommendations)}"
        )

        return response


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
