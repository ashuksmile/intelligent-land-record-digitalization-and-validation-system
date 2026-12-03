from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any, cast

import jiwer

CORE_SCALAR_FIELDS: tuple[str, ...] = (
    "doc_type",
    "state",
    "district",
    "tehsil",
    "village",
    "khewat_no",
    "khasra_no",
    "total_area",
    "area_unit",
    "acquisition_date",
    "mutation_no",
    "mutation_date",
    "deed_no",
    "deed_date",
    "seller",
    "buyer",
)


def compute_cer(prediction: str, reference: str) -> float:
    """Compute Character Error Rate (CER) between prediction and reference."""
    ref = reference.strip()
    pred = prediction.strip()
    if not ref:
        return 0.0 if not pred else 1.0
    return cast(float, jiwer.cer(ref, pred))


def compute_wer(prediction: str, reference: str) -> float:
    """Compute Word Error Rate (WER) between prediction and reference."""
    ref = reference.strip()
    pred = prediction.strip()
    if not ref:
        return 0.0 if not pred else 1.0
    return jiwer.wer(ref, pred)


def normalize_value(value: Any) -> str | None:
    """Normalize extracted or ground-truth scalar value for comparison."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int | float):
        return f"{float(value):.2f}"
    text = " ".join(str(value).strip().lower().split())
    if not text:
        return None
    try:
        numeric = float(text)
        return f"{numeric:.2f}"
    except ValueError:
        return text


def _prf1(tp: int, fp: int, fn: int) -> dict[str, float | int]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def compute_field_metrics(
    predictions: Sequence[dict[str, Any]],
    ground_truths: Sequence[dict[str, Any]],
    fields: Sequence[str] = CORE_SCALAR_FIELDS,
) -> dict[str, Any]:
    """Compute per-field, micro, and macro Precision/Recall/F1 across records."""
    if len(predictions) != len(ground_truths):
        raise ValueError("predictions and ground_truths must have equal length.")

    counts: dict[str, list[int]] = {f: [0, 0, 0] for f in fields}

    for pred, gt in zip(predictions, ground_truths, strict=True):
        for field_name in fields:
            p_val = normalize_value(pred.get(field_name))
            g_val = normalize_value(gt.get(field_name))
            if p_val is None and g_val is None:
                continue
            if p_val is not None and g_val is not None:
                if p_val == g_val:
                    counts[field_name][0] += 1  # TP
                else:
                    counts[field_name][1] += 1  # FP
                    counts[field_name][2] += 1  # FN
            elif p_val is not None:
                counts[field_name][1] += 1  # FP
            else:
                counts[field_name][2] += 1  # FN

    per_field: dict[str, dict[str, float | int]] = {}
    total_tp = 0
    total_fp = 0
    total_fn = 0
    active_f1s: list[float] = []

    for field_name, (tp, fp, fn) in counts.items():
        stats = _prf1(tp, fp, fn)
        per_field[field_name] = stats
        total_tp += tp
        total_fp += fp
        total_fn += fn
        if tp + fp + fn > 0:
            active_f1s.append(float(stats["f1"]))

    micro = _prf1(total_tp, total_fp, total_fn)
    macro_f1 = round(sum(active_f1s) / len(active_f1s), 4) if active_f1s else 0.0

    return {
        "num_documents": len(predictions),
        "micro": micro,
        "macro_f1": macro_f1,
        "per_field": per_field,
    }


def compute_fault_metrics(
    predicted_faults: Sequence[set[str]],
    gt_faults: Sequence[set[str]],
) -> dict[str, Any]:
    """Compute per-fault-type and overall fault detection Precision/Recall/F1."""
    if len(predicted_faults) != len(gt_faults):
        raise ValueError("predicted_faults and gt_faults must have equal length.")

    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for pred_set, gt_set in zip(predicted_faults, gt_faults, strict=True):
        for fault_type in pred_set | gt_set:
            if fault_type in pred_set and fault_type in gt_set:
                counts[fault_type][0] += 1
            elif fault_type in pred_set:
                counts[fault_type][1] += 1
            else:
                counts[fault_type][2] += 1

    per_fault: dict[str, dict[str, float | int]] = {}
    total_tp = total_fp = total_fn = 0
    for fault_type, (tp, fp, fn) in sorted(counts.items()):
        per_fault[fault_type] = _prf1(tp, fp, fn)
        total_tp += tp
        total_fp += fp
        total_fn += fn

    return {
        "micro": _prf1(total_tp, total_fp, total_fn),
        "per_fault": per_fault,
    }


def compute_ece(
    confidences: Sequence[float],
    correctness: Sequence[bool],
    n_bins: int = 10,
) -> dict[str, Any]:
    """Compute Expected Calibration Error (ECE) and reliability curve bins."""
    if len(confidences) != len(correctness):
        raise ValueError("confidences and correctness must have equal length.")
    n = len(confidences)
    if n == 0:
        return {"ece": 0.0, "bins": []}

    bins: list[dict[str, float | int]] = []
    ece = 0.0
    for b in range(n_bins):
        low = b / n_bins
        high = (b + 1) / n_bins
        members = [
            (c, ok)
            for c, ok in zip(confidences, correctness, strict=True)
            if (low <= c < high) or (b == n_bins - 1 and c == 1.0)
        ]
        if not members:
            continue
        avg_conf = sum(c for c, _ in members) / len(members)
        acc = sum(1 for _, ok in members if ok) / len(members)
        ece += (len(members) / n) * abs(acc - avg_conf)
        bins.append(
            {
                "bin_low": round(low, 2),
                "bin_high": round(high, 2),
                "count": len(members),
                "avg_confidence": round(avg_conf, 4),
                "accuracy": round(acc, 4),
            }
        )

    return {"ece": round(ece, 4), "bins": bins}
