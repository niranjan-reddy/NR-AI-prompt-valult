"""Tests for safe Markdown vault backups."""

from contextvault.core.exporter import export_markdown
from contextvault.db.repository import SnippetRepository


def test_export_markdown_sanitizes_names_and_never_overwrites(tmp_path):
    repository = SnippetRepository(tmp_path / "export.sqlite3")
    repository.create("Architecture / Plan", "Design **carefully**", "Architecture", ["design"])
    repository.create("Architecture / Plan", "Second copy", "Architecture")
    destination = tmp_path / "backup"

    paths = export_markdown(repository.list(), destination)

    assert len(paths) == 7  # The repository intentionally includes five starter prompts.
    assert len({path.name for path in paths}) == 7
    assert all(path.parent == destination for path in paths)
    matching = [path for path in paths if path.name.startswith("Architecture-Plan")]
    assert len(matching) == 2
    assert all("# Architecture / Plan" in path.read_text(encoding="utf-8") for path in matching)
    existing = paths[0].read_text(encoding="utf-8")
    export_markdown(repository.list(), destination)
    assert paths[0].read_text(encoding="utf-8") == existing