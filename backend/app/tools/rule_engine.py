from __future__ import annotations

import re
from datetime import date
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.schemas.land_record import Issue, LandRecord
from app.tools.transliterate import fuzzy_name_match


@lru_cache(maxsize=1)
def load_rules_config(path: Path | None = None) -> dict[str, Any]:
    """Load rule definitions and thresholds from config/rules.yaml."""
    cfg_path = path or Path(__file__).resolve().parents[3] / "config" / "rules.yaml"
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid rules.yaml configuration.")
    return data


def _make_issue(
    issue_idx: int,
    issue_type: str,
    severity: str,
    field: str,
    rule_id: str,
    explanation: str,
    suggested_action: str,
    record: LandRecord,
) -> Issue:
    fld = getattr(record, field, None)
    bbox = getattr(fld, "bbox", None) if fld is not None else None
    sev = severity if severity in ("low", "medium", "high") else "medium"
    return Issue(
        id=f"{rule_id}-{issue_idx:03d}",
        type=issue_type,
        severity=sev,
        field=field,
        bbox=bbox,
        rule_id=rule_id,
        explanation=explanation,
        suggested_action=suggested_action,
    )


def run_deterministic_rules(
    record: LandRecord,
    related_records: list[LandRecord] | None = None,
    conflicting_claims: list[dict[str, Any]] | None = None,
    reference_date: date | None = None,
    rules_config: dict[str, Any] | None = None,
) -> list[Issue]:
    """Execute deterministic validation rules R01-R09 on a LandRecord."""
    cfg = rules_config or load_rules_config()
    rules: dict[str, Any] = cfg.get("rules", {})
    today = reference_date or date.today()
    issues: list[Issue] = []
    idx = 1

    # R01: Owner shares sum to exactly 1
    if rules.get("R01", {}).get("enabled", True) and record.owners:
        valid_shares = [
            Fraction(o.share_num.value, o.share_den.value)
            for o in record.owners
            if o.share_num.value is not None
            and o.share_den.value is not None
            and o.share_den.value > 0
        ]
        if len(valid_shares) == len(record.owners):
            total_share = sum(valid_shares, Fraction(0, 1))
            if total_share != Fraction(1, 1):
                issues.append(
                    _make_issue(
                        idx,
                        "share_sum_mismatch",
                        rules.get("R01", {}).get("severity", "high"),
                        "owners",
                        "R01",
                        f"Owner shares sum to {total_share} instead of 1.",
                        "Re-extract owner share fractions or escalate for human review.",
                        record,
                    )
                )
                idx += 1

    # R02: Sum of khasra parcel areas equals declared total_area within tolerance
    if (
        rules.get("R02", {}).get("enabled", True)
        and record.khasra_parcels
        and record.total_area.value is not None
    ):
        parcel_vals = [p.area.value for p in record.khasra_parcels if p.area.value is not None]
        if len(parcel_vals) == len(record.khasra_parcels):
            parcel_sum = sum(parcel_vals)
            tol = float(rules.get("R02", {}).get("tolerance_ratio", 0.02))
            denom = max(abs(record.total_area.value), 1e-6)
            if abs(parcel_sum - record.total_area.value) / denom > tol:
                issues.append(
                    _make_issue(
                        idx,
                        "area_mismatch",
                        rules.get("R02", {}).get("severity", "high"),
                        "total_area",
                        "R02",
                        (
                            f"Sum of khasra areas ({parcel_sum:.2f}) does not match "
                            f"declared total_area ({record.total_area.value:.2f})."
                        ),
                        "Re-read total_area and parcel areas or escalate to reviewer.",
                        record,
                    )
                )
                idx += 1

    # R03: Regional regex for khasra_no / khewat_no
    if rules.get("R03", {}).get("enabled", True):
        patterns: dict[str, str] = rules.get("R03", {}).get("patterns", {})
        for fname in ("khasra_no", "khewat_no"):
            pat = patterns.get(fname)
            val = getattr(record, fname).value
            if pat and val is not None and not re.match(pat, str(val).strip()):
                issues.append(
                    _make_issue(
                        idx,
                        "invalid_number_format",
                        rules.get("R03", {}).get("severity", "medium"),
                        fname,
                        "R03",
                        f"{fname}='{val}' does not match regional pattern '{pat}'.",
                        f"Verify {fname} in the scanned header.",
                        record,
                    )
                )
                idx += 1

    # R04: Mutation/deed date must be on or after acquisition date
    acq = record.acquisition_date.value if record.acquisition_date else None
    if rules.get("R04", {}).get("enabled", True) and acq is not None:
        if record.mutation_date.value is not None and record.mutation_date.value < acq:
            issues.append(
                _make_issue(
                    idx,
                    "date_order_violation",
                    rules.get("R04", {}).get("severity", "high"),
                    "mutation_date",
                    "R04",
                    (
                        f"mutation_date ({record.mutation_date.value}) "
                        f"precedes acquisition_date ({acq})."
                    ),
                    "Check chronological dates across linked records.",
                    record,
                )
            )
            idx += 1
        if record.deed_date.value is not None and record.deed_date.value < acq:
            issues.append(
                _make_issue(
                    idx,
                    "date_order_violation",
                    rules.get("R04", {}).get("severity", "high"),
                    "deed_date",
                    "R04",
                    f"deed_date ({record.deed_date.value}) precedes acquisition_date ({acq}).",
                    "Check chronological dates across linked records.",
                    record,
                )
            )
            idx += 1

    # R05: Seller matches owner of record in related prior records
    if rules.get("R05", {}).get("enabled", True) and related_records:
        seller_val = record.seller.value
        if seller_val:
            thresh = float(rules.get("R05", {}).get("fuzzy_threshold", 85.0))
            prior_names = [
                o.name_en.value or o.name_raw.value
                for rel in related_records
                for o in rel.owners
                if (o.name_en.value or o.name_raw.value)
            ]
            if prior_names:
                matches = [fuzzy_name_match(seller_val, pn, threshold=thresh) for pn in prior_names]
                if not any(ok for ok, _ in matches):
                    best_score = max(score for _, score in matches)
                    issues.append(
                        _make_issue(
                            idx,
                            "chain_break",
                            rules.get("R05", {}).get("severity", "high"),
                            "seller",
                            "R05",
                            (
                                f"Seller '{seller_val}' does not match prior owners "
                                f"{prior_names} (best fuzzy score={best_score})."
                            ),
                            "Verify chain of title against prior Jamabandi/Mutation.",
                            record,
                        )
                    )
                    idx += 1

    # R06: Conflicting overlapping owners on same plot
    if rules.get("R06", {}).get("enabled", True) and conflicting_claims:
        issues.append(
            _make_issue(
                idx,
                "duplicate_claim",
                rules.get("R06", {}).get("severity", "high"),
                "khasra_no",
                "R06",
                f"Conflicting overlapping claim(s) detected on khasra '{record.khasra_no.value}'.",
                "Escalate for title conflict verification.",
                record,
            )
        )
        idx += 1

    # R07: Dates must not be in the future
    if rules.get("R07", {}).get("enabled", True):
        for fname in ("mutation_date", "deed_date", "acquisition_date"):
            fld = getattr(record, fname, None)
            if fld is not None and fld.value is not None and fld.value > today:
                issues.append(
                    _make_issue(
                        idx,
                        "date_order_violation",
                        rules.get("R07", {}).get("severity", "medium"),
                        fname,
                        "R07",
                        f"{fname} ({fld.value}) is in the future relative to {today}.",
                        f"Re-read {fname} on the scan.",
                        record,
                    )
                )
                idx += 1

    # R08: Plausible area bounds in sqm
    if rules.get("R08", {}).get("enabled", True) and record.area_sqm.value is not None:
        min_sqm = float(rules.get("R08", {}).get("min_sqm", 1.0))
        max_sqm = float(rules.get("R08", {}).get("max_sqm", 5000000.0))
        if not (min_sqm <= record.area_sqm.value <= max_sqm):
            issues.append(
                _make_issue(
                    idx,
                    "area_implausible",
                    rules.get("R08", {}).get("severity", "low"),
                    "total_area",
                    "R08",
                    f"Converted area {record.area_sqm.value} sqm outside [{min_sqm}, {max_sqm}].",
                    "Check area value and unit.",
                    record,
                )
            )
            idx += 1

    # R09: Name consistency across linked records (transliteration-aware)
    if rules.get("R09", {}).get("enabled", True):
        thresh = float(rules.get("R09", {}).get("fuzzy_threshold", 82.0))
        flagged_r09 = False
        for owner in record.owners:
            raw_name = owner.name_raw.value
            en_name = owner.name_en.value
            if raw_name and en_name:
                ok, score = fuzzy_name_match(raw_name, en_name, threshold=thresh)
                if not ok:
                    issues.append(
                        _make_issue(
                            idx,
                            "name_mismatch",
                            rules.get("R09", {}).get("severity", "medium"),
                            "owners",
                            "R09",
                            (
                                f"Transliterated owner name '{raw_name}' diverges from "
                                f"'{en_name}' (score={score})."
                            ),
                            "Verify owner spelling across scripts.",
                            record,
                        )
                    )
                    idx += 1
                    flagged_r09 = True
                    break
        if not flagged_r09 and related_records and record.seller.value:
            prior_names = [
                o.name_en.value or o.name_raw.value
                for rel in related_records
                for o in rel.owners
                if (o.name_en.value or o.name_raw.value)
            ]
            if prior_names:
                matches = [
                    fuzzy_name_match(record.seller.value, pn, threshold=thresh)
                    for pn in prior_names
                ]
                if not any(ok for ok, _ in matches):
                    best = max(score for _, score in matches)
                    if best >= 35.0:
                        issues.append(
                            _make_issue(
                                idx,
                                "name_mismatch",
                                rules.get("R09", {}).get("severity", "medium"),
                                "seller",
                                "R09",
                                (
                                    f"Seller name '{record.seller.value}' partially diverges "
                                    f"from prior owner names {prior_names} (score={best})."
                                ),
                                "Verify seller spelling across linked records.",
                                record,
                            )
                        )
                        idx += 1

    return issues
