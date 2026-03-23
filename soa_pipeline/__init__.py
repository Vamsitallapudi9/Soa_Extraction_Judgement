"""
SoA Extraction Pipeline
=======================

A modular pipeline for extracting Schedule-of-Activities (SoA) data
from clinical protocol PDFs using AI models (Gemini, Claude, or OpenAI).

Modules:
    config          - Pipeline configuration dataclass.
    pdf_extractor   - PDF-to-markdown extraction.
    llm_client      - LLM client initialisation and API calls.
    prompt_builder  - Prompt loading and assembly.
    response_parser - Raw LLM response cleaning and JSON parsing.
    matrix_expander - Matrix JSON to long-format DataFrame expansion.
"""

from soa_pipeline.config import PipelineConfig
from soa_pipeline.pdf_extractor import PDFExtractor
from soa_pipeline.llm_client import initialise_llm_client, call_llm
from soa_pipeline.prompt_builder import load_prompt, build_full_prompt
from soa_pipeline.response_parser import clean_response, parse_json_response
from soa_pipeline.matrix_expander import (
    build_visits_df,
    build_assessments_df,
    build_matrix_df,
    expand_matrix_to_long,
)

__all__ = [
    "PipelineConfig",
    "PDFExtractor",
    "initialise_llm_client",
    "call_llm",
    "load_prompt",
    "build_full_prompt",
    "clean_response",
    "parse_json_response",
    "build_visits_df",
    "build_assessments_df",
    "build_matrix_df",
    "expand_matrix_to_long",
]
