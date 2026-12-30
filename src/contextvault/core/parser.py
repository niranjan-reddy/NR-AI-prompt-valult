"""Placeholder detection and safe prompt-template rendering."""

import re
from collections.abc import Mapping

_VARIABLE_PATTERN = re.compile(r"{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}")


class MissingTemplateVariablesError(ValueError):
    """Raised when rendering is missing one or more required template values."""

    def __init__(self, missing_variables: list[str]) -> None:
        self.missing_variables = missing_variables
        super().__init__(
            "Missing values for template variables: " + ", ".join(missing_variables)
        )


def extract_variables(template: str) -> list[str]:
    """Return unique valid variable names in first-occurrence order."""
    return list(dict.fromkeys(_VARIABLE_PATTERN.findall(template)))


def render_template(template: str, values: Mapping[str, object]) -> str:
    """Replace each valid placeholder once; replacement text is kept literal."""
    variables = extract_variables(template)
    missing = [name for name in variables if name not in values]
    if missing:
        raise MissingTemplateVariablesError(missing)
    return _VARIABLE_PATTERN.sub(lambda match: str(values[match.group(1)]), template)