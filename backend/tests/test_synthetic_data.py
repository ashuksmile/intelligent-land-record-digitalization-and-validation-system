from __future__ import annotations

import json
import random
import re
from datetime import date
from fractions import Fraction
from pathlib import Path

from data.synthetic.generator.chains import generate_chain
from data.synthetic.generator.cli import generate_dataset
from data.synthetic.generator.faults import ALL_FAULT_TYPES, inject_faults_for_chain


def test_clean_chain_invariants() -> None:
    """Clean generated chains satisfy share-sum=1, area equality, and date ordering."""
    rng = random.Random(123)
    for idx in range(10):
        docs = generate_chain(idx, rng)
        assert len(docs) == 3
        assert [d.doc_type for d in docs] == ["jamabandi", "mutation", "sale_deed"]

        for doc in docs:
            share_sum = sum(Fraction(o.share_num, o.share_den) for o in doc.owners)
            assert share_sum == Fraction(1, 1)

            parcel_sum = round(sum(p.area for p in doc.khasra_parcels), 2)
            assert abs(parcel_sum - doc.total_area) < 1e-6

            assert re.match(r"^[0-9]{1,4}(/[0-9]{1,4})?(/[0-9]{1,4})?$", doc.khasra_no)
            assert re.match(r"^[0-9]{1,5}(/[0-9]{1,4})?$", doc.khewat_no)

        jam, mut, deed = docs
        assert mut.mutation_date is not None
        assert deed.deed_date is not None
        assert date.fromisoformat(jam.acquisition_date) <= date.fromisoformat(mut.mutation_date)
        assert date.fromisoformat(mut.mutation_date) <= date.fromisoformat(deed.deed_date)
        assert mut.previous_owner_en == jam.owners[0].person.name_en
        assert deed.seller_en == mut.owners[0].person.name_en


def test_fault_injector_covers_all_fault_types() -> None:
    """Fault injection hits all 8 specified fault types across a seeded batch."""
    rng = random.Random(77)
    seen_faults: set[str] = set()
    for idx in range(80):
        docs = generate_chain(idx, rng)
        faults_by_doc = inject_faults_for_chain(docs, rng, fault_probability=0.8)
        for doc in docs:
            for fault in faults_by_doc[doc.doc_id]:
                seen_faults.add(fault.fault_type)
                if fault.fault_type == "share_sum_mismatch":
                    share_sum = sum(Fraction(o.share_num, o.share_den) for o in doc.owners)
                    assert share_sum != Fraction(1, 1)
                elif fault.fault_type == "area_mismatch":
                    parcel_sum = round(sum(p.area for p in doc.khasra_parcels), 2)
                    assert abs(parcel_sum - doc.total_area) > 0.5

    assert set(ALL_FAULT_TYPES).issubset(seen_faults)


def test_generate_dataset_reproducible_and_leak_free(tmp_path: Path) -> None:
    """Two runs with the same seed produce identical JSON and chain-isolated splits."""
    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"

    manifest_a = generate_dataset(out_dir=out_a, chains=10, seed=42, fault_probability=0.6)
    manifest_b = generate_dataset(out_dir=out_b, chains=10, seed=42, fault_probability=0.6)

    assert manifest_a["total_documents"] == 30
    assert manifest_a["documents"] == manifest_b["documents"]

    splits = json.loads((out_a / "splits.json").read_text(encoding="utf-8"))
    dev_set, val_set, test_set = set(splits["dev"]), set(splits["val"]), set(splits["test"])
    assert len(dev_set) == 6
    assert len(val_set) == 2
    assert len(test_set) == 2
    assert dev_set.isdisjoint(val_set)
    assert dev_set.isdisjoint(test_set)
    assert val_set.isdisjoint(test_set)

    for entry in manifest_a["documents"]:
        doc_path = out_a / entry["path"]
        assert (doc_path / "image.png").exists()
        assert (doc_path / "ground_truth.json").exists()
        assert (doc_path / "injected_faults.json").exists()
        gt_a = (doc_path / "ground_truth.json").read_text(encoding="utf-8")
        gt_b = (out_b / entry["path"] / "ground_truth.json").read_text(encoding="utf-8")
        assert gt_a == gt_b
