from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import DocumentRecordRow
from app.tools.legal_rag import legal_rag_search


class QueryAgent:
    """Agent 8: Natural-language Q&A over digitized records and legal KB with citations."""

    def answer_question(
        self,
        db: Session,
        question: str,
        top_k: int = 3,
    ) -> dict[str, Any]:
        """Search persisted records and legal KB to produce a cited response."""
        q_lower = question.lower()
        all_records = (
            db.query(DocumentRecordRow)
            .order_by(DocumentRecordRow.created_at.desc())
            .limit(50)
            .all()
        )

        matched_records: list[dict[str, Any]] = []
        for row in all_records:
            rec_data = json.loads(row.record_json)
            hay = json.dumps(rec_data).lower()
            tokens = [t for t in q_lower.split() if len(t) > 2]
            score = sum(1 for tok in tokens if tok in hay)
            if score > 0 or (row.khasra_no and row.khasra_no.lower() in q_lower):
                matched_records.append(
                    {
                        "record_id": row.id,
                        "doc_type": row.doc_type,
                        "khasra_no": row.khasra_no,
                        "khewat_no": row.khewat_no,
                        "score": score,
                        "summary": {
                            "village": rec_data.get("village", {}).get("value"),
                            "total_area": rec_data.get("total_area", {}).get("value"),
                            "area_unit": rec_data.get("area_unit", {}).get("value"),
                            "owners": [
                                o.get("name_en", {}).get("value")
                                or o.get("name_raw", {}).get("value")
                                for o in rec_data.get("owners", [])
                            ],
                        },
                    }
                )

        matched_records.sort(key=lambda r: int(r["score"]), reverse=True)
        top_records = matched_records[:top_k]
        legal_passages = legal_rag_search(question, top_k=2)

        parts: list[str] = []
        if top_records:
            rec_lines = [
                f"- Record `{r['record_id']}` ({r['doc_type']}, khasra={r['khasra_no']}): "
                f"owners={r['summary']['owners']}, area={r['summary']['total_area']} "
                f"{r['summary']['area_unit']}"
                for r in top_records
            ]
            parts.append("Matching digitized records:\n" + "\n".join(rec_lines))
        else:
            parts.append("No matching digitized land records were found in the local store.")

        if legal_passages:
            parts.append(
                f"Legal reference ({legal_passages[0].source}): {legal_passages[0].text[:220]}"
            )

        return {
            "question": question,
            "answer": "\n\n".join(parts),
            "record_citations": [r["record_id"] for r in top_records],
            "legal_citations": [
                {
                    "chunk_id": p.chunk_id,
                    "source": p.source,
                    "heading": p.heading,
                    "score": p.score,
                }
                for p in legal_passages
            ],
            "disclaimer": "Decision support only — not legal advice.",
        }
