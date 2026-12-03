from __future__ import annotations

from typing import Any, cast

from app.graph.state import LandGraphState


class ReviewAgent:
    """Agent 6: Package flagged records and evidence bounding boxes for HITL workbench."""

    def build_review_package(self, state: LandGraphState) -> dict[str, Any]:
        """Create a structured review task summary with highlighted fields and evidence."""
        record = state.get("canonical_record") or state.get("raw_record")
        issues = state.get("issues", [])
        verdicts = state.get("critic_verdicts", [])
        pages = state.get("pages", [])

        flagged_fields = sorted(
            {iss.field for iss in issues}
            | {v.field for v in verdicts if v.verdict in ("disputed", "uncertain")}
        )
        return {
            "job_id": state.get("job_id", ""),
            "doc_type": state.get("doc_type", "jamabandi"),
            "doc_confidence": state.get("doc_confidence", 0.0),
            "flagged_fields": flagged_fields,
            "num_issues": len(issues),
            "issues": [i.model_dump(mode="json") for i in issues],
            "critic_verdicts": [v.model_dump(mode="json") for v in verdicts],
            "pages": [p.model_dump(mode="json") for p in pages],
            "record": record.model_dump(mode="json") if record else None,
        }

    def run(self, state: LandGraphState) -> LandGraphState:
        """Execute Review node and record route as human_review."""
        updated: dict[str, Any] = dict(state)
        updated["route"] = "human_review"
        return cast(LandGraphState, updated)
