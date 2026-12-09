from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import RatingCreate, RatingOut, RatingUpdate
from app.database.crud import article as article_crud
from app.database.crud import rating as rating_crud
from app.database.crud import user as user_crud

from app.services.event_publisher import publish_event

router = APIRouter(prefix="/ratings", tags=["ratings"])


@router.get("", response_model=list[RatingOut])
def list_ratings(db: Session = Depends(get_db)):
    return rating_crud.get_ratings(db)



@router.post("", response_model=RatingOut, status_code=201)
def create_rating(
    payload: RatingCreate,
    db: Session = Depends(get_db),
):
    if user_crud.get_user(db, payload.user_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден"
        )

    article = article_crud.get_article(db, payload.article_id)

    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Статья не найдена"
        )

    try:
        rating = rating_crud.create_rating(
            db,
            payload.user_id,
            payload.article_id,
            payload.value,
        )

        publish_event(
            "article.rated",
            {
                "article_id": article.id,
                "article_title": article.title,
                "author_id": article.author_id,
                "user_id": rating.user_id,
                "rating": rating.value,
            }
        )

        return rating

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
):
    old_rating = rating_crud.get_rating(db, rating_id)

    if old_rating is None:
        raise HTTPException(
            status_code=404,
            detail="Оценка не найдена"
        )

    article = article_crud.get_article(db, old_rating.article_id)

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

    publish_event(
        "article.rated",
        {
            "article_id": article.id,
            "article_title": article.title,
            "author_id": article.author_id,
            "user_id": item.user_id,
            "rating": item.value,
            "updated": True,
        }
    )

    return item


@router.delete("/{rating_id}", status_code=204)
def delete_rating(
    rating_id: int,
    db: Session = Depends(get_db),
):
    if not rating_crud.delete_rating(db, rating_id):
        raise HTTPException(status_code=404, detail="Оценка не найдена")

    return None
