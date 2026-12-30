"""CRUD and full-text search operations for snippets."""

import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from contextvault.config import DATABASE_PATH
from contextvault.db.database import connection_scope, initialize_database
from contextvault.db.models import Snippet


def _to_snippet(row: sqlite3.Row) -> Snippet:
    return Snippet(
        id=row["id"],
        title=row["title"],
        content=row["content"],
        category=row["category"],
        tags=row["tags"],
        is_favorite=bool(row["is_favorite"]),
        usage_count=row["usage_count"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _normalize_tags(tags: str | Sequence[str]) -> str:
    if isinstance(tags, str):
        return tags
    return ", ".join(str(tag) for tag in tags)


class SnippetRepository:
    """A small repository that owns no persistent SQLite connections."""

    def __init__(self, db_path: Path | str = DATABASE_PATH) -> None:
        self.db_path = Path(db_path)
        initialize_database(self.db_path)

    def create(
        self,
        title: str,
        content: str,
        category: str = "General",
        tags: str | Sequence[str] = "",
        is_favorite: bool = False,
    ) -> Snippet:
        """Create and return a snippet."""
        with connection_scope(self.db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO snippets (title, content, category, tags, is_favorite)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, content, category, _normalize_tags(tags), int(is_favorite)),
            )
            row = connection.execute(
                "SELECT * FROM snippets WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            if row is None:
                raise RuntimeError("Inserted snippet could not be loaded")
            return _to_snippet(row)

    def get(self, snippet_id: int) -> Snippet | None:
        """Return a snippet by ID, or `None` when it does not exist."""
        with connection_scope(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM snippets WHERE id = ?", (snippet_id,)
            ).fetchone()
            return _to_snippet(row) if row is not None else None

    def list(
        self,
        category: str | None = None,
        favorite_only: bool = False,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Snippet]:
        """List snippets newest-first, with optional category and paging filters."""
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("limit and offset must be non-negative")
        clauses: list[str] = []
        parameters: list[Any] = []
        if category is not None:
            clauses.append("category = ?")
            parameters.append(category)
        if favorite_only:
            clauses.append("is_favorite = 1")
        query = "SELECT * FROM snippets"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC, id DESC"
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            parameters.extend((limit, offset))
        elif offset:
            query += " LIMIT -1 OFFSET ?"
            parameters.append(offset)
        with connection_scope(self.db_path) as connection:
            return [_to_snippet(row) for row in connection.execute(query, parameters)]

    def update(self, snippet_id: int, **changes: Any) -> Snippet | None:
        """Update supported snippet fields and return the updated record."""
        allowed = {"title", "content", "category", "tags", "is_favorite"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"Unsupported snippet fields: {', '.join(sorted(unknown))}")
        if "tags" in changes:
            changes["tags"] = _normalize_tags(changes["tags"])
        if "is_favorite" in changes:
            changes["is_favorite"] = int(bool(changes["is_favorite"]))
        with connection_scope(self.db_path) as connection:
            if changes:
                assignments = ", ".join(f"{field} = ?" for field in changes)
                values = list(changes.values())
                values.append(snippet_id)
                connection.execute(
                    f"UPDATE snippets SET {assignments}, "
                    "updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') WHERE id = ?",
                    values,
                )
            row = connection.execute(
                "SELECT * FROM snippets WHERE id = ?", (snippet_id,)
            ).fetchone()
            return _to_snippet(row) if row is not None else None

    def delete(self, snippet_id: int) -> bool:
        """Delete a snippet and return whether a record was removed."""
        with connection_scope(self.db_path) as connection:
            cursor = connection.execute("DELETE FROM snippets WHERE id = ?", (snippet_id,))
            return cursor.rowcount > 0

    def search(self, query: str, limit: int | None = None) -> list[Snippet]:
        """Search indexed fields using a safely quoted literal FTS5 phrase."""
        if limit is not None and limit < 0:
            raise ValueError("limit must be non-negative")
        if not query.strip() or limit == 0:
            return []
        phrase = '"' + query.strip().replace('"', '""') + '"'
        sql = """
            SELECT snippets.*, bm25(snippets_fts) AS relevance
            FROM snippets_fts
            JOIN snippets ON snippets.id = snippets_fts.rowid
            WHERE snippets_fts MATCH ?
            ORDER BY relevance, snippets.id
        """
        parameters: list[Any] = [phrase]
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(limit)
        with connection_scope(self.db_path) as connection:
            return [_to_snippet(row) for row in connection.execute(sql, parameters)]

    def increment_usage(self, snippet_id: int) -> Snippet | None:
        """Increment usage count and update the modification timestamp."""
        with connection_scope(self.db_path) as connection:
            connection.execute(
                """
                UPDATE snippets
                SET usage_count = usage_count + 1,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (snippet_id,),
            )
            row = connection.execute(
                "SELECT * FROM snippets WHERE id = ?", (snippet_id,)
            ).fetchone()
            return _to_snippet(row) if row is not None else None
