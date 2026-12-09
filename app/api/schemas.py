from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORMModel):
    id: int
    username: str
    email: str
    role: str
    created_at: datetime
    is_blocked: bool


class LoginResponse(BaseModel):
    message: str
    user: UserOut


class ArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    type: str = Field(min_length=1, max_length=30)
    author_id: int = Field(gt=0)
    description: str | None = None
    content: str | None = None
    publication_status: str = Field(default="DRAFT", max_length=30)


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    content: str | None = None
    publication_status: str | None = Field(default=None, max_length=30)


class ArticleOut(ORMModel):
    id: int
    title: str
    type: str
    description: str | None
    content: str | None
    author_id: int
    publication_status: str
    created_at: datetime
    updated_at: datetime


class CommentCreate(BaseModel):
    user_id: int = Field(gt=0)
    article_id: int = Field(gt=0)
    text: str = Field(min_length=1)


class CommentUpdate(BaseModel):
    text: str = Field(min_length=1)


class CommentOut(ORMModel):
    id: int
    user_id: int
    article_id: int
    text: str
    created_at: datetime
    updated_at: datetime


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class TagOut(ORMModel):
    id: int
    name: str


class RatingCreate(BaseModel):
    user_id: int = Field(gt=0)
    article_id: int = Field(gt=0)
    value: int = Field(ge=1, le=5)


class RatingUpdate(BaseModel):
    value: int = Field(ge=1, le=5)


class RatingOut(ORMModel):
    id: int
    user_id: int
    article_id: int
    value: int
