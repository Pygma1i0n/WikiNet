
import hashlib
import hmac
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    UserOut,
)
from app.database.crud import user as user_crud
from app.database.models.user import User

router = APIRouter(tags=["auth"])


def hash_password(password: str) -> str:
    """Хеширует пароль с индивидуальной случайной солью."""
    salt = secrets.token_bytes(16)
    iterations = 310_000
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$", 3)

        if algorithm != "pbkdf2_sha256":
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        ).hex()

        return hmac.compare_digest(actual, digest_hex)

    except (ValueError, TypeError):
        return False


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
