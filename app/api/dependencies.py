from base64 import b64decode
from collections.abc import Generator

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.passwords import verify_password
from app.database.database import SessionLocal
from app.database.models import Article, User


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class WikiBasic(HTTPBasic):
    """Поддержка логинов и паролей в UTF-8 наряду с ASCII."""

    async def __call__(self, request: Request) -> HTTPBasicCredentials | None:
        scheme, _, value = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "basic":
            return None
        try:
            raw = b64decode(value, validate=True).decode("utf-8")
            username, password = raw.split(":", 1)
        except ValueError as exc:
            raise HTTPException(401, "Некорректный заголовок Basic",
                                headers={"WWW-Authenticate": "Basic"}) from exc
        return HTTPBasicCredentials(username=username, password=password)


basic = WikiBasic(auto_error=False)


def optional_user(
    request: Request,
    credentials: HTTPBasicCredentials | None = Depends(basic),
    db: Session = Depends(get_db),
) -> User | None:
    # Только внутренний ASGI-вызов из Jinja-интерфейса. Это не HTTP-заголовок.
    if "wiki_user_id" in request.scope:
        user = db.get(User, request.scope["wiki_user_id"])
        if user is None:
            raise HTTPException(401, "Сеанс завершён")
    else:
        if credentials is None:
            return None
        user = db.scalar(select(User).where(User.username == credentials.username))
        if user is None or not verify_password(credentials.password, user.password_hash):
            raise HTTPException(401, "Неверный логин или пароль", headers={"WWW-Authenticate": "Basic"})
    if user.is_blocked:
        raise HTTPException(403, "Учётная запись заблокирована")
    return user


def get_current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Требуется вход", headers={"WWW-Authenticate": "Basic"})
    return user


def can_edit(user: User | None) -> bool:
    return user is not None and user.role in ("EDITOR", "ADMIN")


def require_editor(user: User = Depends(get_current_user)) -> User:
    if not can_edit(user):
        raise HTTPException(403, "Требуются права редактора")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "ADMIN":
        raise HTTPException(403, "Требуются права администратора")
    return user


def visible_article(article_id: int, db: Session = Depends(get_db),
                    user: User | None = Depends(optional_user)):
    article = db.get(Article, article_id)
    if article is None or (article.publication_status != "PUBLISHED" and not can_edit(user)):
        raise HTTPException(404, "Статья не найдена")
    return article
