"""REST and HTMX routes for the shared snippet vault."""

from dataclasses import asdict
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, field_validator

from contextvault.core.parser import MissingTemplateVariablesError, render_template
from contextvault.db.models import Snippet
from contextvault.db.repository import SnippetRepository

_TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


class SnippetCreate(BaseModel):
    """Validated input for a new saved snippet."""

    model_config = ConfigDict(extra="forbid")

    title: str
    content: str
    category: str = "General"
    tags: str | list[str] = ""
    is_favorite: bool = False

    @field_validator("title", "category")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("content")
    @classmethod
    def require_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value


class SnippetUpdate(BaseModel):
    """Validated partial input for an existing snippet."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    content: str | None = None
    category: str | None = None
    tags: str | list[str] | None = None
    is_favorite: bool | None = None

    @field_validator("title", "category")
    @classmethod
    def require_nonempty_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("content")
    @classmethod
    def require_optional_content(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("must not be empty")
        return value


class SnippetRender(BaseModel):
    """Values used to fill a snippet's template variables."""

    model_config = ConfigDict(extra="forbid")

    values: dict[str, object] = Field(default_factory=dict)


def _snippet_data(snippet: Snippet) -> dict[str, object]:
    return asdict(snippet)


def _categories(repository: SnippetRepository) -> list[str]:
    return sorted({snippet.category for snippet in repository.list()})


def _is_same_origin(request: Request) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        return True
    parsed_origin = urlsplit(origin)
    request_origin = urlsplit(str(request.base_url))
    return (
        parsed_origin.scheme == request_origin.scheme
        and parsed_origin.netloc.lower() == request_origin.netloc.lower()
        and parsed_origin.path in ("", "/")
        and not parsed_origin.query
        and not parsed_origin.fragment
    )


def _require_same_origin(request: Request) -> None:
    if not _is_same_origin(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-origin request rejected")


def _search_results(repository: SnippetRepository, query: str, category: str | None):
    if query.strip():
        snippets = repository.search(query)
        if category:
            snippets = [snippet for snippet in snippets if snippet.category == category]
        return snippets
    return repository.list(category=category)


def create_router(repository: SnippetRepository) -> APIRouter:
    """Build HTML, HTMX, and JSON endpoints around the provided repository."""
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        snippets = repository.list()
        return _TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"snippets": snippets, "categories": _categories(repository)},
        )

    @router.get("/api/snippets")
    def list_snippets(request: Request, q: str = "", category: str | None = None):
        snippets = _search_results(repository, q, category)
        categories = _categories(repository)
        if "application/json" in request.headers.get("accept", "").lower():
            return JSONResponse(
                {"snippets": [_snippet_data(snippet) for snippet in snippets], "categories": categories}
            )
        return _TEMPLATES.TemplateResponse(
            request=request,
            name="snippet_list.html",
            context={"snippets": snippets},
        )

    @router.get("/api/snippets/{snippet_id}")
    def get_snippet(snippet_id: int) -> JSONResponse:
        snippet = repository.get(snippet_id)
        if snippet is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snippet not found")
        return JSONResponse(_snippet_data(snippet))

    @router.post("/api/snippets", status_code=status.HTTP_201_CREATED)
    def create_snippet(payload: SnippetCreate, request: Request) -> JSONResponse:
        _require_same_origin(request)
        snippet = repository.create(**payload.model_dump())
        return JSONResponse(_snippet_data(snippet), status_code=status.HTTP_201_CREATED)

    @router.put("/api/snippets/{snippet_id}")
    def update_snippet(snippet_id: int, payload: SnippetUpdate, request: Request) -> JSONResponse:
        _require_same_origin(request)
        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(status_code=HTTPStatus.UNPROCESSABLE_ENTITY, detail="No changes supplied")
        if any(value is None for value in changes.values()):
            raise HTTPException(status_code=HTTPStatus.UNPROCESSABLE_ENTITY, detail="Fields cannot be null")
        snippet = repository.update(snippet_id, **changes)
        if snippet is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snippet not found")
        return JSONResponse(_snippet_data(snippet))

    @router.delete("/api/snippets/{snippet_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_snippet(snippet_id: int, request: Request) -> Response:
        _require_same_origin(request)
        if not repository.delete(snippet_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snippet not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/api/snippets/{snippet_id}/render")
    def render_snippet(snippet_id: int, payload: SnippetRender, request: Request) -> JSONResponse:
        _require_same_origin(request)
        snippet = repository.get(snippet_id)
        if snippet is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snippet not found")
        try:
            text = render_template(snippet.content, payload.values)
        except MissingTemplateVariablesError as exc:
            raise HTTPException(
                status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
                detail=f"Missing values for template variables: {', '.join(exc.missing_variables)}",
            ) from exc
        repository.increment_usage(snippet_id)
        return JSONResponse({"id": snippet_id, "text": text})

    return router