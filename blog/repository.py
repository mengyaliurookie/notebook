from __future__ import annotations

import datetime as dt
from typing import Optional

import markdown as md
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from .db_models import BlogPost, User
from .loader import infer_summary, slugify
from .models import Post, PostSummary
from .security import hash_password, verify_password


def render_markdown(text: str) -> str:
    return md.markdown(text, extensions=["fenced_code", "tables"], output_format="html5")


def list_posts(db: Session) -> list[PostSummary]:
    stmt: Select[tuple[BlogPost]] = select(BlogPost).order_by(BlogPost.created_at.desc(), BlogPost.id.desc())
    posts = db.execute(stmt).scalars().all()
    return [
        PostSummary(
            title=p.title,
            slug=p.slug,
            date=p.created_at.date(),
            summary=p.summary,
        )
        for p in posts
    ]


def get_post(db: Session, slug: str) -> Optional[Post]:
    stmt: Select[tuple[BlogPost]] = select(BlogPost).where(BlogPost.slug == slug)
    p = db.execute(stmt).scalar_one_or_none()
    if p is None:
        return None
    return Post(title=p.title, slug=p.slug, date=p.created_at.date(), summary=p.summary, html=p.content_html, source_path=None)


def ensure_unique_post_slug(db: Session, desired_slug: str) -> str:
    base = slugify(desired_slug)
    candidate = base
    i = 2
    while True:
        exists = db.execute(select(BlogPost.id).where(BlogPost.slug == candidate)).scalar_one_or_none()
        if exists is None:
            return candidate
        candidate = f"{base}-{i}"
        i += 1


def create_post(
    db: Session,
    *,
    title: str,
    slug: Optional[str],
    summary: Optional[str],
    content_md: str,
    created_at: Optional[dt.datetime] = None,
) -> BlogPost:
    effective_slug = ensure_unique_post_slug(db, slug or title)
    effective_summary = (summary or "").strip() or infer_summary(content_md)
    html = render_markdown(content_md)
    post = BlogPost(
        title=title.strip() or "Untitled",
        slug=effective_slug,
        summary=effective_summary,
        content_md=content_md,
        content_html=html,
    )
    if created_at is not None:
        post.created_at = created_at
        post.updated_at = created_at
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.get(User, user_id)


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    stmt: Select[tuple[User]] = select(User).where(User.username == username)
    return db.execute(stmt).scalar_one_or_none()


def create_user(db: Session, *, username: str, password: str) -> User:
    username = username.strip()
    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, *, username: str, password: str) -> Optional[User]:
    user = get_user_by_username(db, username.strip())
    if user is None:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user

