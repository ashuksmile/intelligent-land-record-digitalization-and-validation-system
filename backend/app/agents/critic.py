from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel, Field

from app.graph.state import LandGraphState
from app.llm.client import LLMClient
from app.llm.prompt_registry import load_prompt
from app.schemas.land_record import CriticVerdict, LandRecord
from app.schemas.land_record import Field as RecordField
from app.tools.image_ops import image_region_crop


class CriticBatchOutput(BaseModel):
    """Structured response from Critic VLM."""

    verdicts: list[CriticVerdict] = Field(default_factory=list)


class CriticAgent:
    """Agent 5: Independent Critic VLM verifying risky/low-confidence fields and calibrating."""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        risky_confidence_threshold: float = 0.85,
    ) -> None:
        self.llm_client = llm_client
        self.risky_confidence_threshold = risky_confidence_threshold

    def _collect_risky_fields(self, state: LandGraphState) -> list[dict[str, Any]]:
        record: LandRecord | None = state.get("canonical_record") or state.get("raw_record")
        if record is None:
            return []

        issue_fields = {iss.field for iss in state.get("issues", [])}
        risky: list[dict[str, Any]] = []
        for fname in (
            "khasra_no",
            "khewat_no",
            "total_area",
            "area_unit",
            "mutation_date",
            "deed_date",
            "seller",
            "buyer",
        ):
            fld: RecordField[Any] = getattr(record, fname)
            if fname in issue_fields or (
                fld.value is not None and fld.confidence < self.risky_confidence_threshold
            ):
                risky.append(
                    {
                        "field": fname,
                        "value": str(fld.value) if fld.value is not None else None,
                        "confidence": fld.confidence,
                        "bbox": fld.bbox.model_dump() if fld.bbox else None,
                    }
                )
        if "owners" in issue_fields and record.owners:
            risky.append(
                {
                    "field": "owners",
                    "value": [
                        (
                            f"{o.name_en.value or o.name_raw.value} "
                            f"({o.share_num.value}/{o.share_den.value})"
                        )
                        for o in record.owners
                    ],
                    "confidence": min(
                        (o.share_num.confidence for o in record.owners),
                        default=0.8,
                    ),
                    "bbox": None,
                }
            )
        return risky

    @staticmethod
    def calibrate_confidence(
        base_confidence: float,
        verdicts: list[CriticVerdict],
        num_high_issues: int,
        num_medium_issues: int,
    ) -> float:
        """Compute calibrated document confidence combining extraction, critic, and issues."""
        score = base_confidence
        for v in verdicts:
            if v.verdict == "disputed":
                score -= 0.25
            elif v.verdict == "uncertain":
                score -= 0.10
            elif v.verdict == "confirmed":
                score += 0.02
        score -= 0.18 * num_high_issues
        score -= 0.06 * num_medium_issues
        return round(max(0.0, min(1.0, score)), 4)

    def run(self, state: LandGraphState) -> LandGraphState:
        """Execute Critic node and update critic_verdicts + calibrated doc_confidence."""
        risky = self._collect_risky_fields(state)
        issues = state.get("issues", [])
        verdicts: list[CriticVerdict] = []

        if risky and self.llm_client is not None:
            pages = state.get("pages", [])
            image_path: Path | None = Path(pages[0].image_path) if pages else None
            record = state.get("canonical_record") or state.get("raw_record")
            if image_path is not None and record is not None:
                first_fld = getattr(record, risky[0]["field"], None)
                if isinstance(first_fld, RecordField) and first_fld.bbox is not None:
                    image_path = image_region_crop(image_path, first_fld.bbox)

            prompt = load_prompt("critic", "v1")
            user_prompt = prompt.user_template.format(
                risky_fields_json=json.dumps(risky, indent=2),
                issues_json=json.dumps([i.model_dump(mode="json") for i in issues], indent=2),
            )
            batch = self.llm_client.complete_structured(
                role="critic",
                system_prompt=prompt.system,
                user_prompt=user_prompt,
                response_model=CriticBatchOutput,
                image_path=image_path,
            )
            verdicts = batch.verdicts
        elif risky:
            # Deterministic offline critic fallback when no LLM client is attached
            for item in risky:
                verdicts.append(
                    CriticVerdict(
                        field=item["field"],
                        verdict="uncertain",
                        proposed_value=None,
                        confidence=float(item["confidence"]),
                        reason="Flagged for human verification due to issue or low confidence.",
                    )
                )

        base_conf = float(state.get("doc_confidence", 0.85))
        high_cnt = sum(1 for i in issues if i.severity == "high")
        med_cnt = sum(1 for i in issues if i.severity == "medium")
        calibrated = self.calibrate_confidence(base_conf, verdicts, high_cnt, med_cnt)

        updated: dict[str, Any] = dict(state)
        updated["critic_verdicts"] = verdicts
        updated["doc_confidence"] = calibrated
        return cast(LandGraphState, updated)
