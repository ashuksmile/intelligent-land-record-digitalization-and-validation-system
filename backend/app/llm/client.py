from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

import litellm
from pydantic import BaseModel, ValidationError

from app.llm.config import ModelsConfig, RoleConfig, load_models_config

SchemaT = TypeVar("SchemaT", bound=BaseModel)

TransportCallable = Callable[[RoleConfig, list[dict[str, Any]]], str]


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _encode_image_data_url(image_path: Path) -> str:
    suffix = image_path.suffix.lower().lstrip(".") or "png"
    mime = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _default_litellm_transport(role_cfg: RoleConfig, messages: list[dict[str, Any]]) -> str:
    kwargs: dict[str, Any] = {
        "model": role_cfg.model,
        "messages": messages,
        "temperature": role_cfg.temperature,
        "max_tokens": role_cfg.max_tokens,
    }
    if role_cfg.base_url:
        kwargs["api_base"] = role_cfg.base_url
    response = litellm.completion(**kwargs)
    content = response.choices[0].message.content
    if not isinstance(content, str):
        raise ValueError("LLM response content was empty or non-string.")
    return content


class LLMClient:
    """Single gateway for all LLM/VLM calls with role routing and JSON schema retries."""

    def __init__(
        self,
        config: ModelsConfig | None = None,
        transport: TransportCallable | None = None,
    ) -> None:
        self.config = config or load_models_config()
        self._transport = transport or _default_litellm_transport

    def _build_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        image_path: Path | None = None,
    ) -> list[dict[str, Any]]:
        if image_path is None:
            user_content: Any = user_prompt
        else:
            user_content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": _encode_image_data_url(image_path)}},
            ]
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

    def complete_structured(
        self,
        role: str,
        system_prompt: str,
        user_prompt: str,
        response_model: type[SchemaT],
        image_path: Path | None = None,
        max_retries: int = 2,
    ) -> SchemaT:
        """Invoke role model (with configured fallback) and parse/retry Pydantic JSON."""
        if role not in self.config.roles:
            raise KeyError(f"Unknown model role: {role}")

        candidate_roles = [role, *self.config.fallbacks.get(role, [])]
        last_error: Exception | None = None

        for candidate_role in candidate_roles:
            role_cfg = self.config.roles[candidate_role]
            messages = self._build_messages(system_prompt, user_prompt, image_path=image_path)

            for _attempt in range(max_retries + 1):
                try:
                    raw_output = self._transport(role_cfg, messages)
                    json_payload = _strip_code_fences(raw_output)
                    return response_model.model_validate_json(json_payload)
                except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                    last_error = exc
                    messages = [
                        *messages,
                        {
                            "role": "user",
                            "content": (
                                "Previous JSON failed schema validation with error:\n"
                                f"{exc}\n"
                                "Return ONLY valid JSON matching the schema."
                            ),
                        },
                    ]
                except Exception as exc:
                    last_error = exc
                    break

        raise RuntimeError(
            f"All attempts failed for role '{role}' (candidates={candidate_roles}): {last_error}"
        )
