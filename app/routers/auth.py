from app.api.passwords import hash_password, verify_password
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_current_user
from app.api.schemas import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    UserOut,
)
from app.database.crud import user as user_crud
from app.database.models.user import User

router = APIRouter(tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        return user_crud.create_user(
            db,
            username=payload.username,
            email=str(payload.email),
            password_hash=hash_password(payload.password),
            role="READER",
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Имя пользователя или email уже заняты",
        )


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(User.username == payload.username)
    )

    if user is None or not verify_password(
        payload.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный логин или пароль",
        )

    if user.is_blocked:
        raise HTTPException(
            status_code=403,
            detail="Учётная запись заблокирована",
        )

    return {
        "message": "Аутентификация успешна.",
        "user": user,
    }


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
