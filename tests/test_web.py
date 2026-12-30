"""Tests for the local web companion's HTML and JSON workflows."""

import pytest
from fastapi.testclient import TestClient

from contextvault.db.repository import SnippetRepository
from contextvault.web.server import create_app


@pytest.fixture
def web_client(tmp_path):
    repository = SnippetRepository(tmp_path / "web.sqlite3")
    client = TestClient(create_app(repository))
    return client, repository


def test_index_uses_templates_and_escapes_snippet_content(web_client):
    client, repository = web_client
    repository.create("<Prompt>", "Keep <script> out & safe", "Web")

    response = client.get("/")

    assert response.status_code == 200
    assert "cdn.tailwindcss.com" in response.text
    assert "unpkg.com/htmx.org" in response.text
    assert 'id="clipboard-fallback"' in response.text
    assert "&lt;Prompt&gt;" in response.text
    assert "Keep &lt;script&gt; out &amp; safe" in response.text
    assert "6 snippets" in response.text


def test_search_returns_json_or_filtered_htmx_partial(web_client):
    client, repository = web_client
    repository.create("Android workflow", "Use local device context", "Mobile", ["android"])
    repository.create("Desktop workflow", "Use desktop context", "Desktop")

    response = client.get(
        "/api/snippets?q=workflow&category=Mobile",
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 200
    assert [item["title"] for item in response.json()["snippets"]] == ["Android workflow"]
    assert "Mobile" in response.json()["categories"]

    partial = client.get("/api/snippets?q=workflow&category=Mobile")
    assert partial.status_code == 200
    assert "Android workflow" in partial.text
    assert "Desktop workflow" not in partial.text
    assert "<article" in partial.text


def test_crud_and_template_rendering_share_the_repository(web_client):
    client, repository = web_client
    created = client.post(
        "/api/snippets",
        json={
            "title": "Release prompt",
            "content": "Prepare {{project}} for {{version}}",
            "category": "Release",
            "tags": ["ship", "notes"],
        },
    )
    assert created.status_code == 201
    snippet_id = created.json()["id"]
    assert created.json()["tags"] == "ship, notes"
    assert repository.get(snippet_id).title == "Release prompt"
    assert client.get(f"/api/snippets/{snippet_id}").json()["content"] == "Prepare {{project}} for {{version}}"

    rendered = client.post(
        f"/api/snippets/{snippet_id}/render",
        json={"values": {"project": "ContextVault", "version": "2.0"}},
    )
    assert rendered.status_code == 200
    assert rendered.json()["text"] == "Prepare ContextVault for 2.0"
    assert repository.get(snippet_id).usage_count == 1

    missing_value = client.post(
        f"/api/snippets/{snippet_id}/render", json={"values": {"project": "ContextVault"}}
    )
    assert missing_value.status_code == 422
    assert "version" in missing_value.json()["detail"]

    updated = client.put(
        f"/api/snippets/{snippet_id}",
        json={"title": "Release checklist", "is_favorite": True},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Release checklist"
    assert updated.json()["is_favorite"] is True

    assert client.delete(f"/api/snippets/{snippet_id}").status_code == 204
    assert repository.get(snippet_id) is None
    assert client.delete(f"/api/snippets/{snippet_id}").status_code == 404


def test_invalid_mutation_payloads_and_cross_origin_requests_are_rejected(web_client):
    client, _repository = web_client

    empty_title = client.post("/api/snippets", json={"title": "  ", "content": "Body"})
    assert empty_title.status_code == 422

    cross_origin = client.post(
        "/api/snippets",
        json={"title": "Blocked", "content": "Body"},
        headers={"Origin": "https://attacker.example"},
    )
    assert cross_origin.status_code == 403