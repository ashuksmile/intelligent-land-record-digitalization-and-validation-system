from __future__ import annotations

from datetime import date
from typing import Any, cast

from app.graph.state import LandGraphState
from app.schemas.land_record import Issue, LandRecord
from app.tools.legal_rag import legal_rag_search
from app.tools.rule_engine import run_deterministic_rules


class ValidationAgent:
    """Agent 4: Run deterministic rules R01-R09, cross-doc checks, and legal RAG (R10)."""

    def __init__(self, reference_date: date | None = None) -> None:
        self.reference_date = reference_date

    def validate(
        self,
        record: LandRecord,
        related_records: list[LandRecord] | None = None,
        conflicting_claims: list[dict[str, Any]] | None = None,
    ) -> list[Issue]:
        """Run deterministic rule engine and attach legal RAG compliance citations (R10)."""
        issues = run_deterministic_rules(
            record=record,
            related_records=related_records,
            conflicting_claims=conflicting_claims,
            reference_date=self.reference_date,
        )

        # R10: Legal compliance retrieval with citation for every detected transfer/title issue
        # plus baseline procedure citation for sale_deed / mutation transfers.
        query_terms = [record.doc_type.replace("_", " ")]
        for iss in issues:
            query_terms.append(iss.type.replace("_", " "))
        passages = legal_rag_search(" ".join(query_terms), top_k=2)

        top_citation = (
            f"{passages[0].source} :: {passages[0].heading} ({passages[0].chunk_id})"
            if passages
            else None
        )
        for iss in issues:
            if iss.source_citation is None and top_citation is not None:
                iss.source_citation = top_citation

        if not issues and record.doc_type in ("mutation", "sale_deed") and passages:
            issues.append(
                Issue(
                    id="R10-001",
                    type="legal_compliance_verified",
                    severity="low",
                    field="doc_type",
                    rule_id="R10",
                    source_citation=top_citation,
                    explanation=(
                        f"Transfer procedure checked against retrieved guidance: "
                        f"{passages[0].text[:180]}..."
                    ),
                    suggested_action="No action required; compliance passage attached.",
                )
            )
        elif issues and passages and not any(i.rule_id == "R10" for i in issues):
            issues.append(
                Issue(
                    id="R10-001",
                    type="legal_compliance_warning",
                    severity="medium",
                    field=issues[0].field,
                    bbox=issues[0].bbox,
                    rule_id="R10",
                    source_citation=top_citation,
                    explanation=(
                        f"Potential legal compliance risk ({issues[0].type}): "
                        f"{passages[0].text[:180]}"
                    ),
                    suggested_action="Review flagged compliance passage before approval.",
                )
            )

        return cast(list[Issue], issues)

    def run(
        self,
        state: LandGraphState,
        related_records: list[LandRecord] | None = None,
        conflicting_claims: list[dict[str, Any]] | None = None,
    ) -> LandGraphState:
        """Execute Validation node on canonical_record (or raw_record)."""
        record = state.get("canonical_record") or state.get("raw_record")
        if record is None:
            raise ValueError("ValidationAgent requires canonical_record or raw_record.")

        issues = self.validate(
            record=record,
            related_records=related_records,
            conflicting_claims=conflicting_claims,
        )

        updated: dict[str, Any] = dict(state)
        updated["issues"] = issues

        # Set targeted re-extraction hint if a high-severity extraction-recoverable issue exists
        high_issues = [
            iss
            for iss in issues
            if iss.severity == "high" and iss.field in ("total_area", "owners", "seller")
        ]
        if high_issues:
            first = high_issues[0]
            updated["extraction_hint"] = f"Re-read {first.field}: {first.explanation}"
            updated["hint_bbox_field"] = first.field
        else:
            updated["extraction_hint"] = None
            updated["hint_bbox_field"] = None

        return cast(LandGraphState, updated)
