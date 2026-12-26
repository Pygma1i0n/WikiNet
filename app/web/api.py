"""Адаптер форм к REST. Маршруты проходят обычную валидацию и Depends."""
import secrets
from pathlib import Path

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT / "templates")
KINDS = {"character": "Персонаж", "item": "Предмет", "location": "Локация", "lore": "Лор"}
FIELDS = {
    "character": {"race": "Раса", "faction": "Фракция", "gender": "Пол",
                  "character_status": "Состояние"},
    "item": {"item_type": "Тип предмета"},
    "location": {"level": "Уровень", "parent_location_id": "Родительская локация"},
    "lore": {},
}
STATES = {"DRAFT": "Черновик", "PENDING": "На проверке",
          "REJECTED": "Отклонено", "PUBLISHED": "Опубликовано"}
ROLES = {"READER": "Читатель", "EDITOR": "Редактор", "ADMIN": "Администратор"}


class WebError(HTTPException):
    pass


async def call(request, method, path, data=None, params=None):
    """Вызов того же FastAPI без второго сервера, TCP и хранения пароля."""
    async def internal(scope, receive, send):
        if request.session.get("uid"):
            scope["wiki_user_id"] = request.session["uid"]
        await request.app(scope, receive, send)

    transport = httpx.ASGITransport(app=internal, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://wiki") as client:
        response = await client.request(method, path, json=data, params=params)
    if response.status_code == 204:
        return None
    try:
        body = response.json()
    except ValueError:
        raise WebError(502, "Не удалось получить ответ сервиса.")
    if response.is_error:
        detail = body.get("detail", "Ошибка запроса")
        if isinstance(detail, list):
            field = detail[0]["loc"][-1]
            detail = "Проверьте поле «" + str(field) + "»."
        raise WebError(response.status_code, detail)
    return body


async def prepare(request: Request):
    # Все изменяющие формы проверяются до обращения к REST API.
    if request.method == "POST":
        form = await request.form()
        token = request.session.get("csrf")
        if not token or form.get("csrf") != token:
            raise WebError(403, "Обновите страницу и повторите действие.")
        request.state.form = form
    request.session.setdefault("csrf", secrets.token_urlsafe(24))
    request.state.user = None
    if request.session.get("uid"):
        try:
            request.state.user = await call(request, "GET", "/me")
        except WebError as error:
            if error.status_code not in (401, 403):
                raise
            request.session.clear()
            raise


def page(request, template, title, code=200, **values):
    user = getattr(request.state, "user", None)
    role = user["role"] if user else None
    context = dict(title=title, user=user, csrf=request.session.get("csrf"),
                   editor=role in ("EDITOR", "ADMIN"), admin=role == "ADMIN",
                   kinds=KINDS, states=STATES, roles=ROLES,
                   notice=request.session.pop("notice", None), **values)
    return templates.TemplateResponse(request, template + ".html", context,
                                      status_code=code, headers={"Cache-Control": "no-store"})


def go(request, path, notice=None):
    if notice:
        request.session["notice"] = notice
    return RedirectResponse("/wiki/" + path, status_code=303)


def number(value):
    if not str(value).isascii() or not str(value).isdigit() or len(str(value)) > 10 or not 1 <= int(value) <= 2147483647:
        raise WebError(422, "Проверьте числовой параметр.")
    return int(value)
