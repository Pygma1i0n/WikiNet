
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.models import User
from app.api.dependencies import get_db, get_current_user
from app.api.schemas import CommentCreate, CommentOut, CommentUpdate
from app.database.crud import article as article_crud
from app.database.crud import comment as comment_crud
from app.services.event_publisher import publish_event


router = APIRouter(prefix="/comments", tags=["comments"])


@router.get("", response_model=list[CommentOut])
def list_comments(db: Session = Depends(get_db)):
    return comment_crud.get_comments(db)


@router.post("", response_model=CommentOut, status_code=201)
def create_comment(
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    article = article_crud.get_article(db, payload.article_id)
    if article is None or article.publication_status != "PUBLISHED":
        raise HTTPException(404, "Опубликованная статья не найдена")

    comment = comment_crud.create_comment(
        db,
        user.id,
        payload.article_id,
        payload.text,
    )
    publish_event(
        "article.commented",
        {
            "article_id": article.id,
            "article_title": article.title,
            "author_id": article.author_id,
            "comment_id": comment.id,
            "user_id": comment.user_id,
        },
    )
    return comment


@router.get("/{comment_id}", response_model=CommentOut)
def get_comment(
    comment_id: int,
    db: Session = Depends(get_db),
):
    item = comment_crud.get_comment(db, comment_id)

    if item is None:
        raise HTTPException(status_code=404, detail="Комментарий не найден")

    return item


@router.patch("/{comment_id}", response_model=CommentOut)
def update_comment(
    comment_id: int,
    payload: CommentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    old_comment = comment_crud.get_comment(db, comment_id)
    if old_comment is None:
        raise HTTPException(404, "Объект не найден")
    if old_comment.user_id != user.id:
        raise HTTPException(403, "Недостаточно прав")
    item = comment_crud.update_comment(
        db,
        comment_id,
        payload.text,
    )

    if item is None:
        raise HTTPException(status_code=404, detail="Комментарий не найден")

    return item


@router.delete("/{comment_id}", status_code=204)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    old_comment = comment_crud.get_comment(db, comment_id)
    if old_comment is None:
        raise HTTPException(404, "Объект не найден")
    if old_comment.user_id != user.id and user.role != "ADMIN":
        raise HTTPException(403, "Недостаточно прав")
    if not comment_crud.delete_comment(db, comment_id):
        raise HTTPException(status_code=404, detail="Комментарий не найден")

    return None
