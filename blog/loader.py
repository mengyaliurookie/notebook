from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import markdown as md

from .models import Post, PostSummary


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[\s_]+", "-", value)
    value = re.sub(r"[^a-z0-9\-]+", "", value)
    value = re.sub(r"-{2,}", "-", value)
    return value.strip("-") or "post"


def parse_front_matter(text: str) -> Tuple[Dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    meta: Dict[str, str] = {}
    i = 1
    while i < len(lines):
        line = lines[i].rstrip("\n")
        if line.strip() == "---":
            body = "\n".join(lines[i + 1 :]).lstrip("\n")
            return meta, body
        if ":" in line:
            key, raw_value = line.split(":", 1)
            meta[key.strip().lower()] = raw_value.strip()
        i += 1

    return {}, text


def infer_summary(body: str, max_len: int = 160) -> str:
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"\s+", " ", line)
        return (line[: max_len - 1] + "…") if len(line) > max_len else line
    return ""


def parse_date(value: str) -> Optional[dt.date]:
    value = value.strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


@dataclass(frozen=True)
class SourcePost:
    path: Path
    title: str
    slug: str
    date: dt.date
    summary: str
    body: str


def load_source_posts(content_dir: Path) -> List[SourcePost]:
    posts: List[SourcePost] = []
    for path in sorted(content_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, body = parse_front_matter(text)

        filename_slug = slugify(path.stem)
        slug = slugify(meta.get("slug", filename_slug))

        title = meta.get("title") or path.stem.replace("-", " ").replace("_", " ").strip() or "Untitled"

        date = parse_date(meta.get("date", "")) or dt.date.fromtimestamp(path.stat().st_mtime)
        summary = meta.get("summary") or infer_summary(body)

        posts.append(
            SourcePost(
                path=path,
                title=title,
                slug=slug,
                date=date,
                summary=summary,
                body=body,
            )
        )
    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)
    return posts


class BlogRepository:
    def __init__(self, content_dir: Path, reload_on_access: bool = False) -> None:
        self._content_dir = content_dir
        self._reload_on_access = reload_on_access
        self._posts_by_slug: Dict[str, SourcePost] = {}
        self._load()

    def _load(self) -> None:
        self._content_dir.mkdir(parents=True, exist_ok=True)
        posts = load_source_posts(self._content_dir)
        self._posts_by_slug = {p.slug: p for p in posts}

    def _maybe_reload(self) -> None:
        if self._reload_on_access:
            self._load()

    def list_posts(self) -> List[PostSummary]:
        self._maybe_reload()
        return [
            PostSummary(title=p.title, slug=p.slug, date=p.date, summary=p.summary)
            for p in self._posts_by_slug.values()
        ]

    def get_post(self, slug: str) -> Optional[Post]:
        self._maybe_reload()
        source = self._posts_by_slug.get(slug)
        if source is None:
            return None

        html = md.markdown(
            source.body,
            extensions=["fenced_code", "tables"],
            output_format="html5",
        )
        return Post(
            title=source.title,
            slug=source.slug,
            date=source.date,
            summary=source.summary,
            html=html,
            source_path=str(source.path),
        )

