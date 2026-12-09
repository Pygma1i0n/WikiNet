
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import CommentCreate, CommentOut, CommentUpdate
from app.database.crud import article as article_crud
from app.database.crud import comment as comment_crud
from app.database.crud import user as user_crud

router = APIRouter(prefix="/comments", tags=["comments"])


@router.get("", response_model=list[CommentOut])
def list_comments(db: Session = Depends(get_db)):
    return comment_crud.get_comments(db)


@router.post("", response_model=CommentOut, status_code=201)
def create_comment(
    payload: CommentCreate,
    db: Session = Depends(get_db),
):
    if user_crud.get_user(db, payload.user_id) is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if article_crud.get_article(db, payload.article_id) is None:
        raise HTTPException(status_code=404, detail="Статья не найдена")

    return comment_crud.create_comment(
        db,
        payload.user_id,
        payload.article_id,
        payload.text,
    )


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
):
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
):
    if not comment_crud.delete_comment(db, comment_id):
        raise HTTPException(status_code=404, detail="Комментарий не найден")

    return None
