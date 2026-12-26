"""HTML-маршруты ЛР 6. Данные и права проверяет существующий REST API."""
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.routers.articles import TRANSITIONS
from .api import ROOT, KINDS, FIELDS, WebError, call, go, number, page, prepare

router = APIRouter(prefix="/wiki", include_in_schema=False, dependencies=[Depends(prepare)])


@router.get("/")
async def home(request: Request, account: str = ""):
    rows = await call(request, "GET", "/articles")
    return page(request, "home", "Главная", rows=rows[::-1][:4], account=account)


@router.post("/account/{action}")
async def account(request: Request, action: str):
    if action == "logout":
        request.session.clear()
        return go(request, "")
    if action not in ("login", "register"):
        raise WebError(404, "Неизвестное действие")
    f = request.state.form
    credentials = {"username": f.get("username"), "password": f.get("password")}
    try:
        if action == "register":
            await call(request, "POST", "/register", dict(credentials, email=f.get("email")))
        result = await call(request, "POST", "/login", credentials)
    except WebError as error:
        return page(request, "home", "Вход", error.status_code, account=action,
                    error=error.detail, username=f.get("username"), email=f.get("email"))
    request.session.clear()
    request.session["uid"] = result["user"]["id"]
    return go(request, "", "Учётная запись создана." if action == "register" else None)


@router.get("/articles")
async def catalog(request: Request, search: str = "", kind: str = "", tag: str = ""):
    params = {}
    if search.strip():
        params["search"] = search.strip()
    if tag:
        params["tag_id"] = number(tag)
    if kind and kind not in KINDS:
        raise WebError(404, "Неизвестный тип статьи")
    path = "/articles"
    if kind and not params:
        path += "/" + kind
    elif kind:
        params["type"] = kind.upper()
    rows = await call(request, "GET", path, params=params)
    tags = await call(request, "GET", "/tags")
    return page(request, "list", "Статьи", rows=rows[::-1], tags=tags,
                search=search, kind=kind, tag=tag)


@router.get("/articles/{aid:int}")
async def card(request: Request, aid: int, limit: int = 5):
    path = f"/articles/{aid}"
    article = await call(request, "GET", path)
    kind = article["type"].lower()
    data = article.get(kind) or {}
    fields = [(label, data[key]) for key, label in FIELDS.get(kind, {}).items() if data.get(key)]
    user = request.state.user or {}
    uid = user.get("id")
    admin = user.get("role") == "ADMIN"
    status = article["publication_status"]
    published = status == "PUBLISHED"
    rows = await call(request, "GET", "/articles")
    titles = {r["id"]: r["title"] for r in rows if r["id"] != aid}
    tags = await call(request, "GET", "/tags")
    attached = {t["id"] for t in article["tags"]}
    comments, ratings, similar = [], [], []
    unavailable = False
    if published:
        comments = [c for c in await call(request, "GET", "/comments") if c["article_id"] == aid]
        ratings = [r for r in await call(request, "GET", "/ratings") if r["article_id"] == aid]
        try:
            result = await call(request, "GET", path + "/similar", params={"limit": limit})
            similar = result["recommendations"]
        except WebError as error:
            if error.status_code < 500:
                raise
            unavailable = True
    for link in article["relations"]:
        link["other"] = (link["target_article_id"] if link["source_article_id"] == aid
                         else link["source_article_id"])
    return page(request, "card", article["title"], a=article, fields=fields,
                published=published, titles=titles, comments=comments, ratings=ratings,
                mine=next((r for r in ratings if r["user_id"] == uid), None),
                available=[t for t in tags if t["id"] not in attached],
                similar=similar, unavailable=unavailable, limit=limit,
                own=uid == article["author_id"], editable=admin or status in ("DRAFT", "REJECTED"),
                transitions=TRANSITIONS.get(status, set()))


@router.get("/new")
@router.get("/articles/{aid:int}/edit")
async def edit(request: Request, aid: int | None = None, kind: str = "character"):
    a = await call(request, "GET", f"/articles/{aid}") if aid is not None else {}
    if a:
        kind = a["type"].lower()
    return await editor_page(request, aid, kind, {**a, **(a.get(kind) or {})})


