
from fastapi import FastAPI
from app.web.routes import setup_web

from app.routers import (
    articles,
    auth,
    comments,
    ratings,
    system,
    tags,
    users,
    links,
)

app = FastAPI(
    title="WikiNet REST API",
    description="REST API для базы знаний WikiNet",
    version="1.0.0",
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(articles.router)
app.include_router(comments.router)
app.include_router(tags.router)
app.include_router(ratings.router)

app.include_router(users.router)
app.include_router(links.router)

# ЛР 6. Интерфейс работает в процессе API.
setup_web(app)
