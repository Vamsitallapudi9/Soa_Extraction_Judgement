"""Prompt template loading and assembly."""

from pathlib import Path


def load_prompt(prompt_path: str) -> str:
    """Read a prompt template file and return its contents.

    Args:
        prompt_path: Filesystem path to the ``.md`` prompt template.

    Returns:
        The prompt text as a string.
    """
    path = Path(prompt_path)
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")

    text = path.read_text(encoding="utf-8")
    print(f"Prompt loaded ({len(text)} characters)")
    return text


def build_full_prompt(system_prompt: str, input_markdown: str) -> str:
    """Combine the system prompt with the input markdown.

    Args:
        system_prompt:  The extraction instruction template.
        input_markdown: The raw markdown extracted from the PDF.

    Returns:
        A single string ready to send to the LLM.
    """
    full_prompt = (
        f"{system_prompt}\n\n"
        f"---\n\n"
        f"# INPUT PROTOCOL MARKDOWN\n\n"
        f"{input_markdown}\n"
    )
    print(
        f"Full prompt prepared ({len(full_prompt)} characters)  "
        f"[system={len(system_prompt)}, input={len(input_markdown)}]"
    )
    return full_prompt
