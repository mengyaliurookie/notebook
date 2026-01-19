from __future__ import annotations

import datetime as dt
from typing import Optional

from pydantic import BaseModel, Field


class PostMeta(BaseModel):
    title: str
    slug: str
    date: dt.date
    summary: str = ""


class PostSummary(PostMeta):
    pass


class Post(PostMeta):
    html: str = Field(default="")
    source_path: Optional[str] = None

