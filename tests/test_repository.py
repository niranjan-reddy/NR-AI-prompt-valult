"""Tests for the SQLite snippet repository and FTS synchronization."""

import sqlite3

import pytest

from contextvault.db.database import connection_scope, initialize_database
from contextvault.db.repository import SnippetRepository


@pytest.fixture
def repository(tmp_path):
    return SnippetRepository(tmp_path / "test.sqlite3")


def test_initialization_enables_wal_and_seeds_five_templates(tmp_path):
    database_path = tmp_path / "nested" / "contextvault.sqlite3"

    initialize_database(database_path)
    repository = SnippetRepository(database_path)

    snippets = repository.list()
    assert len(snippets) == 5
    assert {snippet.title for snippet in snippets} == {
        "System Architecture Prompt",
        "Pytest Generator",
        "Code Review Checklist",
        "Git Commit Conventional",
        "Bug Root Cause Analyzer",
    }
    with connection_scope(database_path) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"


def test_seeds_are_not_reinserted_after_user_deletes_them(tmp_path):
    database_path = tmp_path / "test.sqlite3"
    repository = SnippetRepository(database_path)
    assert repository.delete(repository.list()[0].id)

    reopened = SnippetRepository(database_path)

    assert len(reopened.list()) == 4


def test_create_get_update_and_delete(repository):
    created = repository.create(
        "My prompt",
        "Review {{module}}",
        category="Review",
        tags=["code", "quality"],
        is_favorite=True,
    )
    assert created.tags == "code, quality"
    assert created.is_favorite is True
    assert created.usage_count == 0
    assert repository.get(created.id) == created

    updated = repository.update(created.id, title="Updated prompt", is_favorite=False)
    assert updated is not None
    assert updated.title == "Updated prompt"
    assert updated.is_favorite is False
    assert updated.updated_at >= created.updated_at
    assert repository.update(-1, title="No record") is None
    assert repository.delete(created.id) is True
    assert repository.get(created.id) is None
    assert repository.delete(created.id) is False


def test_list_filters_and_paging(repository):
    first = repository.create("First", "One", category="Custom", is_favorite=True)
    second = repository.create("Second", "Two", category="Custom")

    assert [item.id for item in repository.list(category="Custom")] == [second.id, first.id]
    assert [item.id for item in repository.list(favorite_only=True)] == [first.id]
    assert [item.id for item in repository.list(category="Custom", limit=1, offset=1)] == [
        first.id
    ]
    with pytest.raises(ValueError):
        repository.list(offset=-1)


def test_search_finds_title_content_category_and_tags(repository):
    snippet = repository.create(
        "A unique title",
        "Searchable body text",
        category="DistinctiveCategory",
        tags="rarelabel",
    )

    for query in ("unique", "searchable", "DistinctiveCategory", "rarelabel"):
        assert snippet in repository.search(query)
    assert repository.search("   ") == []
    assert repository.search("unique", limit=0) == []
    assert any(item.title == "Code Review Checklist" for item in repository.search('" OR *'))


def test_fts_triggers_track_direct_insert_update_and_delete(repository):
    with connection_scope(repository.db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO snippets (title, content) VALUES (?, ?)",
            ("TriggerBeforeTerm", "initial body"),
        )
        snippet_id = cursor.lastrowid
    assert repository.search("TriggerBeforeTerm")

    with connection_scope(repository.db_path) as connection:
        connection.execute(
            "UPDATE snippets SET title = ?, content = ? WHERE id = ?",
            ("TriggerAfterTerm", "replacement body", snippet_id),
        )
    assert repository.search("TriggerBeforeTerm") == []
    assert repository.search("TriggerAfterTerm")

    with connection_scope(repository.db_path) as connection:
        connection.execute("DELETE FROM snippets WHERE id = ?", (snippet_id,))
    assert repository.search("TriggerAfterTerm") == []


def test_fts_changes_roll_back_with_the_parent_row(repository):
    with connection_scope(repository.db_path) as connection:
        connection.execute("BEGIN")
        connection.execute(
            "INSERT INTO snippets (title, content) VALUES (?, ?)",
            ("RolledBackNeedle", "should not persist"),
        )
        connection.rollback()

    assert repository.search("RolledBackNeedle") == []


def test_usage_count_and_unknown_update_fields(repository):
    snippet = repository.create("Usage", "Count it")
    used = repository.increment_usage(snippet.id)
    assert used is not None
    assert used.usage_count == 1
    assert repository.increment_usage(-1) is None
    with pytest.raises(ValueError, match="Unsupported snippet fields"):
        repository.update(snippet.id, usage_count=3)


def test_database_constraints_reject_invalid_values(repository):
    with connection_scope(repository.db_path) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO snippets (title, content, is_favorite) VALUES (?, ?, ?)",
                ("Invalid", "body", 3),
            )