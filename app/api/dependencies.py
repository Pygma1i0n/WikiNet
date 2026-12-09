from collections.abc import Generator

from fastapi import Header
from sqlalchemy.orm import Session
from app.database.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


