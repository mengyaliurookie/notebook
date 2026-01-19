from __future__ import annotations

import os
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def get_database_url() -> str:
    url = os.getenv("BLOG_DATABASE_URL", "").strip()
    if url:
        if url.startswith("mysql://"):
            return "mysql+pymysql://" + url[len("mysql://") :]
        return url
    return "sqlite:///./blog.db"


def create_db_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(database_url, future=True, connect_args=connect_args)


def make_session_maker(database_url: str):
    engine = create_db_engine(database_url)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
    return engine, session_local


def get_db(session_local: sessionmaker) -> Iterator[Session]:
    db = session_local()
    try:
        yield db
    finally:
        db.close()

