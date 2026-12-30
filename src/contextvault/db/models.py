"""Typed database models."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Snippet:
    """A saved prompt or context snippet."""

    id: int
    title: str
    content: str
    category: str
    tags: str
    is_favorite: bool
    usage_count: int
    created_at: str
    updated_at: str