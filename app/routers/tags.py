
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import TagCreate, TagOut
from app.database.crud import tag as tag_crud

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagOut])
def list_tags(db: Session = Depends(get_db)):
    return tag_crud.get_tags(db)


@router.post("", response_model=TagOut, status_code=201)
def create_tag(
    payload: TagCreate,
    db: Session = Depends(get_db),
):
    try:
        return tag_crud.create_tag(db, payload.name)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Тег с таким именем уже существует",
        )


@router.get("/{tag_id}", response_model=TagOut)
def get_tag(
    tag_id: int,
    db: Session = Depends(get_db),
):
    item = tag_crud.get_tag(db, tag_id)

    if item is None:
        raise HTTPException(status_code=404, detail="Тег не найден")

    return item


@router.put("/{tag_id}", response_model=TagOut)
def update_tag(
    tag_id: int,
    payload: TagCreate,
    db: Session = Depends(get_db),
):
    item = tag_crud.update_tag(db, tag_id, payload.name)

    if item is None:
        raise HTTPException(status_code=404, detail="Тег не найден")

    return item


@router.delete("/{tag_id}", status_code=204)
def delete_tag(
    tag_id: int,
    db: Session = Depends(get_db),
):
    if not tag_crud.delete_tag(db, tag_id):
        raise HTTPException(status_code=404, detail="Тег не найден")

    return None
