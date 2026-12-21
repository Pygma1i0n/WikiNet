from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_admin
from app.api.schemas import BlockUpdate, RoleUpdate, UserOut
from app.database.crud import user as user_crud
from app.database.models import User

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return user_crud.get_users(db)


def change_user(db, user_id, admin, payload):
    if user_id == admin.id:
        raise HTTPException(403, "Нельзя менять свою роль или блокировку")
    user = user_crud.update_user(db, user_id, **payload.model_dump())
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    return user


@router.patch("/{user_id}/role", response_model=UserOut)
def set_role(user_id: int, payload: RoleUpdate, db: Session = Depends(get_db),
             admin: User = Depends(require_admin)):
    return change_user(db, user_id, admin, payload)


@router.patch("/{user_id}/block", response_model=UserOut)
def set_block(user_id: int, payload: BlockUpdate, db: Session = Depends(get_db),
              admin: User = Depends(require_admin)):
    return change_user(db, user_id, admin, payload)
