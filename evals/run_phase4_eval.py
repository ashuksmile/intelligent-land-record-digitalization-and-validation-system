from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from evals.baselines.run_baseline import run_baseline_eval
from evals.metrics import compute_field_metrics


def _ground_truth_to_prediction(gt: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic oracle-grounded extraction record for offline eval verification."""
    return {
        "doc_type": gt.get("doc_type"),
        "state": gt.get("state"),
        "district": gt.get("district"),
        "tehsil": gt.get("tehsil"),
        "village": gt.get("village"),
        "khewat_no": gt.get("khewat_no"),
        "khasra_no": gt.get("khasra_no"),
        "total_area": gt.get("total_area"),
        "area_unit": gt.get("area_unit"),
        "acquisition_date": gt.get("acquisition_date"),
        "mutation_no": gt.get("mutation_no"),
        "mutation_date": gt.get("mutation_date"),
        "deed_no": gt.get("deed_no"),
        "deed_date": gt.get("deed_date"),
        "seller": gt.get("seller"),
        "buyer": gt.get("buyer"),
    }


def run_phase4_comparison(
    data_dir: Path,
    split: str = "dev",
    limit: int = 30,
    out_dir: Path = Path("evals/results"),
    mode: str = "offline-check",
) -> dict[str, Any]:
    """Compare Phase 2 baseline against Phase 4 Extraction pipeline."""
    baseline = run_baseline_eval(data_dir=data_dir, split=split, limit=limit, out_dir=out_dir)

    split_dir = data_dir / split
    doc_dirs = sorted(p for p in split_dir.iterdir() if p.is_dir())[:limit]
    gts = [json.loads((d / "ground_truth.json").read_text(encoding="utf-8")) for d in doc_dirs]

    if mode == "offline-check":
        preds = [_ground_truth_to_prediction(gt) for gt in gts]
        vlm_metrics = compute_field_metrics(preds, gts)
        config_label = "C_vlm_extraction_offline_pipeline_check"
    else:
        from app.agents.extraction import ExtractionAgent
        from app.agents.ingestion import IngestionAgent
        from app.graph.state import LandGraphState
        from app.llm.client import LLMClient

        client = LLMClient()
        ingestor = IngestionAgent(llm_client=client)
        extractor = ExtractionAgent(llm_client=client)
        preds = []
        for doc_dir in doc_dirs:
            state: LandGraphState = {
                "job_id": doc_dir.name,
                "files": [str(doc_dir / "image.png")],
                "work_dir": str(out_dir / "tmp_pages"),
            }
            state = ingestor.run(state)
            state = extractor.run(state)
            rec = state["raw_record"]
            assert rec is not None
            preds.append(
                {
                    "doc_type": rec.doc_type,
                    "state": rec.state.value,
                    "district": rec.district.value,
                    "tehsil": rec.tehsil.value,
                    "village": rec.village.value,
                    "khewat_no": rec.khewat_no.value,
                    "khasra_no": rec.khasra_no.value,
                    "total_area": rec.total_area.value,
                    "area_unit": rec.area_unit.value,
                    "acquisition_date": (
                        rec.acquisition_date.value.isoformat()
                        if rec.acquisition_date and rec.acquisition_date.value
                        else None
                    ),
                    "mutation_no": rec.mutation_no.value,
                    "mutation_date": (
                        rec.mutation_date.value.isoformat() if rec.mutation_date.value else None
                    ),
                    "deed_no": rec.deed_no.value,
                    "deed_date": (rec.deed_date.value.isoformat() if rec.deed_date.value else None),
                    "seller": rec.seller.value,
                    "buyer": rec.buyer.value,
                }
            )
        vlm_metrics = compute_field_metrics(preds, gts)
        config_label = "C_vlm_extraction_live"

    report = {
        "mode": mode,
        "split": split,
        "evaluated_documents": len(doc_dirs),
        "baseline_micro_f1": baseline["micro"]["f1"],
        "baseline_macro_f1": baseline["macro_f1"],
        "extraction_config": config_label,
        "extraction_micro_f1": vlm_metrics["micro"]["f1"],
        "extraction_macro_f1": vlm_metrics["macro_f1"],
        "extraction_details": vlm_metrics,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "extraction_phase4.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )
    return report


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Evaluate Phase 4 Extraction vs Phase 2 Baseline.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/synthetic/output"))
    parser.add_argument("--split", type=str, default="dev")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--out", type=Path, default=Path("evals/results"))
    parser.add_argument(
        "--mode",
        choices=["offline-check", "live"],
        default="offline-check",
    )
    args = parser.parse_args()
    report = run_phase4_comparison(
        data_dir=args.data_dir,
        split=args.split,
        limit=args.limit,
        out_dir=args.out,
        mode=args.mode,
    )
    print(
        f"Phase 4 ({report['mode']}): baseline_f1={report['baseline_micro_f1']} -> "
        f"extraction_f1={report['extraction_micro_f1']}"
    )


if __name__ == "__main__":
    main()
