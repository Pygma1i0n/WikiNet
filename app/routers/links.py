from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    can_edit, get_db, optional_user, require_admin, require_editor, visible_article,
)
from app.api.schemas import RelationCreate, RelationOut, TagOut
from app.database.crud import catalog
from app.database.models import Article, ArticleRelation, ArticleTag, Tag, User

router = APIRouter(tags=["article links"])


@router.get("/articles/{article_id}/tags", response_model=list[TagOut])
def tags(article: Article = Depends(visible_article), db: Session = Depends(get_db)):
    return catalog.article_tags(db, article.id)


@router.post("/articles/{article_id}/tags/{tag_id}", response_model=TagOut, status_code=201)
def attach(tag_id: int, user: User = Depends(require_editor),
           article: Article = Depends(visible_article), db: Session = Depends(get_db)):
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(404, "Тег не найден")
    db.add(ArticleTag(article_id=article.id, tag_id=tag_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Тег уже назначен или объект удалён")
    return tag


@router.delete("/articles/{article_id}/tags/{tag_id}", status_code=204)
def detach(article_id: int, tag_id: int, db: Session = Depends(get_db),
           user: User = Depends(require_admin)):
    link = db.get(ArticleTag, (article_id, tag_id))
    if link is None:
        raise HTTPException(404, "Привязка не найдена")
    db.delete(link)
    db.commit()


@router.get("/articles/{article_id}/relations", response_model=list[RelationOut])
def relations(article: Article = Depends(visible_article), db: Session = Depends(get_db),
              user: User | None = Depends(optional_user)):
    return catalog.relations(db, article.id, can_edit(user))


@router.post("/articles/{article_id}/relations", response_model=RelationOut, status_code=201)
def add_relation(article_id: int, payload: RelationCreate, db: Session = Depends(get_db),
                 user: User = Depends(require_editor)):
    if article_id == payload.target_article_id:
        raise HTTPException(422, "Нельзя связать статью с самой собой")
    for key in sorted((article_id, payload.target_article_id)):
        if db.get(Article, key, with_for_update=True) is None:
            raise HTTPException(404, "Статья не найдена")
    values = dict(source_article_id=article_id, **payload.model_dump())
    if db.scalar(select(ArticleRelation).filter_by(**values)):
        raise HTTPException(409, "Связь уже существует")
    link = ArticleRelation(**values)
    db.add(link)
    db.commit()
    return link


@router.delete("/relations/{relation_id}", status_code=204)
def delete_relation(relation_id: int, db: Session = Depends(get_db),
                    user: User = Depends(require_admin)):
    link = db.get(ArticleRelation, relation_id)
    if link is None:
        raise HTTPException(404, "Связь не найдена")
    db.delete(link)
    db.commit()
