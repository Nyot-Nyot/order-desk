"""Structured output parsing and bounded schema retry utilities (TDD Section 8.7)."""

import json
import re
from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from shared.exceptions.errors import ExternalServiceError

_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


class SchemaParseError(Exception):
    """Internal error raised when model output fails JSON or Pydantic validation."""


def extract_json_text(raw_text: str) -> str:
    """Strip optional markdown code fences and isolate JSON object text."""
    stripped = raw_text.strip()
    fence_match = _FENCE_RE.match(stripped)
    if fence_match:
        return fence_match.group(1).strip()

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


def parse_and_validate_json[T: BaseModel](raw_text: str, schema: type[T]) -> T:
    """Parse raw model output into JSON and validate against a Pydantic schema."""
    cleaned = extract_json_text(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise SchemaParseError(f"Invalid JSON: {exc}") from exc

    try:
        return schema.model_validate(parsed)
    except ValidationError as exc:
        raise SchemaParseError(f"Schema validation error: {exc}") from exc


def run_with_schema_retry[T: BaseModel](
    invoke_fn: Callable[[str | None], str],
    schema: type[T],
    *,
    max_retries: int = 2,
) -> T:
    """Call model and retry with validation feedback up to max_retries times."""
    feedback: str | None = None
    last_error = "Unknown validation error"
    for _attempt in range(max_retries + 1):
        raw_output = invoke_fn(feedback)
        try:
            return parse_and_validate_json(raw_output, schema)
        except SchemaParseError as exc:
            last_error = str(exc)
            feedback = (
                f"Your previous output failed validation ({last_error}). "
                "Return ONLY valid JSON matching the requested schema."
            )

    raise ExternalServiceError(
        code="AI_SCHEMA_VALIDATION_FAILED",
        message=f"AI output failed schema validation after retries: {last_error}",
        status_code=502,
    )
