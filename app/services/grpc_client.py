import os

import grpc

from app.grpc_service.proto import recommendations_pb2, recommendations_pb2_grpc


async def get_similar_articles(article_id: int, limit: int = 5):
    """Сначала передать заголовок исходной статьи, затем рекомендации по одной."""
    host = os.getenv("GRPC_HOST", "127.0.0.1")
    port = os.getenv("GRPC_PORT", "50051")
    request = recommendations_pb2.SimilarArticlesRequest(article_id=article_id, limit=limit)
    print(f"[FastAPI] GetSimilarArticles: id={article_id}, limit={limit}", flush=True)

    async with grpc.aio.insecure_channel(f"{host}:{port}") as channel:
        stub = recommendations_pb2_grpc.RecommendationServiceStub(channel)
        call = stub.GetSimilarArticles(request, timeout=30)
        # Проверяем статус до отправки HTTP-заголовков, включая пустой поток.
        item = await call.read()
        metadata = await call.initial_metadata()
        yield metadata["article-title-bin"].decode("utf-8")

        while item is not grpc.aio.EOF:
            print(f"[FastAPI] Получена статья: {item.title}", flush=True)
            yield {
                "article_id": item.article_id,
                "title": item.title,
                "similarity": round(item.similarity, 4),
                "reason": item.reason,
            }
            item = await call.read()
