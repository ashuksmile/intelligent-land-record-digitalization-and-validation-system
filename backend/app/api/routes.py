from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.learning import LearningAgent
from app.agents.query import QueryAgent
from app.core.config import get_settings
from app.core.security import AuthUser, UserRole, create_access_token, require_roles
from app.db.models import AuditLogRow, DocumentRecordRow, JobRow, ReviewTaskRow
from app.db.session import get_db
from app.workers.tasks import _append_audit, process_document_job

router = APIRouter(prefix="/api/v1", tags=["land-records"])


class TokenRequest(BaseModel):
    """Demo/local JWT token request."""

    user_id: str = "demo-user"
    role: UserRole = "reviewer"


class ReviewSubmission(BaseModel):
    """Human reviewer decision and field corrections."""

    decision: str = Field(pattern="^(accept|correct|reject)$")
    corrections: dict[str, Any] = Field(default_factory=dict)
    failure_tag: str = "reviewer_correction"


class QueryRequest(BaseModel):
    """Natural-language question over digitized records."""

    question: str = Field(min_length=2)
    top_k: int = Field(default=3, ge=1, le=10)


@router.post("/auth/token")
def issue_token(req: TokenRequest) -> dict[str, str]:
    """Issue a JWT token for role-based API testing."""
    token = create_access_token(user_id=req.user_id, role=req.role)
    return {"access_token": token, "token_type": "bearer", "role": req.role}


