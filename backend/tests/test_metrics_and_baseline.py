from __future__ import annotations

from pathlib import Path

from evals.baselines.ocr_regex import OcrLine, extract_with_regex
from evals.metrics import (
    compute_cer,
    compute_ece,
    compute_fault_metrics,
    compute_field_metrics,
    compute_wer,
)


def test_cer_wer_and_ece_metrics() -> None:
    """Verify CER, WER, fault P/R/F1, and ECE calculations."""
    assert compute_cer("khasra 64/8", "khasra 64/8") == 0.0
    assert compute_wer("punjab sample", "punjab sample") == 0.0
    assert compute_cer("khasra 64/9", "khasra 64/8") > 0.0

    fault_res = compute_fault_metrics(
        predicted_faults=[{"share_sum_mismatch", "area_mismatch"}, {"chain_break"}],
        gt_faults=[{"share_sum_mismatch"}, {"chain_break", "name_mismatch"}],
    )
    assert fault_res["micro"]["tp"] == 2
    assert fault_res["micro"]["fp"] == 1
    assert fault_res["micro"]["fn"] == 1

    ece_res = compute_ece([0.9, 0.9, 0.2], [True, True, False], n_bins=5)
    assert 0.0 <= float(ece_res["ece"]) <= 0.25


def test_field_metrics_exact_and_missing() -> None:
    """Verify field-level Precision/Recall/F1 handles matches and abstentions properly."""
    preds = [
        {"doc_type": "jamabandi", "khasra_no": "64/8", "total_area": 10.5, "seller": None},
    ]
    gts = [
        {"doc_type": "jamabandi", "khasra_no": "64/8", "total_area": "10.50", "seller": None},
    ]
    res = compute_field_metrics(
        preds,
        gts,
        fields=("doc_type", "khasra_no", "total_area", "seller"),
    )
    assert res["micro"]["tp"] == 3
    assert res["micro"]["fp"] == 0
    assert res["micro"]["fn"] == 0
    assert res["micro"]["f1"] == 1.0


def test_regex_baseline_on_synthetic_ocr_lines() -> None:
    """Verify regex parser extracts key fields across multilingual OCR tokens."""
    lines = [
        OcrLine("JAMABANDI / FARD REGISTER", 0.99),
        OcrLine("State", 0.98),
        OcrLine("Punjab (Sample)", 0.97),
        OcrLine("District", 0.98),
        OcrLine("Kishangarh", 0.97),
        OcrLine("Khewat No.", 0.98),
        OcrLine("418", 0.98),
        OcrLine("Khasra No.", 0.98),
        OcrLine("64/8/1", 0.98),
        OcrLine("29.5 Kanal", 0.96),
        OcrLine("2015-02-02", 0.98),
        OcrLine("1/2", 0.98),
        OcrLine("1/2", 0.98),
    ]
    out = extract_with_regex(Path("unused.png"), ocr_lines=lines)
    fields = out["fields"]
    assert fields["doc_type"] == "jamabandi"
    assert fields["state"] == "Punjab (Sample)"
    assert fields["khewat_no"] == "418"
    assert fields["khasra_no"] == "64/8/1"
    assert fields["total_area"] == 29.5
    assert fields["area_unit"] == "kanal"
    assert len(fields["shares"]) == 2
