from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from rapidocr_onnxruntime import RapidOCR

from app.graph.state import LandGraphState
from app.llm.client import LLMClient
from app.llm.prompt_registry import load_prompt, wrap_untrusted_text
from app.schemas.land_record import BBox, Field, LandRecord
from app.tools.image_ops import image_region_crop

_OCR_ENGINE: RapidOCR | None = None


def _get_ocr() -> RapidOCR:
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def run_page_ocr(
    image_path: Path,
    page_num: int,
    width: int,
    height: int,
) -> list[dict[str, Any]]:
    """Run RapidOCR on a preprocessed page image and return normalized tokens + bboxes."""
    engine = _get_ocr()
    raw_lines, _ = engine(str(image_path))
    if not raw_lines:
        return []

    tokens: list[dict[str, Any]] = []
    for item in raw_lines:
        quad, text, conf = item[0], str(item[1]), float(item[2])
        xs = [float(pt[0]) for pt in quad]
        ys = [float(pt[1]) for pt in quad]
        bbox = BBox(
            page=page_num,
            x1=max(0.0, min(1.0, min(xs) / max(width, 1))),
            y1=max(0.0, min(1.0, min(ys) / max(height, 1))),
            x2=max(0.0, min(1.0, max(xs) / max(width, 1))),
            y2=max(0.0, min(1.0, max(ys) / max(height, 1))),
        )
        tokens.append({"text": text, "confidence": round(conf, 4), "bbox": bbox.model_dump()})
    return tokens


def _match_bbox_for_value(value: Any, ocr_tokens: list[dict[str, Any]]) -> BBox | None:
    if value is None:
        return None
    needle = str(value).strip().lower()
    if not needle:
        return None
    for tok in ocr_tokens:
        hay = str(tok["text"]).strip().lower()
        if needle in hay or hay in needle:
            return BBox.model_validate(tok["bbox"])
    return None


def _attach_ocr_bboxes(record: LandRecord, ocr_tokens: list[dict[str, Any]]) -> LandRecord:
    scalar_fields = (
        "state",
        "district",
        "tehsil",
        "village",
        "khasra_no",
        "khewat_no",
        "total_area",
        "area_unit",
        "mutation_no",
        "mutation_date",
        "seller",
        "buyer",
        "deed_date",
    )
    for fname in scalar_fields:
        fld: Field[Any] = getattr(record, fname)
        if fld.value is not None and fld.bbox is None:
            matched = _match_bbox_for_value(fld.raw_text or fld.value, ocr_tokens)
            if matched is not None:
                fld.bbox = matched
    return record


class ExtractionAgent:
    """Agent 2: Extract structured LandRecord fields via OCR + VLM with bbox grounding."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    def run(self, state: LandGraphState) -> LandGraphState:
        """Execute Extraction node on preprocessed pages in state."""
        pages = state.get("pages", [])
        if not pages:
            raise ValueError("ExtractionAgent requires preprocessed pages in state.")

        ocr_tokens = state.get("ocr_lines")
        if ocr_tokens is None:
            ocr_tokens = []
            for page in pages:
                ocr_tokens.extend(
                    run_page_ocr(
                        Path(page.image_path),
                        page_num=page.page_num,
                        width=page.width,
                        height=page.height,
                    )
                )

        ocr_text = "\n".join(
            f"[y={tok['bbox']['y1']:.2f},x={tok['bbox']['x1']:.2f}] {tok['text']}"
            for tok in ocr_tokens
        )
        doc_type = state.get("doc_type", "jamabandi")
        hint = state.get("extraction_hint") or "None"

        target_image = Path(pages[0].image_path)
        prev_record = state.get("raw_record")
        hint_field = state.get("hint_bbox_field")
        if prev_record is not None and hint_field:
            fld = getattr(prev_record, hint_field, None)
            if isinstance(fld, Field) and fld.bbox is not None:
                target_image = image_region_crop(target_image, fld.bbox)

        prompt = load_prompt("extractor", "v1")
        user_prompt = prompt.user_template.format(
            doc_type=doc_type,
            hint=hint,
            untrusted_text=wrap_untrusted_text(ocr_text),
        )
        extracted = self.llm_client.complete_structured(
            role="extractor",
            system_prompt=prompt.system,
            user_prompt=user_prompt,
            response_model=LandRecord,
            image_path=target_image,
        )
        extracted = _attach_ocr_bboxes(extracted, ocr_tokens)

        field_conf: dict[str, float] = {}
        for fname in (
            "state",
            "district",
            "tehsil",
            "village",
            "khasra_no",
            "khewat_no",
            "total_area",
            "area_unit",
            "area_sqm",
            "mutation_no",
            "mutation_date",
            "seller",
            "buyer",
            "deed_date",
        ):
            fld = getattr(extracted, fname)
            if fld.value is not None:
                field_conf[fname] = fld.confidence

        doc_conf = round(sum(field_conf.values()) / len(field_conf), 4) if field_conf else 0.0

        updated: dict[str, Any] = dict(state)
        updated["ocr_lines"] = ocr_tokens
        updated["raw_record"] = extracted
        updated["field_confidence"] = field_conf
        updated["doc_confidence"] = doc_conf
        return cast(LandGraphState, updated)
