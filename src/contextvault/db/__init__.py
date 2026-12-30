"""SQLite persistence for ContextVault."""

from contextvault.db.models import Snippet
from contextvault.db.repository import SnippetRepository

__all__ = ["Snippet", "SnippetRepository"]