async def editor_page(request, aid, kind, values, error=None):
    if kind not in KINDS:
        raise WebError(404, "Неизвестный тип статьи")
    places = []
    if kind == "location":
        places = [a for a in await call(request, "GET", "/articles/location") if a["id"] != aid]
    return page(request, "form", "Редактирование" if aid else "Новая статья",
                error.status_code if error else 200, aid=aid, kind=kind, values=values,
                fields=FIELDS[kind], places=places, error=error.detail if error else None)


@router.post("/new")
@router.post("/articles/{aid:int}/edit")
async def save(request: Request, aid: int | None = None):
    f = request.state.form
    kind = f.get("kind")
    if kind not in KINDS:
        raise WebError(422, "Выберите тип статьи")
    base = {key: f.get(key, "").strip() for key in ("title", "description", "content")}
    details = {key: f.get(key) or None for key in FIELDS[kind]}
    try:
        if aid is None:
            result = await call(request, "POST", "/articles/" + kind, {"article": base, kind: details})
        else:
            if details:
                base[kind] = details
            result = await call(request, "PATCH", f"/articles/{aid}", base)
    except WebError as error:
        return await editor_page(request, aid, kind, f, error)
    return go(request, f"articles/{result['id']}", "Статья сохранена.")


@router.post("/articles/{aid:int}/action")
async def change(request: Request, aid: int):
    f = request.state.form
    action = f.get("action")
    path = f"/articles/{aid}"
    back = f"articles/{aid}"
    if action == "delete":
        await call(request, "DELETE", path)
        return go(request, "articles", "Статья удалена.")
    if action == "status":
        await call(request, "PATCH", path, {"publication_status": f.get("status")})
    elif action in ("attach", "detach"):
        method = "POST" if action == "attach" else "DELETE"
        await call(request, method, path + "/tags/" + str(number(f.get("id"))))
    elif action == "link":
        await call(request, "POST", path + "/relations",
                   {"target_article_id": f.get("target"), "relation_type": f.get("label")})
    elif action == "unlink":
        await call(request, "DELETE", "/relations/" + str(number(f.get("id"))))
    elif action in ("comment", "rating", "delete-comment", "delete-rating"):
        resource = "/comments" if action.endswith("comment") else "/ratings"
        key = "text" if resource == "/comments" else "value"
        if f.get("id"):
            resource += "/" + str(number(f["id"]))
            if action.startswith("delete-"):
                await call(request, "DELETE", resource)
            else:
                await call(request, "PATCH", resource, {key: f.get(key)})
        else:
            await call(request, "POST", resource, {"article_id": aid, key: f.get(key)})
        back += "#discussion"
    else:
        raise WebError(422, "Неизвестное действие")
    return go(request, back, "Изменения сохранены.")


@router.post("/tags")
async def tags(request: Request):
    f = request.state.form
    if f.get("id"):
        path = "/tags/" + str(number(f["id"]))
        if f.get("action") == "delete":
            await call(request, "DELETE", path)
        else:
            await call(request, "PUT", path, {"name": f.get("name")})
    else:
        await call(request, "POST", "/tags", {"name": f.get("name")})
    return go(request, "articles#tags", "Список тегов обновлён.")


@router.get("/admin")
async def admin(request: Request):
    users = await call(request, "GET", "/users")
    rows = await call(request, "GET", "/articles")
    return page(request, "admin", "Управление", users=users,
                rows=[r for r in rows if r["publication_status"] == "PENDING"])


@router.post("/admin/{uid:int}")
async def manage(request: Request, uid: int):
    f = request.state.form
    if "role" in f:
        await call(request, "PATCH", f"/users/{uid}/role", {"role": f["role"]})
    else:
        await call(request, "PATCH", f"/users/{uid}/block", {"is_blocked": f.get("blocked")})
    return go(request, "admin", "Данные пользователя обновлены.")


def setup_web(app):
    app.add_middleware(SessionMiddleware, session_cookie="wiki_session", path="/wiki",
                       secret_key=secrets.token_hex(32),
                       max_age=28800, same_site="lax")
    app.mount("/wiki/static", StaticFiles(directory=ROOT / "static"), name="wiki_static")
    app.include_router(router)

    @app.exception_handler(WebError)
    async def web_error(request, exc):
        return page(request, "error", "Ошибка", exc.status_code, message=exc.detail)
