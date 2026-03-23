"""LLM response cleaning and JSON parsing.

Handles markdown fences, JSON comments, trailing commas, and
truncation repair common in large LLM outputs.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Union


def clean_response(raw: str) -> str:
    """Strip markdown fences, comments and trailing commas from *raw*.

    If the response appears truncated (no closing ``]`` or ``}``), an
    attempt is made to close it so that ``json.loads`` can succeed.
    """
    cleaned = raw.strip()

    # Remove markdown code fences
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    # Remove single-line JSON comments  (// ...)
    cleaned = re.sub(r"//.*?(?=\n|$)", "", cleaned)

    # Remove multi-line comments  (/* ... */)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)

    # Remove trailing commas before } or ]
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)

    # Attempt to close truncated JSON
    stripped_end = cleaned.rstrip()
    if stripped_end and stripped_end[-1] not in ("]", "}"):
        print("Attempting to fix truncated JSON...")
        last_brace = cleaned.rfind("}")
        if last_brace != -1:
            cleaned = cleaned[: last_brace + 1]
            # Determine whether the top-level structure was an array
            if cleaned.lstrip().startswith("["):
                cleaned += "\n]"
            print("  Closed truncated JSON.")

    return cleaned


def parse_json_response(raw: str) -> Union[Dict[str, Any], List[Any]]:
    """Clean and parse the raw LLM response into a Python object.

    Returns either a ``dict`` (compact matrix format) or a ``list``
    (expanded row-per-visit format), depending on the prompt used.
    """
    cleaned = clean_response(raw)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Dump context for debugging and re-raise
        print(f"JSON parsing failed: {exc}")
        print(
            f"Error at line {exc.lineno}, col {exc.colno}, pos {exc.pos}"
        )
        if exc.pos:
            start = max(0, exc.pos - 200)
            end = min(len(cleaned), exc.pos + 200)
            print(f"Context:\n{cleaned[start:end]}")
        raise

    _describe_parsed(data)
    return data


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------


def _describe_parsed(data: Any) -> None:
    """Print a short summary of the parsed JSON structure."""
    if isinstance(data, dict):
        print(
            f"JSON parsed successfully — dict with keys: "
            f"{list(data.keys())}"
        )
    elif isinstance(data, list):
        print(
            f"JSON parsed successfully — list with {len(data)} records"
        )
    else:
        print(f"JSON parsed successfully — type: {type(data).__name__}")
