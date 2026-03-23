"""Pipeline configuration."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PipelineConfig:
    """Central configuration for the SoA extraction pipeline.

    Attributes:
        project_id:          Google Cloud project ID (Gemini / Claude).
        location:            GCP region (e.g. ``"global"``).
        model_choice:        One of ``"gemini"``, ``"claude"``, or ``"openai"``.
        gemini_model:        Gemini model name.
        claude_model:        Claude model name.
        openai_environment:  Azure OpenAI environment label.
        openai_model:        OpenAI model name.
        openai_model_version: Optional OpenAI model version.
        prompt_file:         Path to the prompt template ``.md`` file.
        input_md_file:       Path to the input markdown file.
        output_dir:          Root output directory for all artefacts.
        gemini_max_tokens:   Max output tokens for Gemini calls.
        claude_max_tokens:   Max output tokens for Claude calls.
        openai_max_tokens:   Max output tokens for OpenAI calls.
        temperature:         Sampling temperature (0.0 = deterministic).
    """

    # GCP / Project
    project_id: str = "prj-studycentral-b06ec571-dev"
    location: str = "global"

    # Model selection
    model_choice: str = "gemini"

    # Model identifiers
    gemini_model: str = "gemini-3-pro-preview"
    claude_model: str = "claude-sonnet-4-5@20250929"
    openai_environment: str = "nonprod"
    openai_model: str = "gpt-4.1"
    openai_model_version: Optional[str] = None

    # File paths
    prompt_file: str = ""
    input_md_file: str = ""
    output_dir: str = "outputs"

    # Token limits
    gemini_max_tokens: int = 60_000
    claude_max_tokens: int = 60_000
    openai_max_tokens: int = 32_768

    # Generation parameters
    temperature: float = 0.0

    def __post_init__(self) -> None:
        allowed = {"gemini", "claude", "openai"}
        if self.model_choice not in allowed:
            raise ValueError(
                f"Invalid model_choice '{self.model_choice}'. "
                f"Must be one of {allowed}."
            )
