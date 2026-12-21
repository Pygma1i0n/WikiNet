import socket

from fastapi import APIRouter

router = APIRouter(tags=["system"])


@router.get("/")
def root():
    return {
        "service": "WikiNet REST API",
        "docs": "/docs",
        "health": "/health",
    }


@router.get("/health")
def health():
    return {"status": "ok", "instance": socket.gethostname()}
