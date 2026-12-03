from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from app.graph.state import LandGraphState, PageInfo
from app.llm.client import LLMClient
from app.llm.prompt_registry import load_prompt, wrap_untrusted_text
from app.schemas.land_record import DocType, DocTypePrediction
from app.tools.image_ops import preprocess_document


def classify_doc_type_heuristic(text: str) -> DocType:
    """Deterministic keyword fallback for document type classification."""
    lower = text.lower()
    if any(tok in lower for tok in ("jamabandi", "fard", "जमाबंदी", "फर्द", "ਜਮਾਂਬੰਦੀ", "ਫਰਦ")):
        return "jamabandi"
    if any(tok in lower for tok in ("mutation", "intkal", "इंतकाल", "दाखिल", "ਇੰਤਕਾਲ")):
        return "mutation"
    if any(tok in lower for tok in ("sale deed", "conveyance", "विक्रय", "बैनामा", "ਬੈਨਾਮਾ")):
        return "sale_deed"
    return "jamabandi"


class IngestionAgent:
    """Agent 1: Preprocess pages, score quality, re-preprocess once if low, classify doc_type."""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        min_quality_threshold: float = 0.08,
    ) -> None:
        self.llm_client = llm_client
        self.min_quality_threshold = min_quality_threshold

    def run(self, state: LandGraphState, ocr_hint_text: str = "") -> LandGraphState:
        """Execute Ingestion node on files in state."""
        files = [Path(f) for f in state.get("files", [])]
        if not files:
            raise ValueError("LandGraphState.files must contain at least one file path.")

        work_dir = Path(state.get("work_dir", str(files[0].parent / "processed")))
        pages: list[PageInfo] = []
        for file_path in files:
            pages.extend(preprocess_document(file_path, work_dir, strong_denoise=False))

        avg_quality = round(sum(p.quality_score for p in pages) / len(pages), 4)
        route = state.get("route", "continue")

        if avg_quality < self.min_quality_threshold:
            pages = []
            for file_path in files:
                pages.extend(preprocess_document(file_path, work_dir, strong_denoise=True))
            avg_quality = round(sum(p.quality_score for p in pages) / len(pages), 4)
            if avg_quality < self.min_quality_threshold:
                route = "human_review"

        doc_type: DocType = classify_doc_type_heuristic(ocr_hint_text)
        if self.llm_client is not None:
            prompt = load_prompt("doc_classifier", "v1")
            user_prompt = prompt.user_template.format(
                untrusted_text=wrap_untrusted_text(ocr_hint_text or "[image only]")
            )
            prediction = self.llm_client.complete_structured(
                role="router",
                system_prompt=prompt.system,
                user_prompt=user_prompt,
                response_model=DocTypePrediction,
                image_path=Path(pages[0].image_path),
            )
            doc_type = prediction.doc_type

        updated: dict[str, Any] = dict(state)
        updated["pages"] = pages
        updated["quality_score"] = avg_quality
        updated["doc_type"] = doc_type
        updated["route"] = route
        return cast(LandGraphState, updated)
