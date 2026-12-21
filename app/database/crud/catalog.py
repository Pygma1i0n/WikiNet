from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.database.models import (
    Article, ArticleRelation, ArticleTag, Character, Comment, Item,
    Location, LoreArticle, Rating, Tag,
)

DETAILS = {"character": Character, "item": Item, "location": Location, "lore": LoreArticle}


def search_articles(db: Session, show_all, search, article_type, tag_id):
    query = select(Article)
    if not show_all:
        query = query.where(Article.publication_status == "PUBLISHED")
    if search:
        query = query.where(or_(*(
            column.icontains(search, autoescape=True)
            for column in (Article.title, Article.description, Article.content)
        )))
    if article_type:
        query = query.where(Article.type == article_type)
    if tag_id is not None:
        query = query.join(ArticleTag).where(ArticleTag.tag_id == tag_id)
    return db.scalars(query.order_by(Article.id)).all()


def article_tags(db, article_id):
    return db.scalars(select(Tag).join(ArticleTag).where(
        ArticleTag.article_id == article_id
    ).order_by(Tag.id)).all()


def relations(db, article_id, show_all):
    link = ArticleRelation
    query = select(link).where(or_(
        link.source_article_id == article_id, link.target_article_id == article_id
    ))
    if not show_all:
        public = select(Article.id).where(Article.publication_status == "PUBLISHED")
        query = query.where(link.source_article_id.in_(public), link.target_article_id.in_(public))
    return db.scalars(query.order_by(link.id)).all()


def check_parent(db, article_id, parent):
    visited = {article_id}
    while parent is not None:
        if parent in visited:
            raise ValueError("Циклическая вложенность локаций")
        visited.add(parent)
        location = db.get(Location, parent)
        if location is None:
            raise ValueError("Родительская локация не найдена")
        parent = location.parent_location_id


def save_details(db, article, fields):
    """Сохранить ровно одно расширение до commit общей транзакции."""
    name = article.type.lower()
    if name not in DETAILS or article.type != name.upper():
        raise ValueError("Неизвестный тип статьи")
    provided = {key: data for key, data in fields.items() if data is not None}
    if set(provided) - {name}:
        raise ValueError("Характеристики не соответствуют типу статьи")
    data = provided.get(name, {})
    if name == "location" and "parent_location_id" in data:
        check_parent(db, article.id, data["parent_location_id"])

    extension = getattr(article, name)
    if extension is None:
        extension = DETAILS[name]()
        setattr(article, name, extension)
    for field, value in data.items():
        if field == "article_id" or field not in extension.__table__.columns:
            raise ValueError("Недопустимое поле расширения")
        setattr(extension, field, value)
    if name == "item" and not extension.item_type:
        raise ValueError("Для предмета требуется item.item_type")
    if name == "location" and not extension.level:
        raise ValueError("Для локации требуется location.level")


def remove_article(db, article, *, is_admin=False):
    key = article.id
    if not is_admin:
        # Удаление статьи не должно обходить проверку владельца комментария или оценки.
        for model in (Comment, Rating):
            other = select(model.id).where(
                model.article_id == key, model.user_id != article.author_id
            )
            if db.scalar(other.exists().select()):
                raise ValueError("Статью с чужими комментариями или оценками удаляет администратор")

    if article.type == "LOCATION":
        db.get(Location, key, with_for_update=True)
        children = Location.parent_location_id == key
        if is_admin:
            db.execute(update(Location).where(children).values(parent_location_id=None))
        elif db.scalar(select(Location.article_id).where(children)):
            raise ValueError("Сначала отвяжите дочерние локации")
    db.execute(delete(ArticleRelation).where(or_(
        ArticleRelation.source_article_id == key, ArticleRelation.target_article_id == key
    )))
    for model in (ArticleTag, Comment, Rating):
        db.execute(delete(model).where(model.article_id == key))
    db.delete(article)
    db.commit()
