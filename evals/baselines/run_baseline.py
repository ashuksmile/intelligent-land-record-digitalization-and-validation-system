from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any

from evals.baselines.ocr_regex import extract_with_regex
from evals.metrics import compute_field_metrics


def run_baseline_eval(
    data_dir: Path,
    split: str = "dev",
    limit: int | None = 60,
    out_dir: Path = Path("evals/results"),
) -> dict[str, Any]:
    """Run OCR + regex baseline over synthetic split and save JSON + CSV reports."""
    split_dir = data_dir / split
    doc_dirs = sorted(p for p in split_dir.iterdir() if p.is_dir())
    if limit is not None:
        doc_dirs = doc_dirs[:limit]

    predictions: list[dict[str, Any]] = []
    ground_truths: list[dict[str, Any]] = []
    latencies_ms: list[float] = []

    for doc_dir in doc_dirs:
        image_path = doc_dir / "image.png"
        gt = json.loads((doc_dir / "ground_truth.json").read_text(encoding="utf-8"))

        t0 = time.perf_counter()
        result = extract_with_regex(image_path)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        predictions.append(result["fields"])
        ground_truths.append(gt)
        latencies_ms.append(elapsed_ms)

    metrics = compute_field_metrics(predictions, ground_truths)
    avg_latency_ms = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0

    report = {
        "config": "A_ocr_regex_baseline",
        "split": split,
        "evaluated_documents": len(doc_dirs),
        "avg_latency_ms": avg_latency_ms,
        **metrics,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "baseline_phase2.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    csv_path = out_dir / "baseline_phase2.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["field", "tp", "fp", "fn", "precision", "recall", "f1"])
        for field_name, stats in metrics["per_field"].items():
            writer.writerow(
                [
                    field_name,
                    stats["tp"],
                    stats["fp"],
                    stats["fn"],
                    stats["precision"],
                    stats["recall"],
                    stats["f1"],
                ]
            )
    return report


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for baseline evaluation."""
    parser = argparse.ArgumentParser(description="Run Phase 2 OCR + regex baseline.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/synthetic/output"))
    parser.add_argument("--split", type=str, default="dev")
    parser.add_argument("--limit", type=int, default=60)
    parser.add_argument("--out", type=Path, default=Path("evals/results"))
    return parser.parse_args()


def main() -> None:
    """CLI entry point."""
    args = parse_args()
    report = run_baseline_eval(
        data_dir=args.data_dir,
        split=args.split,
        limit=args.limit,
        out_dir=args.out,
    )
    print(
        f"Baseline ({report['evaluated_documents']} docs, split={report['split']}): "
        f"micro_F1={report['micro']['f1']}, macro_F1={report['macro_f1']}, "
        f"avg_latency_ms={report['avg_latency_ms']}"
    )


if __name__ == "__main__":
    main()
