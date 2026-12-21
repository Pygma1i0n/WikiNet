import json
from typing import Annotated

import grpc
from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    can_edit, get_db, optional_user, require_editor, visible_article,
)
from app.api.schemas import (
    ArticleBase, ArticleDetail, ArticleOut, ArticleUpdate,
    CharacterCreate, ItemCreate, LocationCreate, LoreCreate,
)
from app.database.crud import article as article_crud, catalog
from app.database.models import Article, User

from app.services.grpc_client import get_similar_articles

from app.services.event_publisher import publish_event

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("", response_model=list[ArticleOut])
def list_articles(search: str | None = None, type: str | None = None, tag_id: int | None = None,
                  db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return catalog.search_articles(db, can_edit(user), search, type, tag_id)


def save_article(db, article, payload):
    try:
        db.flush()
        fields = payload.model_dump(include=set(catalog.DETAILS), exclude_unset=True)
        catalog.save_details(db, article, fields)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Конфликт данных статьи") from exc
    db.refresh(article)
    return article


def create_typed_article(db: Session, user: User, article_type: str,
                         base: ArticleBase, details: dict | None = None):
    try:
        article = article_crud.create_article(
            db, title=base.title, article_type=article_type, author_id=user.id,
            description=base.description, content=base.content, details=details,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "Конфликт данных статьи") from exc
    return article_detail(db, article, user)


@router.get("/character", response_model=list[ArticleOut])
def list_characters(db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return catalog.search_articles(db, can_edit(user), search=None, article_type="CHARACTER", tag_id=None)


@router.post("/character", response_model=ArticleDetail, response_model_exclude_unset=True, status_code=201)
def create_article_character(
    payload: Annotated[CharacterCreate, Body(examples=[
        {
            "article": {
                "title": "Клейн Моретти",
                "description": "Главный герой",
                "content": "Биография героя."
            },
            "character": {
                "race": "Человек",
                "faction": "Клуб Таро",
                "gender": "Мужской",
                "character_status": "Жив"
            }
        }
    ])],
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    return create_typed_article(db, user, "CHARACTER", payload.article, payload.character.model_dump())


@router.get("/item", response_model=list[ArticleOut])
def list_items(db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return catalog.search_articles(db, can_edit(user), search=None, article_type="ITEM", tag_id=None)


@router.post("/item", response_model=ArticleDetail, response_model_exclude_unset=True, status_code=201)
def create_article_item(
    payload: Annotated[ItemCreate, Body(examples=[
        {
            "article": {
                "title": "Карманные часы",
                "description": "Серебряные часы",
                "content": "История предмета."
            },
            "item": {
                "item_type": "Аксессуар"
            }
        }
    ])],
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    return create_typed_article(db, user, "ITEM", payload.article, payload.item.model_dump())


@router.get("/location", response_model=list[ArticleOut])
def list_locations(db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return catalog.search_articles(db, can_edit(user), search=None, article_type="LOCATION", tag_id=None)


@router.post("/location", response_model=ArticleDetail, response_model_exclude_unset=True, status_code=201)
def create_article_location(
    payload: Annotated[LocationCreate, Body(examples=[
        {
            "article": {
                "title": "Тинген",
                "description": "Город",
                "content": "Описание города."
            },
            "location": {
                "level": "Город",
                "parent_location_id": None
            }
        }
    ])],
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    return create_typed_article(db, user, "LOCATION", payload.article, payload.location.model_dump())


@router.get("/lore", response_model=list[ArticleOut])
def list_lore_articles(db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    return catalog.search_articles(db, can_edit(user), search=None, article_type="LORE", tag_id=None)


@router.post("/lore", response_model=ArticleDetail, response_model_exclude_unset=True, status_code=201)
def create_article_lore(
    payload: Annotated[LoreCreate, Body(examples=[
        {
            "article": {
                "title": "История Тингена",
                "description": "Основание города",
                "content": "Основные события истории города."
            },
            "lore": {}
        }
    ])],
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    return create_typed_article(db, user, "LORE", payload.article, payload.lore.model_dump())


@router.get("/{article_id}", response_model=ArticleDetail, response_model_exclude_unset=True)
def get_article(article: Article = Depends(visible_article), db: Session = Depends(get_db),
                user: User | None = Depends(optional_user)):
    return article_detail(db, article, user)


def article_detail(db, article, user):
    result = ArticleOut.model_validate(article).model_dump()
    result["tags"] = catalog.article_tags(db, article.id)
    result["relations"] = catalog.relations(db, article.id, can_edit(user))
    name = article.type.lower()
    if name in catalog.DETAILS:
        obj = getattr(article, name)
        if obj:
            data = {col.name: getattr(obj, col.name) for col in obj.__table__.columns
                    if col.name != "article_id" or name == "lore"}
            parent = data.get("parent_location_id")
            if parent and not can_edit(user) and db.get(Article, parent).publication_status != "PUBLISHED":
                data["parent_location_id"] = None
            result[name] = data
    return result


TRANSITIONS = {
    "DRAFT": {"PENDING"},
    "PENDING": {"PUBLISHED", "REJECTED"},
    "REJECTED": {"DRAFT", "PENDING"},
}


@router.patch("/{article_id}", response_model=ArticleDetail, response_model_exclude_unset=True)
def update_article(article_id: int, payload: ArticleUpdate, db: Session = Depends(get_db),
                   user: User = Depends(require_editor)):
    article = db.get(Article, article_id, with_for_update=True)
    if article is None:
        raise HTTPException(404, "Статья не найдена")
    old_status = article.publication_status
    new_status = payload.publication_status
    if new_status and new_status != old_status:
        if user.role != "ADMIN" and article.author_id != user.id:
            raise HTTPException(403, "Редактор может менять статус только своей статьи")
        if new_status in ("PUBLISHED", "REJECTED") and user.role != "ADMIN":
            raise HTTPException(403, "Решение о публикации принимает администратор")
        if new_status not in TRANSITIONS.get(old_status, set()):
            raise HTTPException(409, "Недопустимый переход статуса")
        article.publication_status = new_status
    if old_status in ("PENDING", "PUBLISHED") and user.role != "ADMIN":
        raise HTTPException(403, "На проверке и после публикации правки доступны администратору")
    for key in ("title", "description", "content"):
        if key in payload.model_fields_set:
            if key == "title" and payload.title is None:
                raise HTTPException(422, "Необходимо название")
            setattr(article, key, getattr(payload, key))
    save_article(db, article, payload)

    # Сообщаем автору только о принятом решении по статье на проверке.
    if old_status == "PENDING" and new_status in ("PUBLISHED", "REJECTED"):
        publish_event(
            "article.published" if new_status == "PUBLISHED" else "article.rejected",
            {
                "article_id": article.id,
                "article_title": article.title,
                "author_id": article.author_id,
            }
        )

    return article_detail(db, article, user)


@router.delete("/{article_id}", status_code=204)
def delete_article(article_id: int, db: Session = Depends(get_db),
                   user: User = Depends(require_editor)):
    article = db.get(Article, article_id, with_for_update=True)
    if article is None:
        raise HTTPException(404, "Статья не найдена")
    if user.role != "ADMIN" and article.author_id != user.id:
        raise HTTPException(403, "Редактор может удалять только свои статьи")
    try:
        catalog.remove_article(db, article, is_admin=user.role == "ADMIN")
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/{article_id}/similar", responses={200: {"content": {"application/x-ndjson": {}}}})
async def get_similar_articles_endpoint(
    article_id: int = Path(ge=1, le=2147483647),
    limit: int = Query(5, ge=1, le=20),
    stream: bool = Query(False, description="Выводить каждую рекомендацию отдельной строкой"),
):
    responses = get_similar_articles(article_id, limit)
    try:
        title = await anext(responses)
    except grpc.aio.AioRpcError as error:
        if error.code() == grpc.StatusCode.NOT_FOUND:
            raise HTTPException(404, "Статья не найдена") from error
        print(f"[FastAPI] Ошибка gRPC: {error.code()}", flush=True)
        raise HTTPException(503, "Сервис рекомендаций временно недоступен") from error

    async def body():
        try:
            if not stream:
                header = json.dumps({"article_id": article_id, "article_title": title},
                                    ensure_ascii=False)
                yield header[:-1] + ', "recommendations": ['
            separator = ""
            async for item in responses:
                data = json.dumps(item, ensure_ascii=False)
                if stream:
                    yield data + "\n"
                else:
                    yield separator + data
                    separator = ","
            if not stream:
                yield "]}"
        finally:
            await responses.aclose()

    return StreamingResponse(
        body(),
        media_type="application/x-ndjson" if stream else "application/json",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
    )
