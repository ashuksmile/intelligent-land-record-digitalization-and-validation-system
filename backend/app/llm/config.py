from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


class RoleConfig(BaseModel):
    """Configuration for a single model role."""

    provider: str
    model: str
    temperature: float = 0.0
    max_tokens: int = 4096
    base_url: str | None = None


class RoutingConfig(BaseModel):
    """Thresholds and retry caps for orchestrator routing."""

    auto_accept_threshold: float = 0.90
    reject_threshold: float = 0.50
    max_extraction_retries: int = 2


class ModelsConfig(BaseModel):
    """Parsed role-based LLM/VLM configuration from config/models.yaml."""

    roles: dict[str, RoleConfig]
    fallbacks: dict[str, list[str]] = Field(default_factory=dict)
    routing: RoutingConfig = Field(default_factory=RoutingConfig)


def _expand_env_vars(raw: Any, defaults: dict[str, str] | None = None) -> Any:
    if isinstance(raw, str):

        def _replace(match: re.Match[str]) -> str:
            var_name = match.group(1)
            if var_name in os.environ and os.environ[var_name]:
                return os.environ[var_name]
            if defaults and var_name in defaults:
                return defaults[var_name]
            return ""

        return _ENV_PATTERN.sub(_replace, raw)
    if isinstance(raw, dict):
        return {k: _expand_env_vars(v, defaults) for k, v in raw.items()}
    if isinstance(raw, list):
        return [_expand_env_vars(v, defaults) for v in raw]
    return raw


DEFAULT_ENV_FALLBACKS: dict[str, str] = {
    "EXTRACTOR_MODEL": "gemini/gemini-3.5-flash-lite",
    "VALIDATOR_MODEL": "gemini/gemini-3.5-flash-lite",
    "CRITIC_MODEL": "groq/openai/gpt-oss-120b",
    "ROUTER_MODEL": "gemini/gemini-3.5-flash-lite",
    "LOCAL_VLM_URL": "http://localhost:11434/v1",
    "AUTO_ACCEPT_THRESHOLD": "0.90",
    "REJECT_THRESHOLD": "0.50",
}


def load_models_config(path: Path | None = None) -> ModelsConfig:
    """Load and validate role-based model configuration."""
    config_path = path or Path(__file__).resolve().parents[3] / "config" / "models.yaml"
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    expanded = _expand_env_vars(data, DEFAULT_ENV_FALLBACKS)
    return ModelsConfig.model_validate(expanded)
