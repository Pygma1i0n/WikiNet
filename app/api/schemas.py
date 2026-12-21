from typing import Literal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[^:]+$")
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


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RoleUpdate(InputModel):
    role: Literal["READER", "EDITOR", "ADMIN"]


class BlockUpdate(InputModel):
    is_blocked: bool


class CharacterData(InputModel):
    race: str | None = Field(None, max_length=100)
    faction: str | None = Field(None, max_length=100)
    gender: str | None = Field(None, max_length=30)
    character_status: str | None = Field(None, max_length=50)


class ItemData(InputModel):
    item_type: str = Field(min_length=1, max_length=50)


class LocationData(InputModel):
    level: str = Field(min_length=1, max_length=30)
    parent_location_id: int | None = Field(None, gt=0)


class ArticleBase(InputModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    content: str | None = None


class CharacterCreate(InputModel):
    article: ArticleBase
    character: CharacterData


class ItemCreate(InputModel):
    article: ArticleBase
    item: ItemData


class LocationCreate(InputModel):
    article: ArticleBase
    location: LocationData


class LoreFields(InputModel):
    """У лора пока нет вводимых полей. article_id назначает сервер."""


class LoreCreate(InputModel):
    article: ArticleBase
    lore: LoreFields


class ArticleUpdate(InputModel):
    character: CharacterData | None = None
    item: ItemData | None = None
    location: LocationData | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    content: str | None = None
    publication_status: Literal["DRAFT", "PENDING", "PUBLISHED", "REJECTED"] | None = None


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


class CommentCreate(InputModel):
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


class RatingCreate(InputModel):
    article_id: int = Field(gt=0)
    value: int = Field(ge=1, le=5)


class RatingUpdate(BaseModel):
    value: int = Field(ge=1, le=5)


class RatingOut(ORMModel):
    id: int
    user_id: int
    article_id: int
    value: int



class RelationCreate(InputModel):
    target_article_id: int = Field(gt=0)
    relation_type: str = Field(min_length=1, max_length=50)


class RelationOut(ORMModel):
    id: int
    source_article_id: int
    target_article_id: int
    relation_type: str


class LoreData(ORMModel):
    article_id: int


class ArticleDetail(ArticleOut):
    lore: LoreData | None = None
    character: CharacterData | None = None
    item: ItemData | None = None
    location: LocationData | None = None
    tags: list[TagOut]
    relations: list[RelationOut]
