from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import User
from app.api.dependencies import get_db, get_current_user, require_admin
from app.api.schemas import RatingCreate, RatingOut, RatingUpdate
from app.database.crud import article as article_crud
from app.database.crud import rating as rating_crud


router = APIRouter(prefix="/ratings", tags=["ratings"])


@router.get("", response_model=list[RatingOut])
def list_ratings(db: Session = Depends(get_db)):
    return rating_crud.get_ratings(db)



@router.post("", response_model=RatingOut, status_code=201)
def create_rating(
    payload: RatingCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    article = article_crud.get_article(db, payload.article_id)
    if article is None or article.publication_status != "PUBLISHED":
        raise HTTPException(404, "Опубликованная статья не найдена")

    try:
        return rating_crud.create_rating(
            db,
            user.id,
            payload.article_id,
            payload.value,
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Этот пользователь уже оценил статью",
        )


@router.get("/{rating_id}", response_model=RatingOut)
def get_rating(
    rating_id: int,
    db: Session = Depends(get_db),
):
    item = rating_crud.get_rating(db, rating_id)

    if item is None:
        raise HTTPException(status_code=404, detail="Оценка не найдена")

    return item



@router.patch("/{rating_id}", response_model=RatingOut)
def update_rating(
    rating_id: int,
    payload: RatingUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    old_rating = rating_crud.get_rating(db, rating_id)

    if old_rating is None:
        raise HTTPException(
            status_code=404,
            detail="Оценка не найдена"
        )

    if old_rating.user_id != user.id:
        raise HTTPException(403, "Недостаточно прав")

    item = rating_crud.update_rating(
        db,
        rating_id,
        payload.value,
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Оценка не найдена"
        )

    return item


@router.delete("/{rating_id}", status_code=204)
def delete_rating(
    rating_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    if not rating_crud.delete_rating(db, rating_id):
        raise HTTPException(status_code=404, detail="Оценка не найдена")
