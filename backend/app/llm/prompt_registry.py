from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class PromptTemplate(BaseModel):
    """Versioned prompt loaded from YAML."""

    name: str
    version: str
    description: str = ""
    system: str
    user_template: str
    few_shot_examples: list[dict[str, Any]] = Field(default_factory=list)


def wrap_untrusted_text(text: str) -> str:
    """Wrap OCR/document text in explicit delimiters to mitigate prompt injection."""
    sanitized = text.replace("</UNTRUSTED_DOCUMENT_TEXT>", "[/UNTRUSTED_DOCUMENT_TEXT]")
    return f"<UNTRUSTED_DOCUMENT_TEXT>\n{sanitized}\n</UNTRUSTED_DOCUMENT_TEXT>"


def load_prompt(name: str, version: str = "v1") -> PromptTemplate:
    """Load a versioned prompt YAML file from backend/app/llm/prompts/."""
    prompt_path = PROMPTS_DIR / f"{name}_{version}.yaml"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
    data = yaml.safe_load(prompt_path.read_text(encoding="utf-8"))
    return PromptTemplate.model_validate(data)
