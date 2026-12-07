from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.agents.critic import CriticAgent
from app.agents.extraction import ExtractionAgent
from app.agents.ingestion import IngestionAgent
from app.agents.normalization import NormalizationAgent
from app.agents.review import ReviewAgent
from app.agents.validation import ValidationAgent
from app.core.config import get_settings
from app.db.models import AuditLogRow, DocumentRecordRow, JobRow, ReviewTaskRow
from app.graph.state import LandGraphState
from app.llm.client import LLMClient
from app.llm.config import RoleConfig
from app.schemas.land_record import LandRecord
from evals.baselines.ocr_regex import extract_with_regex


def _append_audit(
    db: Session,
    actor_id: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLogRow(
            id=str(uuid.uuid4()),
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=json.dumps(details or {}),
        )
    )


def _offline_demo_transport(image_path: Path) -> LLMClient:
    """Create a deterministic offline transport using local OCR+regex when API keys are unset."""

    def _transport(role_cfg: RoleConfig, messages: list[dict[str, Any]]) -> str:
        sys_msg = str(messages[0]["content"])
        parsed = extract_with_regex(image_path)["fields"]
        doc_type = parsed.get("doc_type") or "jamabandi"

        if "DocTypePrediction" in sys_msg:
            return json.dumps(
                {"doc_type": doc_type, "confidence": 0.90, "rationale": "Local OCR keyword match"}
            )
        if "Critic" in sys_msg:
            return json.dumps({"verdicts": []})

        def _f(val: Any, conf: float = 0.85, reason: str = "absent") -> dict[str, Any]:
            if val is None:
                return {"value": None, "confidence": 0.0, "null_reason": reason}
            return {"value": val, "raw_text": str(val), "confidence": conf}

        shares = parsed.get("shares") or [{"share_num": 1, "share_den": 1}]
        owners = [
            {
                "name_raw": _f("Synthetic Owner", 0.75),
                "name_en": _f("Synthetic Owner", 0.75),
                "father_or_spouse": _f("Synthetic Parent", 0.75),
                "share_num": _f(s["share_num"], 0.85),
                "share_den": _f(s["share_den"], 0.85),
            }
            for s in shares[:4]
        ]
        payload = {
            "doc_type": doc_type,
            "state": _f(parsed.get("state")),
            "district": _f(parsed.get("district")),
            "tehsil": _f(parsed.get("tehsil")),
            "village": _f(parsed.get("village")),
            "khasra_no": _f(parsed.get("khasra_no")),
            "khewat_no": _f(parsed.get("khewat_no")),
            "total_area": _f(parsed.get("total_area")),
            "area_unit": _f(parsed.get("area_unit")),
            "area_sqm": _f(0.0, 0.70),
            "owners": owners,
            "mutation_no": _f(parsed.get("mutation_no")),
            "mutation_date": _f(parsed.get("mutation_date")),
            "seller": _f(parsed.get("seller")),
            "buyer": _f(parsed.get("buyer")),
            "deed_date": _f(parsed.get("deed_date")),
        }
        return json.dumps(payload)

    return LLMClient(transport=_transport)


def process_document_job(
    db: Session,
    job_id: str,
    actor_id: str = "system",
    actor_role: str = "admin",
    llm_client: LLMClient | None = None,
) -> JobRow:
    """Execute the multi-agent pipeline for a job and persist results + audit log."""
    settings = get_settings()
    job = db.get(JobRow, job_id)
    if job is None:
        raise ValueError(f"Job '{job_id}' not found.")

    files: list[str] = json.loads(job.files_json)
    steps: list[dict[str, Any]] = json.loads(job.steps_json)

    def _record_step(agent_name: str, status_msg: str) -> None:
        steps.append(
            {
                "agent": agent_name,
                "status": status_msg,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
        job.current_agent = agent_name
        job.steps_json = json.dumps(steps)
        db.commit()

    try:
        job.status = "running"
        db.commit()

        has_live_keys = bool(os.environ.get("GEMINI_API_KEY"))
        has_critic_key = bool(os.environ.get("GROQ_API_KEY"))
        client = llm_client or (
            LLMClient() if has_live_keys else _offline_demo_transport(Path(files[0]))
        )

        work_dir = Path(settings.runtime_dir) / "work" / job_id
        state: LandGraphState = {
            "job_id": job_id,
            "files": files,
            "work_dir": str(work_dir),
            "retry_count": 0,
        }

        _record_step("ingestion", "completed")
        state = IngestionAgent(llm_client=client).run(state)

        _record_step("extraction", "completed")
        state = ExtractionAgent(llm_client=client).run(state)

        _record_step("normalization", "completed")
        state = NormalizationAgent().run(state)

        _record_step("validation", "completed")
        state = ValidationAgent().run(state)

        _record_step("critic", "completed")
        state = CriticAgent(
            llm_client=client if (llm_client is not None or (has_live_keys and has_critic_key)) else None
        ).run(state)

        issues = state.get("issues", [])
        verdicts = state.get("critic_verdicts", [])
        doc_conf = float(state.get("doc_confidence", 0.0))
        has_dispute = any(v.verdict == "disputed" for v in verdicts)
        has_high_issue = any(i.severity == "high" for i in issues)

        if doc_conf < settings.reject_threshold and not has_dispute:
            route = "reject"
            job.status = "rejected"
        elif has_dispute or has_high_issue or doc_conf < settings.auto_accept_threshold:
            route = "human_review"
            job.status = "human_review"
        else:
            route = "auto_accept"
            job.status = "completed"

        record: LandRecord | None = state.get("canonical_record") or state.get("raw_record")
        assert record is not None

        record_id = str(uuid.uuid4())
        rec_row = DocumentRecordRow(
            id=record_id,
            job_id=job_id,
            doc_type=record.doc_type,
            khasra_no=record.khasra_no.value,
            khewat_no=record.khewat_no.value,
            record_json=record.model_dump_json(),
            issues_json=json.dumps([i.model_dump(mode="json") for i in issues]),
            critic_verdicts_json=json.dumps([v.model_dump(mode="json") for v in verdicts]),
        )
        db.add(rec_row)

        if route == "human_review":
            pkg = ReviewAgent().build_review_package(state)
            db.add(
                ReviewTaskRow(
                    id=str(uuid.uuid4()),
                    job_id=job_id,
                    record_id=record_id,
                    status="pending",
                    package_json=json.dumps(pkg),
                )
            )

        job.doc_type = record.doc_type
        job.route = route
        job.doc_confidence = doc_conf
        _record_step("router", route)

        _append_audit(
            db,
            actor_id=actor_id,
            actor_role=actor_role,
            action="job_processed",
            resource_type="job",
            resource_id=job_id,
            details={"route": route, "doc_confidence": doc_conf, "record_id": record_id},
        )
        db.commit()
        db.refresh(job)
        return job
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise
