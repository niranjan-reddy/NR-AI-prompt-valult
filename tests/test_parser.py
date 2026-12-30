"""Tests for prompt-template placeholder parsing and rendering."""

import pytest

from contextvault.core.parser import (
    MissingTemplateVariablesError,
    extract_variables,
    render_template,
)


def test_extract_variables_preserves_first_occurrence_order():
    assert extract_variables("{{project}} uses {{ language }} and {{project}}") == [
        "project",
        "language",
    ]


def test_extract_variables_ignores_invalid_placeholder_names():
    assert extract_variables("{{has-dash}} {{2starts_with_digit}} {{valid_name}}") == [
        "valid_name"
    ]


def test_render_template_replaces_repeated_variables_and_keeps_whitespace():
    template = "Build {{ project }} with {{language}}; then review {{project}}."

    assert render_template(template, {"project": "ContextVault", "language": "Python"}) == (
        "Build ContextVault with Python; then review ContextVault."
    )


def test_render_requires_all_variables_and_reports_missing_names():
    with pytest.raises(MissingTemplateVariablesError) as error:
        render_template("{{first}} and {{second}} and {{first}}", {"first": "value"})

    assert error.value.missing_variables == ["second"]
    assert "second" in str(error.value)


def test_replacement_text_is_literal_and_not_recursively_expanded():
    assert render_template("Value: {{value}}", {"value": "{{other}}\\1"}) == (
        "Value: {{other}}\\1"
    )


def test_render_leaves_invalid_placeholder_syntax_untouched():
    assert render_template("Keep {{not-valid!}} as written", {}) == (
        "Keep {{not-valid!}} as written"
    )