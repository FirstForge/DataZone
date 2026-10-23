"""HTTP composition only. Schema upgrades and workers have separate entrypoints."""

import logging, threading
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request as HTTPRequest
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy import select
from backend.config import settings
from backend.db import ROOT, DB, Base, engine
from backend.models import *  # Compatibility for integrations; new code imports models directly.
from backend.permissions import *
from backend.graph import graph, triples, project
from backend.tasks import worker, stop_worker
from backend.auth import router as auth_router, current
from backend.teams import router as team_router
from backend.auth_models import Instance
from backend.model_config import (
    install_model_routes,
    model_summary,
    active_connection,
    resolve_question_model,
)
from backend.search import install_search_routes, run_search, status as search_status

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app):
    settings.validate()
    with DB() as s:
        if not s.get(Instance, 1):
            raise RuntimeError(
                "请先运行 python -m backend.manage init 升级并初始化实例"
            )
    graph.verify_connectivity()
    stop_worker.clear()
    thread = None
    if settings.embedded_worker:
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
    yield
    stop_worker.set()
    if thread:
        thread.join(timeout=5)
    graph.close()
    engine.dispose()


app = FastAPI(title="DataZone API", lifespan=lifespan)


class BrowserPolicy(BaseHTTPMiddleware):
    async def dispatch(self, request: HTTPRequest, call_next):
        if request.url.path.startswith("/api") and request.method not in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            origin = request.headers.get("origin", "")
            legacy_demo = settings.demo and request.headers.get(
                "authorization", ""
            ).startswith("Bearer ")
            demo_login = (
                settings.demo and request.url.path == "/api/auth/demo" and not origin
            )
            if origin != settings.public_url and not legacy_demo and not demo_login:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "请求来源无效，请从配置的服务器地址打开应用"},
                )
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    status_code=403, content={"detail": "不允许跨站请求"}
                )
        response = await call_next(request)
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response


app.add_middleware(BrowserPolicy)
app.include_router(auth_router)
app.include_router(team_router)
from backend.routes import (
    workspace,
    chats,
    documents,
    graph as graph_routes,
    members,
    settings as settings_routes,
)

for module in (workspace, chats, documents, graph_routes, members, settings_routes):
    app.include_router(module.router)
install_model_routes(app)
install_search_routes(app)
# Preserve functions imported by existing integration tests during the refactor.
from backend.routes.chats import ownchat, chat_summary, score


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": "输入内容有误："
            + "；".join(e["msg"][:200] for e in exc.errors()[:3])
        },
    )
