from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel, Field

from app.schemas.land_record import CriticVerdict, DocType, Issue, LandRecord


class PageInfo(BaseModel):
    """Preprocessed document page metadata."""

    page_num: int = Field(ge=1)
    image_path: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    quality_score: float = Field(ge=0.0, le=1.0)
    reprocessed: bool = False


class LandGraphState(TypedDict, total=False):
    """Shared typed state passed across LangGraph orchestrator nodes."""

    job_id: str
    files: list[str]
    work_dir: str
    pages: list[PageInfo]
    doc_type: DocType
    quality_score: float
    ocr_lines: list[dict[str, Any]]
    raw_record: LandRecord | None
    canonical_record: LandRecord | None
    issues: list[Issue]
    critic_verdicts: list[CriticVerdict]
    field_confidence: dict[str, float]
    doc_confidence: float
    retry_count: int
    extraction_hint: str | None
    hint_bbox_field: str | None
    route: str
    human_corrections: dict[str, Any] | None
    trace_ids: list[str]
