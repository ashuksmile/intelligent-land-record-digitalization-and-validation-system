from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.agents.extraction import ExtractionAgent
from app.agents.ingestion import IngestionAgent
from app.graph.state import LandGraphState
from app.llm.client import LLMClient
from app.llm.config import RoleConfig
from app.schemas.land_record import BBox
from app.tools.image_ops import image_region_crop, preprocess_document

SAMPLE_IMAGE = Path("data/synthetic/samples/chain_0000_01_jamabandi/image.png")
SAMPLE_GT = Path("data/synthetic/samples/chain_0000_01_jamabandi/ground_truth.json")


def test_preprocess_and_region_crop(tmp_path: Path) -> None:
    """Verify image preprocessing scores quality and crops normalized regions."""
    pages = preprocess_document(SAMPLE_IMAGE, tmp_path / "proc")
    assert len(pages) == 1
    assert 0.0 < pages[0].quality_score <= 1.0
    assert Path(pages[0].image_path).exists()

    crop_path = image_region_crop(
        Path(pages[0].image_path),
        BBox(page=1, x1=0.1, y1=0.1, x2=0.5, y2=0.3),
        out_path=tmp_path / "crop.png",
    )
    assert crop_path.exists()
    assert crop_path.stat().st_size > 0


def test_ingestion_and_extraction_agents_with_mocked_vlm(tmp_path: Path) -> None:
    """Verify Ingestion + Extraction pipeline with mocked VLM and OCR bbox grounding."""
    gt = json.loads(SAMPLE_GT.read_text(encoding="utf-8"))

    def mock_vlm(role_cfg: RoleConfig, messages: list[dict[str, Any]]) -> str:
        if "DocTypePrediction" in messages[0]["content"]:
            return json.dumps(
                {"doc_type": "jamabandi", "confidence": 0.98, "rationale": "Jamabandi title"}
            )
        payload = {
            "doc_type": "jamabandi",
            "state": {"value": gt["state"], "raw_text": gt["state"], "confidence": 0.96},
            "district": {"value": gt["district"], "raw_text": gt["district"], "confidence": 0.95},
            "tehsil": {"value": gt["tehsil"], "raw_text": gt["tehsil"], "confidence": 0.95},
            "village": {"value": gt["village"], "raw_text": gt["village"], "confidence": 0.95},
            "khasra_no": {
                "value": gt["khasra_no"],
                "raw_text": gt["khasra_no"],
                "confidence": 0.97,
            },
            "khewat_no": {
                "value": gt["khewat_no"],
                "raw_text": gt["khewat_no"],
                "confidence": 0.97,
            },
            "total_area": {
                "value": gt["total_area"],
                "raw_text": str(gt["total_area"]),
                "confidence": 0.93,
            },
            "area_unit": {
                "value": gt["area_unit"],
                "raw_text": gt["area_unit"],
                "confidence": 0.94,
            },
            "area_sqm": {"value": gt["area_sqm"], "raw_text": None, "confidence": 0.90},
            "owners": [
                {
                    "name_raw": {"value": o["name_raw"], "confidence": 0.92},
                    "name_en": {"value": o["name_en"], "confidence": 0.92},
                    "father_or_spouse": {"value": o["father_or_spouse"], "confidence": 0.90},
                    "share_num": {"value": o["share_num"], "confidence": 0.94},
                    "share_den": {"value": o["share_den"], "confidence": 0.94},
                }
                for o in gt["owners"]
            ],
            "mutation_no": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "mutation_date": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "seller": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "buyer": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "deed_date": {"value": None, "confidence": 1.0, "null_reason": "absent"},
        }
        return json.dumps(payload)

    client = LLMClient(transport=mock_vlm)
    ingestor = IngestionAgent(llm_client=client)
    extractor = ExtractionAgent(llm_client=client)

    state: LandGraphState = {
        "job_id": "test-job-1",
        "files": [str(SAMPLE_IMAGE)],
        "work_dir": str(tmp_path / "work"),
    }
    state = ingestor.run(state, ocr_hint_text="JAMABANDI / FARD REGISTER")
    assert state["doc_type"] == "jamabandi"
    assert len(state["pages"]) == 1

    state = extractor.run(state)
    rec = state["raw_record"]
    assert rec is not None
    assert rec.state.value == gt["state"]
    assert rec.khasra_no.value == gt["khasra_no"]
    assert rec.mutation_no.value is None
    assert rec.mutation_no.null_reason == "absent"
    assert state["doc_confidence"] > 0.85
