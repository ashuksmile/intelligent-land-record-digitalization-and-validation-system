from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from app.schemas.land_record import (
    Field,
    KhasraParcelItem,
    LandRecord,
    OwnerShare,
    absent_field,
)
from app.tools.rule_engine import run_deterministic_rules
from evals.metrics import compute_fault_metrics

RULE_DETECTABLE_FAULTS = {
    "share_sum_mismatch",
    "area_mismatch",
    "invalid_number_format",
    "date_order_violation",
    "chain_break",
    "duplicate_claim",
    "name_mismatch",
}


def gt_dict_to_land_record(gt: dict[str, Any]) -> LandRecord:
    """Convert synthetic ground_truth.json dict into a LandRecord instance."""
    owners = [
        OwnerShare(
            name_raw=Field[str](value=o["name_raw"], confidence=1.0),
            name_en=Field[str](value=o["name_en"], confidence=1.0),
            father_or_spouse=Field[str](value=o["father_or_spouse"], confidence=1.0),
            share_num=Field[int](value=int(o["share_num"]), confidence=1.0),
            share_den=Field[int](value=int(o["share_den"]), confidence=1.0),
        )
        for o in gt.get("owners", [])
    ]
    parcels = [
        KhasraParcelItem(
            khasra_no=Field[str](value=p["khasra_no"], confidence=1.0),
            area=Field[float](value=float(p["area"]), confidence=1.0),
        )
        for p in gt.get("khasra_parcels", [])
    ]
    return LandRecord(
        doc_type=gt["doc_type"],
        state=Field[str](value=gt["state"], confidence=1.0),
        district=Field[str](value=gt["district"], confidence=1.0),
        tehsil=Field[str](value=gt["tehsil"], confidence=1.0),
        village=Field[str](value=gt["village"], confidence=1.0),
        khasra_no=Field[str](value=gt["khasra_no"], confidence=1.0),
        khewat_no=Field[str](value=gt["khewat_no"], confidence=1.0),
        total_area=Field[float](value=float(gt["total_area"]), confidence=1.0),
        area_unit=Field[str](value=gt["area_unit"], confidence=1.0),
        area_sqm=Field[float](value=float(gt["area_sqm"]), confidence=1.0),
        owners=owners,
        mutation_no=(
            Field[str](value=gt["mutation_no"], confidence=1.0)
            if gt.get("mutation_no")
            else absent_field()
        ),
        mutation_date=(
            Field[date](value=date.fromisoformat(gt["mutation_date"]), confidence=1.0)
            if gt.get("mutation_date")
            else absent_field()
        ),
        seller=(
            Field[str](value=gt["seller"], confidence=1.0) if gt.get("seller") else absent_field()
        ),
        buyer=(
            Field[str](value=gt["buyer"], confidence=1.0) if gt.get("buyer") else absent_field()
        ),
        deed_date=(
            Field[date](value=date.fromisoformat(gt["deed_date"]), confidence=1.0)
            if gt.get("deed_date")
            else absent_field()
        ),
        acquisition_date=(
            Field[date](value=date.fromisoformat(gt["acquisition_date"]), confidence=1.0)
            if gt.get("acquisition_date")
            else absent_field()
        ),
        khasra_parcels=parcels,
    )


def evaluate_rule_engine_on_split(
    data_dir: Path = Path("data/synthetic/output"),
    split: str = "dev",
    out_dir: Path = Path("evals/results"),
) -> dict[str, Any]:
    """Evaluate deterministic rule engine recall on rule-detectable injected faults."""
    split_dir = data_dir / split
    doc_dirs = sorted(p for p in split_dir.iterdir() if p.is_dir())

    # Group by chain_id so related prior records are available for R05/R09
    records_by_doc: dict[str, tuple[LandRecord, dict[str, Any], list[dict[str, Any]]]] = {}
    chains: dict[str, list[str]] = {}
    for doc_dir in doc_dirs:
        gt = json.loads((doc_dir / "ground_truth.json").read_text(encoding="utf-8"))
        faults = json.loads((doc_dir / "injected_faults.json").read_text(encoding="utf-8"))
        rec = gt_dict_to_land_record(gt)
        records_by_doc[doc_dir.name] = (rec, gt, faults)
        chains.setdefault(gt["chain_id"], []).append(doc_dir.name)

    pred_sets: list[set[str]] = []
    gt_sets: list[set[str]] = []

    for doc_id, (rec, gt, faults) in records_by_doc.items():
        chain_docs = sorted(chains.get(gt["chain_id"], []))
        prior_recs = [records_by_doc[cid][0] for cid in chain_docs if cid < doc_id]
        # Handle chain_break on mutation previous_owner by checking prior_recs
        if rec.doc_type == "mutation" and gt.get("previous_owner") and prior_recs:
            rec = rec.model_copy(
                update={"seller": Field[str](value=gt["previous_owner"], confidence=1.0)}
            )

        issues = run_deterministic_rules(
            rec,
            related_records=prior_recs,
            conflicting_claims=gt.get("conflicting_claims"),
            reference_date=date(2026, 12, 31),
        )
        pred_fault_types = {iss.type for iss in issues if iss.type in RULE_DETECTABLE_FAULTS}
        gt_fault_types = {
            str(f["fault_type"]) for f in faults if str(f["fault_type"]) in RULE_DETECTABLE_FAULTS
        }
        pred_sets.append(pred_fault_types)
        gt_sets.append(gt_fault_types)

    metrics = compute_fault_metrics(pred_sets, gt_sets)
    report = {"split": split, "evaluated_documents": len(doc_dirs), **metrics}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rules_phase5.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    res = evaluate_rule_engine_on_split()
    print(f"Phase 5 Rules (dev): micro={res['micro']}")
