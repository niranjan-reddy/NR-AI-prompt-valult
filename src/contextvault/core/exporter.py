"""Markdown backup helpers for saved snippets."""

import re
from pathlib import Path
from typing import Iterable

from contextvault.db.models import Snippet


def _safe_filename(title: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", title.strip()).strip(".-_")
    return normalized[:100] or "snippet"


def export_markdown(snippets: Iterable[Snippet], destination: Path | str) -> list[Path]:
    """Write each snippet as UTF-8 Markdown without overwriting existing files."""
    folder = Path(destination)
    folder.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for snippet in snippets:
        stem = _safe_filename(snippet.title)
        path = folder / f"{stem}.md"
        suffix = 2
        while path.exists():
            path = folder / f"{stem}-{suffix}.md"
            suffix += 1
        tags = ", ".join(tag.strip() for tag in snippet.tags.split(",") if tag.strip())
        document = (
            f"# {snippet.title}\n\n"
            f"- Category: {snippet.category}\n"
            f"- Tags: {tags}\n"
            f"- Favorite: {'yes' if snippet.is_favorite else 'no'}\n\n"
            f"{snippet.content.rstrip()}\n"
        )
        path.write_text(document, encoding="utf-8")
        written.append(path)
    return written