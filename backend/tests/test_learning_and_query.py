from __future__ import annotations

from pathlib import Path

from app.agents.learning import LearningAgent
from app.agents.query import QueryAgent
from app.db.models import DocumentRecordRow, JobRow
from app.db.session import init_db


def test_learning_and_query_agents(tmp_path: Path) -> None:
    """Verify LearningAgent persists few-shot corrections and QueryAgent cites records."""
    session_factory = init_db(f"sqlite:///{tmp_path / 'lq.db'}")
    with session_factory() as db:
        learner = LearningAgent()
        learner.record_corrections(
            db,
            doc_type="jamabandi",
            corrections={"total_area": "12.5"},
            failure_tag="overwritten_digits",
        )
        hints = learner.get_few_shot_hints(db, doc_type="jamabandi")
        assert len(hints) == 1
        assert hints[0]["field"] == "total_area"

        db.add(JobRow(id="j1", status="completed", route="auto_accept"))
        db.add(
            DocumentRecordRow(
                id="rec-123",
                job_id="j1",
                doc_type="jamabandi",
                khasra_no="64/8",
                khewat_no="418",
                record_json=(
                    '{"village": {"value": "Rampura"}, "total_area": {"value": 12.5}, '
                    '"area_unit": {"value": "kanal"}, "owners": []}'
                ),
            )
        )
        db.commit()

        ans = QueryAgent().answer_question(db, "Show area for khasra 64/8 Rampura")
        assert "rec-123" in ans["record_citations"]
        assert len(ans["legal_citations"]) >= 1
