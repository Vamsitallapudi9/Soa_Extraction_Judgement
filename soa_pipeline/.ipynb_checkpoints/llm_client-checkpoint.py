"""LLM client initialisation and API call wrappers.

Supports Gemini (Vertex AI), Claude (Anthropic Vertex), and OpenAI
(Azure) backends.  The public helpers accept a ``PipelineConfig`` so
the notebook layer stays thin.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from soa_pipeline.config import PipelineConfig


def initialise_llm_client(
    cfg: PipelineConfig,
) -> Dict[str, Any]:
    """Create and return the appropriate LLM client(s).

    Returns a dict with keys ``gemini_client``, ``claude_client``,
    ``openai_client``, and ``openai_deployment`` — only the relevant
    ones are non-``None``.
    """
    clients: Dict[str, Any] = {
        "gemini_client": None,
        "claude_client": None,
        "openai_client": None,
        "openai_deployment": None,
    }

    if cfg.model_choice == "gemini":
        from google import genai

        clients["gemini_client"] = genai.Client(
            vertexai=True,
            project=cfg.project_id,
            location=cfg.location,
        )
        print(f"Gemini client initialised (model: {cfg.gemini_model})")

    elif cfg.model_choice == "claude":
        from anthropic import AnthropicVertex

        clients["claude_client"] = AnthropicVertex(
            region=cfg.location,
            project_id=cfg.project_id,
        )
        print(f"Claude client initialised (model: {cfg.claude_model})")

    elif cfg.model_choice == "openai":
        # Assumes openai_utils / config modules are importable.
        from openai_utils import get_azure_client, get_endpoint_details  # type: ignore[import-untyped]

        endpoint = get_endpoint_details(
            environment=cfg.openai_environment,
            model_name=cfg.openai_model,
            model_version=cfg.openai_model_version,
        )
        if endpoint is None:
            raise ValueError(
                f"Could not find OpenAI endpoint for: "
                f"environment={cfg.openai_environment}, "
                f"model={cfg.openai_model}, "
                f"version={cfg.openai_model_version}"
            )
        client, deployment = get_azure_client(endpoint)
        clients["openai_client"] = client
        clients["openai_deployment"] = deployment
        print(
            f"OpenAI client initialised "
            f"(deployment: {deployment}, endpoint: {endpoint['endpoint']})"
        )

    return clients


# ------------------------------------------------------------------
# Unified call helper
# ------------------------------------------------------------------


def call_llm(
    cfg: PipelineConfig,
    clients: Dict[str, Any],
    prompt: str,
) -> str:
    """Send *prompt* to the configured LLM and return the raw text response."""
    model_choice = cfg.model_choice

    if model_choice == "gemini":
        return _call_gemini(cfg, clients["gemini_client"], prompt)
    if model_choice == "claude":
        return _call_claude(cfg, clients["claude_client"], prompt)
    if model_choice == "openai":
        return _call_openai(
            cfg,
            clients["openai_client"],
            clients["openai_deployment"],
            prompt,
        )
    raise ValueError(f"Unsupported model_choice: {model_choice}")


# ------------------------------------------------------------------
# Backend-specific helpers
# ------------------------------------------------------------------


def _call_gemini(cfg: PipelineConfig, client: Any, prompt: str) -> str:
    from google.genai import types

    config = types.GenerateContentConfig(
        max_output_tokens=cfg.gemini_max_tokens,
        temperature=cfg.temperature,
    )

    print(f"Sending request to Gemini ({cfg.gemini_model})...")
    response = client.models.generate_content(
        model=cfg.gemini_model,
        contents=prompt,
        config=config,
    )

    # Truncation check
    if hasattr(response, "candidates") and response.candidates:
        finish_reason = response.candidates[0].finish_reason
        print(f"Finish reason: {finish_reason}")
        if str(finish_reason) == "MAX_TOKENS":
            print(
                "WARNING: Response was truncated due to max token limit! "
                "Consider switching to Claude for larger outputs."
            )

    raw = response.text
    print(f"Response received ({len(raw)} characters)")
    return raw


def _call_claude(cfg: PipelineConfig, client: Any, prompt: str) -> str:
    print(f"Sending request to Claude ({cfg.claude_model})...")

    raw = ""
    with client.messages.stream(
        max_tokens=cfg.claude_max_tokens,
        messages=[{"role": "user", "content": prompt}],
        model=cfg.claude_model,
    ) as stream:
        for text in stream.text_stream:
            raw += text
            print(".", end="", flush=True)
    print()

    print(f"Response received ({len(raw)} characters)")
    return raw


def _call_openai(
    cfg: PipelineConfig,
    client: Any,
    deployment: str,
    prompt: str,
) -> str:
    print(f"Sending request to OpenAI ({deployment})...")

    response = client.chat.completions.create(
        model=deployment,
        messages=[{"role": "user", "content": prompt}],
        temperature=cfg.temperature,
        max_tokens=cfg.openai_max_tokens,
    )

    raw = response.choices[0].message.content
    finish_reason = response.choices[0].finish_reason
    print(f"Finish reason: {finish_reason}")
    if finish_reason == "length":
        print(
            "WARNING: Response was truncated due to max token limit! "
            "Consider switching to Claude (200K tokens) for larger outputs."
        )

    print(f"Response received ({len(raw)} characters)")
    return raw
