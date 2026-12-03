from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from data.synthetic.generator.chains import SyntheticDocument
from data.synthetic.generator.entities import make_person


@dataclass(frozen=True)
class InjectedFault:
    """Machine-readable record of a single injected fault."""

    fault_type: str
    rule_id: str
    severity: str
    field: str
    description: str
    expected_value: Any
    injected_value: Any

    def to_dict(self) -> dict[str, Any]:
        """Serialize fault entry."""
        return asdict(self)


def _inject_share_sum_mismatch(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    owner = doc.owners[0]
    old_share = f"{owner.share_num}/{owner.share_den}"
    owner.share_num = owner.share_num + rng.choice([1, 2])
    if owner.share_num == owner.share_den:
        owner.share_num += 1
    new_share = f"{owner.share_num}/{owner.share_den}"
    return InjectedFault(
        fault_type="share_sum_mismatch",
        rule_id="R01",
        severity="high",
        field="owners[0].share",
        description="Owner share fractions do not sum to 1.",
        expected_value=old_share,
        injected_value=new_share,
    )


def _inject_area_mismatch(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    old_area = doc.total_area
    delta = round(rng.uniform(2.5, 9.5), 2)
    doc.total_area = round(old_area + delta, 2)
    return InjectedFault(
        fault_type="area_mismatch",
        rule_id="R02",
        severity="high",
        field="total_area",
        description="Declared total_area differs from sum of khasra parcel areas.",
        expected_value=old_area,
        injected_value=doc.total_area,
    )


def _inject_invalid_number_format(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    target_field = rng.choice(["khasra_no", "khewat_no"])
    if target_field == "khasra_no":
        old_val = doc.khasra_no
        new_val = f"KH#{rng.randint(10, 99)}-ERR"
        doc.khasra_no = new_val
    else:
        old_val = doc.khewat_no
        new_val = f"KW-{rng.randint(10, 99)}@"
        doc.khewat_no = new_val
    return InjectedFault(
        fault_type="invalid_number_format",
        rule_id="R03",
        severity="medium",
        field=target_field,
        description=f"{target_field} violates regional identifier regex.",
        expected_value=old_val,
        injected_value=new_val,
    )


def _inject_date_order_violation(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    if doc.doc_type == "mutation" and doc.mutation_date is not None:
        old_date = doc.mutation_date
        acq = date.fromisoformat(doc.acquisition_date)
        bad_date = (acq - timedelta(days=rng.randint(30, 365))).isoformat()
        doc.mutation_date = bad_date
        return InjectedFault(
            fault_type="date_order_violation",
            rule_id="R04",
            severity="high",
            field="mutation_date",
            description="Mutation date precedes acquisition date.",
            expected_value=old_date,
            injected_value=bad_date,
        )
    if doc.doc_type == "sale_deed" and doc.deed_date is not None:
        old_date = doc.deed_date
        bad_date = date(rng.randint(2028, 2032), rng.randint(1, 12), rng.randint(1, 28)).isoformat()
        doc.deed_date = bad_date
        return InjectedFault(
            fault_type="date_order_violation",
            rule_id="R07",
            severity="medium",
            field="deed_date",
            description="Deed date is set in the future.",
            expected_value=old_date,
            injected_value=bad_date,
        )
    old_acq = doc.acquisition_date
    bad_acq = date(rng.randint(2028, 2031), rng.randint(1, 12), rng.randint(1, 28)).isoformat()
    doc.acquisition_date = bad_acq
    return InjectedFault(
        fault_type="date_order_violation",
        rule_id="R07",
        severity="medium",
        field="acquisition_date",
        description="Acquisition date is set in the future.",
        expected_value=old_acq,
        injected_value=bad_acq,
    )


def _inject_chain_break(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    impostor = make_person(rng)
    if doc.doc_type == "sale_deed":
        old_seller = doc.seller_en
        while impostor.name_en == old_seller:
            impostor = make_person(rng)
        doc.seller_en = impostor.name_en
        doc.seller_display = impostor.display_name(doc.script)
        return InjectedFault(
            fault_type="chain_break",
            rule_id="R05",
            severity="high",
            field="seller",
            description="Seller in sale deed does not match prior owner of record.",
            expected_value=old_seller,
            injected_value=impostor.name_en,
        )
    old_prev = doc.previous_owner_en
    while impostor.name_en == old_prev:
        impostor = make_person(rng)
    doc.previous_owner_en = impostor.name_en
    doc.previous_owner_display = impostor.display_name(doc.script)
    return InjectedFault(
        fault_type="chain_break",
        rule_id="R05",
        severity="high",
        field="previous_owner",
        description="Previous owner in mutation does not match prior Jamabandi owner.",
        expected_value=old_prev,
        injected_value=impostor.name_en,
    )


def _inject_name_mismatch(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    if doc.doc_type == "sale_deed" and doc.seller_en is not None:
        old_name = doc.seller_en
        corrupted = f"Xyz{rng.randint(10, 99)} {old_name.split()[-1]}"
        doc.seller_en = corrupted
        doc.seller_display = corrupted
        return InjectedFault(
            fault_type="name_mismatch",
            rule_id="R09",
            severity="medium",
            field="seller",
            description="Seller name diverges across linked chain documents.",
            expected_value=old_name,
            injected_value=corrupted,
        )
    old_name = doc.owners[0].person.name_en
    corrupted = f"Altered-{rng.randint(10, 99)} {old_name.split()[-1]}"
    doc.owners[0].name_display = corrupted
    return InjectedFault(
        fault_type="name_mismatch",
        rule_id="R09",
        severity="medium",
        field="owners[0].name_raw",
        description="Owner name inconsistent across linked records.",
        expected_value=old_name,
        injected_value=corrupted,
    )


def _inject_duplicate_claim(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    conflicting = make_person(rng)
    claim = {
        "khasra_no": doc.khasra_no,
        "conflicting_owner": conflicting.name_en,
        "claimed_share": "1/1",
    }
    doc.extra_claims.append(claim)
    if doc.khasra_parcels:
        doc.khasra_parcels[0].remark = f"Disputed claim: {conflicting.display_name(doc.script)}"
    return InjectedFault(
        fault_type="duplicate_claim",
        rule_id="R06",
        severity="high",
        field="khasra_no",
        description="Conflicting overlapping owner claim recorded on the same khasra.",
        expected_value="single_consistent_owner_set",
        injected_value=claim,
    )


def _inject_overwritten_digits(doc: SyntheticDocument, rng: random.Random) -> InjectedFault:
    if rng.random() < 0.5:
        old_area = doc.total_area
        new_area = round(old_area + rng.uniform(1.0, 5.0), 2)
        doc.overwrite_field = "total_area"
        doc.overwrite_old_value = str(old_area)
        doc.total_area = new_area
        return InjectedFault(
            fault_type="overwritten_digits",
            rule_id="VISUAL",
            severity="medium",
            field="total_area",
            description=(
                "Declared total_area has struck-through and handwritten overwritten digits."
            ),
            expected_value=old_area,
            injected_value=new_area,
        )
    owner = doc.owners[0]
    old_share = f"{owner.share_num}/{owner.share_den}"
    owner.share_num += 1
    new_share = f"{owner.share_num}/{owner.share_den}"
    doc.overwrite_field = "share_0"
    doc.overwrite_old_value = old_share
    return InjectedFault(
        fault_type="overwritten_digits",
        rule_id="VISUAL",
        severity="medium",
        field="owners[0].share",
        description="Owner share fraction visually struck through and overwritten.",
        expected_value=old_share,
        injected_value=new_share,
    )


ALL_FAULT_TYPES = (
    "share_sum_mismatch",
    "area_mismatch",
    "invalid_number_format",
    "date_order_violation",
    "chain_break",
    "name_mismatch",
    "duplicate_claim",
    "overwritten_digits",
)


def inject_faults_for_chain(
    docs: list[SyntheticDocument],
    rng: random.Random,
    fault_probability: float = 0.55,
) -> dict[str, list[InjectedFault]]:
    """Inject faults deterministically into a subset of documents in a chain."""
    faults_by_doc: dict[str, list[InjectedFault]] = {doc.doc_id: [] for doc in docs}

    for doc in docs:
        if rng.random() >= fault_probability:
            continue

        candidates = [
            "share_sum_mismatch",
            "area_mismatch",
            "invalid_number_format",
            "date_order_violation",
            "name_mismatch",
            "duplicate_claim",
            "overwritten_digits",
        ]
        if doc.doc_type in ("mutation", "sale_deed"):
            candidates.append("chain_break")

        chosen = rng.choice(candidates)
        injector_map = {
            "share_sum_mismatch": _inject_share_sum_mismatch,
            "area_mismatch": _inject_area_mismatch,
            "invalid_number_format": _inject_invalid_number_format,
            "date_order_violation": _inject_date_order_violation,
            "chain_break": _inject_chain_break,
            "name_mismatch": _inject_name_mismatch,
            "duplicate_claim": _inject_duplicate_claim,
            "overwritten_digits": _inject_overwritten_digits,
        }
        fault = injector_map[chosen](doc, rng)
        faults_by_doc[doc.doc_id].append(fault)

    return faults_by_doc
