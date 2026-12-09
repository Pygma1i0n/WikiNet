
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import ArticleCreate, ArticleOut, ArticleUpdate
from app.database.crud import article as article_crud
from app.database.crud import user as user_crud

from sqlalchemy import select

from app.database.models.article import Article
from app.services.grpc_client import get_similar_articles

import grpc

from app.services.event_publisher import publish_event

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("", response_model=list[ArticleOut])
def list_articles(db: Session = Depends(get_db)):
    return article_crud.get_articles(db)


@router.post("", response_model=ArticleOut, status_code=201)
def create_article(
    payload: ArticleCreate,
    db: Session = Depends(get_db),
):
    if user_crud.get_user(db, payload.author_id) is None:
        raise HTTPException(status_code=404, detail="Автор не найден")

    try:
        return article_crud.create_article(
            db,
            title=payload.title,
            article_type=payload.type,
            author_id=payload.author_id,
            description=payload.description,
            content=payload.content,
            publication_status=payload.publication_status,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Не удалось создать статью: конфликт данных",
        )


@router.get("/{article_id}", response_model=ArticleOut)
def get_article(
    article_id: int,
    db: Session = Depends(get_db)
):
    article = article_crud.get_article(db, article_id)

    if article is None:
        raise HTTPException(status_code=404, detail="Статья не найдена")

    return article



@router.patch("/{article_id}", response_model=ArticleOut)
def update_article(
    article_id: int,
    payload: ArticleUpdate,
    db: Session = Depends(get_db),
):
    # Получаем статью до изменения
    old_article = article_crud.get_article(db, article_id)

    if old_article is None:
        raise HTTPException(
            status_code=404,
            detail="Статья не найдена"
        )

    old_status = old_article.publication_status

    # Обновляем статью
    article = article_crud.update_article(
        db,
        article_id,
        **payload.model_dump(exclude_unset=True),
    )

    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Статья не найдена"
        )

    # Проверяем переход в статус PUBLISHED
    if (
        old_status != "PUBLISHED"
        and article.publication_status == "PUBLISHED"
    ):
        publish_event(
            "article.published",
            {
                "article_id": article.id,
                "article_title": article.title,
                "author_id": article.author_id,
            }
        )

    return article



@router.delete("/{article_id}", status_code=204)
def delete_article(
    article_id: int,
    db: Session = Depends(get_db),
):
    if not article_crud.delete_article(db, article_id):
        raise HTTPException(status_code=404, detail="Статья не найдена")

    return None


@router.get("/{article_id}/similar")
def get_similar_articles_endpoint(
    article_id: int,
    limit: int = 5,
    db: Session = Depends(get_db),
):

    # Получаем исходную статью
    target = article_crud.get_article(
        db,
        article_id
    )

    if target is None:
        raise HTTPException(
            status_code=404,
            detail="Статья не найдена"
        )

    if limit < 1 or limit > 20:
        raise HTTPException(
            status_code=422,
            detail="Limit должен быть от 1 до 20"
        )

    # Получаем опубликованные статьи-кандидаты
    candidates = db.scalars(
        select(Article).where(
            Article.id != article_id,
            Article.publication_status == "PUBLISHED"
        )
    ).all()

    # Передаём данные отдельному gRPC-сервису
    try:
        recommendations = get_similar_articles(
            target,
            candidates,
            limit
        )

    except grpc.RpcError as error:
        print(
            f"[FASTAPI] Ошибка gRPC: {error}"
        )

        raise HTTPException(
            status_code=503,
            detail="Сервис рекомендаций временно недоступен"
        )

    return {
        "article_id": target.id,
        "article_title": target.title,
        "recommendations": recommendations
    }
