"""SQLite connection management, schema creation, and initial content."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from contextvault.config import DATABASE_PATH

_SEED_SNIPPETS = (
    (
        "System Architecture Prompt",
        "Act as a principal software architect. Design {{system_name}} for {{users}}. "
        "Cover the requirements, component boundaries, data model, API contracts, "
        "security, deployment, trade-offs, and phased implementation plan. "
        "Constraints: {{constraints}}.",
        "Architecture",
        "design, system, planning",
    ),
    (
        "Pytest Generator",
        "Create comprehensive pytest tests for {{target}}. Cover normal behavior, "
        "boundary conditions, invalid input, and failure paths. Use fixtures and "
        "parameterization where useful, isolate external dependencies, and explain "
        "the behavior each test protects.",
        "Testing",
        "pytest, tests, python",
    ),
    (
        "Code Review Checklist",
        "Review the following change for {{language_or_stack}}. Prioritize correctness, "
        "security, data integrity, performance, compatibility, and maintainability. "
        "Report only actionable findings with severity, file/line, impact, and a "
        "specific fix. If no issues are found, say so clearly. Context: {{context}}.",
        "Code Review",
        "review, quality, security",
    ),
    (
        "Git Commit Conventional",
        "Write one concise Conventional Commit message for these changes: {{changes}}. "
        "Use an appropriate type and optional scope, describe the user-facing impact, "
        "and include a breaking-change footer only when warranted. Do not invent details.",
        "Git",
        "git, commit, conventional-commits",
    ),
    (
        "Bug Root Cause Analyzer",
        "Investigate this bug: {{symptom}}. Expected behavior: {{expected}}. "
        "Observed behavior: {{observed}}. Trace the causal chain from evidence, "
        "identify the smallest root cause, consider regressions and edge cases, "
        "and propose a minimal fix plus a test that reproduces the failure.",
        "Debugging",
        "debugging, root-cause, fix",
    ),
)


def open_connection(db_path: Path | str = DATABASE_PATH) -> sqlite3.Connection:
    """Open a configured SQLite connection; the caller must close it."""
    path = Path(db_path)
    if str(db_path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def connection_scope(db_path: Path | str = DATABASE_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a connection with transaction handling and guaranteed cleanup."""
    connection = open_connection(db_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(db_path: Path | str = DATABASE_PATH) -> None:
    """Create the schema, FTS synchronization triggers, and one-time seed data."""
    with connection_scope(db_path) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("BEGIN IMMEDIATE")
        try:
            existing_schema = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'snippets'"
            ).fetchone()
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS snippets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'General',
                    tags TEXT NOT NULL DEFAULT '',
                    is_favorite INTEGER NOT NULL DEFAULT 0 CHECK (is_favorite IN (0, 1)),
                    usage_count INTEGER NOT NULL DEFAULT 0 CHECK (usage_count >= 0),
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                )
                """
            )
            connection.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS snippets_fts USING fts5(
                    title, content, category, tags,
                    content='snippets', content_rowid='id'
                )
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS snippets_ai AFTER INSERT ON snippets BEGIN
                    INSERT INTO snippets_fts(rowid, title, content, category, tags)
                    VALUES (new.id, new.title, new.content, new.category, new.tags);
                END
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS snippets_ad AFTER DELETE ON snippets BEGIN
                    INSERT INTO snippets_fts(snippets_fts, rowid, title, content, category, tags)
                    VALUES ('delete', old.id, old.title, old.content, old.category, old.tags);
                END
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS snippets_au AFTER UPDATE ON snippets BEGIN
                    INSERT INTO snippets_fts(snippets_fts, rowid, title, content, category, tags)
                    VALUES ('delete', old.id, old.title, old.content, old.category, old.tags);
                    INSERT INTO snippets_fts(rowid, title, content, category, tags)
                    VALUES (new.id, new.title, new.content, new.category, new.tags);
                END
                """
            )
            if existing_schema is None:
                connection.executemany(
                    """
                    INSERT INTO snippets (title, content, category, tags)
                    VALUES (?, ?, ?, ?)
                    """,
                    _SEED_SNIPPETS,
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def connect(db_path: Path | str = DATABASE_PATH) -> sqlite3.Connection:
    """Compatibility alias for opening a configured connection."""
    return open_connection(db_path)