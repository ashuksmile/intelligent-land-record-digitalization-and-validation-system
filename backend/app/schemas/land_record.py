from __future__ import annotations

from datetime import date
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, model_validator
from pydantic import Field as PydanticField

T = TypeVar("T")

DocType = Literal["jamabandi", "mutation", "sale_deed"]
NullReason = Literal["illegible", "absent", "ambiguous"]
Severity = Literal["low", "medium", "high"]


class BBox(BaseModel):
    """Normalized page bounding box in [0, 1] coordinates."""

    page: int = PydanticField(ge=1)
    x1: float = PydanticField(ge=0.0, le=1.0)
    y1: float = PydanticField(ge=0.0, le=1.0)
    x2: float = PydanticField(ge=0.0, le=1.0)
    y2: float = PydanticField(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_order(self) -> BBox:
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError("Bounding box requires x2 >= x1 and y2 >= y1.")
        return self


class Field(BaseModel, Generic[T]):
    """Typed extracted field with provenance, confidence, and abstention reason."""

    value: T | None
    raw_text: str | None = None
    confidence: float = PydanticField(ge=0.0, le=1.0)
    bbox: BBox | None = None
    null_reason: NullReason | None = None

    @model_validator(mode="after")
    def _enforce_null_reason(self) -> Field[T]:
        if self.value is None and self.null_reason is None:
            raise ValueError("null_reason must be provided when value is None.")
        if self.value is not None and self.null_reason is not None:
            raise ValueError("null_reason must be None when value is present.")
        return self


def absent_field(confidence: float = 1.0) -> Field[Any]:
    """Create a typed absent field."""
    return Field(value=None, raw_text=None, confidence=confidence, null_reason="absent")


class OwnerShare(BaseModel):
    """Land owner and rational share fraction."""

    name_raw: Field[str]
    name_en: Field[str]
    father_or_spouse: Field[str]
    share_num: Field[int]
    share_den: Field[int]


class KhasraParcelItem(BaseModel):
    """Individual khasra parcel entry inside a record."""

    khasra_no: Field[str]
    area: Field[float]
    remark: Field[str] | None = None


class LandRecord(BaseModel):
    """Canonical structured land record schema (source of truth)."""

    doc_type: DocType
    state: Field[str]
    district: Field[str]
    tehsil: Field[str]
    village: Field[str]
    khasra_no: Field[str]
    khewat_no: Field[str]
    total_area: Field[float]
    area_unit: Field[str]
    area_sqm: Field[float]
    owners: list[OwnerShare] = PydanticField(default_factory=list)
    mutation_no: Field[str]
    mutation_date: Field[date]
    seller: Field[str]
    buyer: Field[str]
    deed_date: Field[date]
    acquisition_date: Field[date] | None = None
    khasra_parcels: list[KhasraParcelItem] = PydanticField(default_factory=list)


class Issue(BaseModel):
    """Evidence-linked validation issue produced by deterministic tools or RAG."""

    id: str
    type: str
    severity: Severity
    field: str
    bbox: BBox | None = None
    rule_id: str | None = None
    source_citation: str | None = None
    explanation: str
    suggested_action: str


class CriticVerdict(BaseModel):
    """Independent Critic verification verdict for a risky field."""

    field: str
    verdict: Literal["confirmed", "disputed", "uncertain"]
    proposed_value: Any = None
    confidence: float = PydanticField(ge=0.0, le=1.0)
    reason: str


class DocTypePrediction(BaseModel):
    """Structured output schema for the Ingestion document classifier."""

    doc_type: DocType
    confidence: float = PydanticField(ge=0.0, le=1.0)
    rationale: str
