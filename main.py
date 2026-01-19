from __future__ import annotations

import os
import secrets
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler as default_http_exception_handler
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.templating import Jinja2Templates

from blog.db import get_database_url, get_db, make_session_maker
from blog.db_models import BlogPost, init_db
from blog.loader import load_source_posts
from blog.repository import authenticate_user, create_post, create_user, get_post, get_user_by_id, get_user_by_username, list_posts
from blog.security import ensure_csrf_token, validate_csrf_token

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content" / "posts"

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
logger = logging.getLogger(__name__)


def get_secret_key() -> str:
    value = os.getenv("BLOG_SECRET_KEY", "").strip()
    if value:
        return value
    return "dev-secret-change-me"


def create_app(*, database_url: str | None = None, secret_key: str | None = None) -> FastAPI:
    database_url = database_url or get_database_url()
    secret_key = secret_key or get_secret_key()
    engine, session_local = make_session_maker(database_url)

    app = FastAPI(title="Simple Blog")
    app.state.db_engine = engine
    app.state.db_session_local = session_local

    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        same_site="lax",
        https_only=False,
    )
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    def db_dep() -> Session:
        yield from get_db(app.state.db_session_local)

    def render(request: Request, template_name: str, context: dict, *, status_code: int = 200) -> HTMLResponse:
        user = None
        user_id = request.session.get("user_id")
        if isinstance(user_id, int):
            with session_local() as db:
                user = get_user_by_id(db, user_id)
        csrf_token = ensure_csrf_token(request.session)
        try:
            static_version = int((BASE_DIR / "static" / "styles.css").stat().st_mtime)
        except OSError:
            static_version = 1
        full_context = {
            "request": request,
            "current_user": user,
            "csrf_token": csrf_token,
            "static_version": static_version,
            **context,
        }
        return templates.TemplateResponse(template_name, full_context, status_code=status_code)

    @app.on_event("startup")
    def on_startup() -> None:
        init_db(engine)
        CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        with session_local() as db:
            has_any = db.query(BlogPost.id).limit(1).first() is not None
            if not has_any:
                for src in load_source_posts(CONTENT_DIR):
                    created_at = dt_from_date(src.date)
                    create_post(
                        db,
                        title=src.title,
                        slug=src.slug,
                        summary=src.summary,
                        content_md=src.body,
                        created_at=created_at,
                    )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> HTMLResponse:
        if exc.status_code == 404:
            return render(request, "404.html", {}, status_code=404)
        return await default_http_exception_handler(request, exc)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request, db: Session = Depends(db_dep)) -> HTMLResponse:
        posts = list_posts(db)
        return render(request, "index.html", {"posts": posts})

    @app.get("/post/{slug}", response_class=HTMLResponse)
    async def post_detail(request: Request, slug: str, db: Session = Depends(db_dep)) -> HTMLResponse:
        post = get_post(db, slug)
        if post is None:
            raise HTTPException(status_code=404)
        return render(request, "post.html", {"post": post})

    @app.get("/about", response_class=HTMLResponse)
    async def about(request: Request) -> HTMLResponse:
        return render(request, "about.html", {})

    @app.get("/register", response_class=HTMLResponse)
    async def register_get(request: Request) -> HTMLResponse:
        return render(request, "register.html", {"error": None})

    @app.post("/register")
    async def register_post(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
        csrf_token: str = Form(""),
        db: Session = Depends(db_dep),
    ):
        if not validate_csrf_token(request.session, csrf_token):
            raise HTTPException(status_code=400)
        username = username.strip()
        if not username or not password:
            return render(request, "register.html", {"error": "用户名和密码不能为空"}, status_code=400)
        if len(password.encode("utf-8")) > 1024:
            return render(request, "register.html", {"error": "密码过长（请控制在 1024 字节以内）"}, status_code=400)
        if get_user_by_username(db, username) is not None:
            return render(request, "register.html", {"error": "用户名已存在"}, status_code=400)
        try:
            user = create_user(db, username=username, password=password)
        except ValueError as e:
            logger.exception("Registration password rejected: %s", e)
            msg = str(e)
            if "72 bytes" in msg:
                msg = "密码过长（bcrypt 限制为 72 字节，已自动兼容处理；请缩短密码后重试）"
            else:
                msg = f"密码不符合要求：{msg}"
            return render(request, "register.html", {"error": msg}, status_code=400)
        request.session["user_id"] = user.id
        return RedirectResponse(url="/", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    async def login_get(request: Request, next: str = "/") -> HTMLResponse:
        return render(request, "login.html", {"error": None, "next": next})

    @app.post("/login")
    async def login_post(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
        next: str = Form("/"),
        csrf_token: str = Form(""),
        db: Session = Depends(db_dep),
    ):
        if not validate_csrf_token(request.session, csrf_token):
            raise HTTPException(status_code=400)
        user = authenticate_user(db, username=username, password=password)
        if user is None:
            return render(request, "login.html", {"error": "用户名或密码错误", "next": next}, status_code=400)
        request.session["user_id"] = user.id
        return RedirectResponse(url=next or "/", status_code=303)

    @app.post("/logout")
    async def logout_post(request: Request, csrf_token: str = Form("")) -> RedirectResponse:
        if not validate_csrf_token(request.session, csrf_token):
            raise HTTPException(status_code=400)
        request.session.pop("user_id", None)
        return RedirectResponse(url="/", status_code=303)

    @app.get("/admin/new", response_class=HTMLResponse)
    async def new_post_get(request: Request):
        if not isinstance(request.session.get("user_id"), int):
            return RedirectResponse(url=f"/login?next=/admin/new", status_code=303)
        return render(request, "new_post.html", {"error": None, "form": {}})

    @app.post("/admin/new")
    async def new_post_post(
        request: Request,
        title: str = Form(...),
        slug: str = Form(""),
        summary: str = Form(""),
        content_md: str = Form(""),
        csrf_token: str = Form(""),
        db: Session = Depends(db_dep),
    ):
        if not isinstance(request.session.get("user_id"), int):
            return RedirectResponse(url=f"/login?next=/admin/new", status_code=303)
        if not validate_csrf_token(request.session, csrf_token):
            raise HTTPException(status_code=400)
        if not title.strip():
            return render(
                request,
                "new_post.html",
                {"error": "标题不能为空", "form": {"title": title, "slug": slug, "summary": summary, "content_md": content_md}},
                status_code=400,
            )
        post = create_post(db, title=title, slug=slug or None, summary=summary or None, content_md=content_md or "")
        return RedirectResponse(url=f"/post/{post.slug}", status_code=303)

    return app


def dt_from_date(d) -> "dt.datetime":
    import datetime as dt

    return dt.datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=dt.timezone.utc)


app = create_app()

