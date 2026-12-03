from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.graph.orchestrator import build_land_graph
from app.llm.client import LLMClient
from app.llm.config import RoleConfig

SAMPLE_IMAGE = Path("data/synthetic/samples/chain_0000_01_jamabandi/image.png")
SAMPLE_GT = Path("data/synthetic/samples/chain_0000_01_jamabandi/ground_truth.json")


def _make_record_payload(gt: dict[str, Any], bad_share: bool = False) -> str:
    owners = []
    for idx, o in enumerate(gt["owners"]):
        num = int(o["share_num"]) + (2 if (bad_share and idx == 0) else 0)
        owners.append(
            {
                "name_raw": {"value": o["name_raw"], "confidence": 0.96},
                "name_en": {"value": o["name_en"], "confidence": 0.96},
                "father_or_spouse": {"value": o["father_or_spouse"], "confidence": 0.95},
                "share_num": {"value": num, "confidence": 0.96},
                "share_den": {"value": int(o["share_den"]), "confidence": 0.96},
            }
        )
    return json.dumps(
        {
            "doc_type": "jamabandi",
            "state": {"value": gt["state"], "confidence": 0.97},
            "district": {"value": gt["district"], "confidence": 0.97},
            "tehsil": {"value": gt["tehsil"], "confidence": 0.97},
            "village": {"value": gt["village"], "confidence": 0.97},
            "khasra_no": {"value": "64/8", "confidence": 0.97},
            "khewat_no": {"value": "418", "confidence": 0.97},
            "total_area": {"value": 10.0, "confidence": 0.97},
            "area_unit": {"value": "kanal", "confidence": 0.97},
            "area_sqm": {"value": 5058.57, "confidence": 0.95},
            "owners": owners,
            "mutation_no": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "mutation_date": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "seller": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "buyer": {"value": None, "confidence": 1.0, "null_reason": "absent"},
            "deed_date": {"value": None, "confidence": 1.0, "null_reason": "absent"},
        }
    )


def test_orchestrator_retry_cap_and_hitl_routing(tmp_path: Path) -> None:
    """Verify retry cap (max 2) on persistent R01 fault and routing to human_review."""
    gt = json.loads(SAMPLE_GT.read_text(encoding="utf-8"))
    extraction_calls = 0

    def mock_transport(role_cfg: RoleConfig, messages: list[dict[str, Any]]) -> str:
        nonlocal extraction_calls
        sys_msg = messages[0]["content"]
        if "DocTypePrediction" in sys_msg:
            return json.dumps({"doc_type": "jamabandi", "confidence": 0.98, "rationale": "ok"})
        if "Critic" in sys_msg:
            return json.dumps(
                {
                    "verdicts": [
                        {
                            "field": "total_area",
                            "verdict": "disputed",
                            "proposed_value": 12.0,
                            "confidence": 0.80,
                            "reason": "Disagrees with extractor",
                        }
                    ]
                }
            )
        extraction_calls += 1
        return _make_record_payload(gt, bad_share=True)

    graph = build_land_graph(LLMClient(transport=mock_transport), max_extraction_retries=2)
    out = graph.invoke(
        {
            "job_id": "graph-test-1",
            "files": [str(SAMPLE_IMAGE)],
            "work_dir": str(tmp_path / "work"),
            "retry_count": 0,
        }
    )
    assert out["retry_count"] == 2
    assert extraction_calls == 3  # 1 initial + 2 targeted retries
    assert out["route"] == "human_review"
    assert len(out["critic_verdicts"]) == 1


def test_orchestrator_auto_accept_clean_record(tmp_path: Path) -> None:
    """Verify clean high-confidence record routes to auto_accept."""
    gt = json.loads(SAMPLE_GT.read_text(encoding="utf-8"))

    def clean_transport(role_cfg: RoleConfig, messages: list[dict[str, Any]]) -> str:
        sys_msg = messages[0]["content"]
        if "DocTypePrediction" in sys_msg:
            return json.dumps({"doc_type": "jamabandi", "confidence": 0.99, "rationale": "ok"})
        return _make_record_payload(gt, bad_share=False)

    graph = build_land_graph(LLMClient(transport=clean_transport), auto_accept_threshold=0.90)
    out = graph.invoke(
        {
            "job_id": "graph-test-clean",
            "files": [str(SAMPLE_IMAGE)],
            "work_dir": str(tmp_path / "work"),
            "retry_count": 0,
        }
    )
    assert out["route"] == "auto_accept"
    assert out["doc_confidence"] >= 0.90
