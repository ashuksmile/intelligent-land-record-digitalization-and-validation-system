from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import FewShotExampleRow


class LearningAgent:
    """Agent 7: Convert reviewer corrections into persistent few-shot examples and tags."""

    def record_corrections(
        self,
        db: Session,
        doc_type: str,
        corrections: dict[str, Any],
        failure_tag: str = "reviewer_correction",
    ) -> list[FewShotExampleRow]:
        """Store each corrected field as a reusable few-shot example."""
        created: list[FewShotExampleRow] = []
        for field_name, corrected_val in corrections.items():
            row = FewShotExampleRow(
                id=str(uuid.uuid4()),
                doc_type=doc_type,
                field_name=str(field_name),
                corrected_value=str(corrected_val),
                failure_tag=failure_tag,
                example_json=json.dumps(
                    {
                        "doc_type": doc_type,
                        "field": field_name,
                        "corrected_value": corrected_val,
                        "failure_tag": failure_tag,
                    }
                ),
            )
            db.add(row)
            created.append(row)
        db.commit()
        return created

    def get_few_shot_hints(
        self,
        db: Session,
        doc_type: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve recent learned correction examples for prompt injection."""
        rows = (
            db.query(FewShotExampleRow)
            .filter(FewShotExampleRow.doc_type == doc_type)
            .order_by(FewShotExampleRow.created_at.desc())
            .limit(limit)
            .all()
        )
        return [json.loads(r.example_json) for r in rows]