@router.post("/documents")
async def upload_document(
    file: UploadFile = File(...),
    user: AuthUser = Depends(require_roles("citizen", "clerk", "reviewer", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Upload a scanned land record and run the digitization/validation pipeline."""
    settings = get_settings()
    job_id = str(uuid.uuid4())
    upload_dir = Path(settings.runtime_dir) / "uploads" / job_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "scan.png").name
    dest = upload_dir / safe_name
    dest.write_bytes(await file.read())

    job = JobRow(
        id=job_id,
        status="queued",
        current_agent="queued",
        files_json=json.dumps([str(dest)]),
        steps_json=json.dumps([]),
    )
    db.add(job)
    _append_audit(
        db,
        actor_id=user.user_id,
        actor_role=user.role,
        action="document_uploaded",
        resource_type="job",
        resource_id=job_id,
        details={"filename": safe_name},
    )
    db.commit()

    processed = process_document_job(
        db=db,
        job_id=job_id,
        actor_id=user.user_id,
        actor_role=user.role,
    )
    return {
        "job_id": processed.id,
        "status": processed.status,
        "route": processed.route,
        "doc_type": processed.doc_type,
        "doc_confidence": processed.doc_confidence,
    }


@router.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    user: AuthUser = Depends(require_roles("citizen", "clerk", "reviewer", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get job status, agent steps, digitized record, issues, and critic verdicts."""
    job = db.get(JobRow, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    rec = db.query(DocumentRecordRow).filter(DocumentRecordRow.job_id == job_id).first()
    return {
        "job_id": job.id,
        "status": job.status,
        "current_agent": job.current_agent,
        "doc_type": job.doc_type,
        "route": job.route,
        "doc_confidence": job.doc_confidence,
        "steps": json.loads(job.steps_json),
        "record_id": rec.id if rec else None,
        "record": json.loads(rec.record_json) if rec else None,
        "issues": json.loads(rec.issues_json) if rec else [],
        "critic_verdicts": json.loads(rec.critic_verdicts_json) if rec else [],
    }


@router.get("/jobs/{job_id}/image")
def get_job_image(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    """Serve the uploaded scan image for the Reviewer Workbench."""
    job = db.get(JobRow, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    files: list[str] = json.loads(job.files_json)
    if not files or not Path(files[0]).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan image not found.")
    return FileResponse(files[0])


@router.get("/jobs/{job_id}/stream")
async def stream_job_progress(
    job_id: str,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """SSE stream of agent execution steps for a job."""
    job = db.get(JobRow, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    steps = json.loads(job.steps_json)

    async def _event_gen() -> AsyncGenerator[str, None]:
        for step in steps:
            yield f"data: {json.dumps(step)}\n\n"
        yield f"event: done\ndata: {json.dumps({'status': job.status, 'route': job.route})}\n\n"

    return StreamingResponse(_event_gen(), media_type="text/event-stream")


@router.get("/records/{record_id}")
def get_record(
    record_id: str,
    user: AuthUser = Depends(require_roles("citizen", "clerk", "reviewer", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get digitized record and its append-only audit trail."""
    rec = db.get(DocumentRecordRow, record_id)
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")
    audits = (
        db.query(AuditLogRow)
        .filter(AuditLogRow.resource_id.in_([record_id, rec.job_id]))
        .order_by(AuditLogRow.created_at.asc())
        .all()
    )
    return {
        "record_id": rec.id,
        "job_id": rec.job_id,
        "doc_type": rec.doc_type,
        "record": json.loads(rec.record_json),
        "issues": json.loads(rec.issues_json),
        "critic_verdicts": json.loads(rec.critic_verdicts_json),
        "audit_trail": [
            {
                "id": a.id,
                "actor_id": a.actor_id,
                "actor_role": a.actor_role,
                "action": a.action,
                "details": json.loads(a.details_json),
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }


@router.get("/review/queue")
def list_review_queue(
    user: AuthUser = Depends(require_roles("reviewer", "admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """List pending human-review tasks."""
    tasks = (
        db.query(ReviewTaskRow)
        .filter(ReviewTaskRow.status == "pending")
        .order_by(ReviewTaskRow.created_at.desc())
        .all()
    )
    return [
        {
            "task_id": t.id,
            "job_id": t.job_id,
            "record_id": t.record_id,
            "status": t.status,
            "package": json.loads(t.package_json),
            "created_at": t.created_at.isoformat(),
        }
        for t in tasks
    ]


@router.post("/review/{task_id}")
def submit_review(
    task_id: str,
    body: ReviewSubmission,
    user: AuthUser = Depends(require_roles("reviewer", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Submit reviewer decision/corrections and feed Learning Agent."""
    task = db.get(ReviewTaskRow, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review task not found.")

    rec = db.get(DocumentRecordRow, task.record_id)
    status_map = {"accept": "accepted", "correct": "corrected", "reject": "rejected"}
    task.status = status_map[body.decision]
    task.corrections_json = json.dumps(body.corrections)
    task.reviewer_id = user.user_id
    task.resolved_at = datetime.now(UTC)

    learned_count = 0
    if body.corrections and rec is not None:
        learned = LearningAgent().record_corrections(
            db=db,
            doc_type=rec.doc_type,
            corrections=body.corrections,
            failure_tag=body.failure_tag,
        )
        learned_count = len(learned)

    _append_audit(
        db,
        actor_id=user.user_id,
        actor_role=user.role,
        action=f"review_{body.decision}",
        resource_type="review_task",
        resource_id=task_id,
        details={"corrections": body.corrections, "learned_examples": learned_count},
    )
    db.commit()
    return {
        "task_id": task.id,
        "status": task.status,
        "learned_examples_added": learned_count,
    }


@router.post("/query")
def query_records(
    req: QueryRequest,
    user: AuthUser = Depends(require_roles("citizen", "clerk", "reviewer", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Answer natural-language questions over digitized records with citations."""
    return cast(
        dict[str, Any],
        QueryAgent().answer_question(db=db, question=req.question, top_k=req.top_k),
    )


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return system operational metrics (auto-accept rate, review rate, corrections)."""
    jobs = db.query(JobRow).all()
    total = len(jobs)
    auto_accept = sum(1 for j in jobs if j.route == "auto_accept")
    human_review = sum(1 for j in jobs if j.route == "human_review")
    rejected = sum(1 for j in jobs if j.route == "reject")

    tasks = db.query(ReviewTaskRow).all()
    corrected = sum(1 for t in tasks if t.status == "corrected")
    pending = sum(1 for t in tasks if t.status == "pending")

    confs = [float(j.doc_confidence) for j in jobs if j.doc_confidence is not None]
    avg_conf = round(sum(confs) / len(confs), 4) if confs else 0.0

    return {
        "total_jobs": total,
        "auto_accept_count": auto_accept,
        "human_review_count": human_review,
        "rejected_count": rejected,
        "auto_accept_rate": round(auto_accept / total, 4) if total else 0.0,
        "pending_reviews": pending,
        "correction_rate": round(corrected / len(tasks), 4) if tasks else 0.0,
        "avg_doc_confidence": avg_conf,
    }
