from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from data.synthetic.generator.augment import DEGRADATION_LEVELS, apply_augmentations
from data.synthetic.generator.chains import generate_chain
from data.synthetic.generator.faults import inject_faults_for_chain
from data.synthetic.generator.render import (
    PlaywrightRenderer,
    create_jinja_env,
    render_document_html,
)


def _assign_splits(num_chains: int, rng: random.Random) -> dict[str, str]:
    """Assign each chain_id to dev (60%), val (20%), or test (20%) with zero leakage."""
    indices = list(range(num_chains))
    rng.shuffle(indices)
    n_dev = int(round(num_chains * 0.6))
    n_val = int(round(num_chains * 0.2))

    split_map: dict[str, str] = {}
    for pos, chain_idx in enumerate(indices):
        chain_id = f"chain_{chain_idx:04d}"
        if pos < n_dev:
            split_map[chain_id] = "dev"
        elif pos < n_dev + n_val:
            split_map[chain_id] = "val"
        else:
            split_map[chain_id] = "test"
    return split_map


def generate_dataset(
    out_dir: Path,
    chains: int = 200,
    seed: int = 42,
    fault_probability: float = 0.55,
) -> dict[str, Any]:
    """Generate a reproducible synthetic land record dataset with faults and splits."""
    py_rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    split_by_chain = _assign_splits(chains, py_rng)
    jinja_env = create_jinja_env()

    doc_type_counts: Counter[str] = Counter()
    script_counts: Counter[str] = Counter()
    fault_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    degradation_counts: Counter[str] = Counter()
    documents_index: list[dict[str, Any]] = []

    with PlaywrightRenderer() as renderer:
        for chain_idx in range(chains):
            if (chain_idx + 1) % 25 == 0 or chain_idx + 1 == chains:
                print(f"Generating chain {chain_idx + 1}/{chains}...", flush=True)
            chain_docs = generate_chain(chain_idx, py_rng)
            faults_by_doc = inject_faults_for_chain(
                chain_docs, py_rng, fault_probability=fault_probability
            )
            chain_id = chain_docs[0].chain_id
            split = split_by_chain[chain_id]

            for doc in chain_docs:
                degradation = py_rng.choices(
                    DEGRADATION_LEVELS,
                    weights=[0.20, 0.35, 0.30, 0.15],
                    k=1,
                )[0]
                html = render_document_html(doc, env=jinja_env)
                clean_img, bboxes = renderer.render_png(html)
                aug_img = apply_augmentations(clean_img, degradation, np_rng)

                doc_dir = out_dir / split / doc.doc_id
                doc_dir.mkdir(parents=True, exist_ok=True)

                aug_img.save(doc_dir / "image.png", format="PNG")

                gt = doc.to_ground_truth(split=split, degradation_level=degradation)
                gt["bboxes"] = bboxes
                (doc_dir / "ground_truth.json").write_text(
                    json.dumps(gt, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )

                doc_faults = [f.to_dict() for f in faults_by_doc[doc.doc_id]]
                (doc_dir / "injected_faults.json").write_text(
                    json.dumps(doc_faults, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )

                doc_type_counts[doc.doc_type] += 1
                script_counts[doc.script] += 1
                split_counts[split] += 1
                degradation_counts[degradation] += 1
                for fault in doc_faults:
                    fault_counts[str(fault["fault_type"])] += 1

                documents_index.append(
                    {
                        "doc_id": doc.doc_id,
                        "chain_id": doc.chain_id,
                        "split": split,
                        "doc_type": doc.doc_type,
                        "script": doc.script,
                        "degradation_level": degradation,
                        "num_faults": len(doc_faults),
                        "path": f"{split}/{doc.doc_id}",
                    }
                )

    splits_payload: dict[str, list[str]] = {"dev": [], "val": [], "test": []}
    for chain_id, split_name in sorted(split_by_chain.items()):
        splits_payload[split_name].append(chain_id)

    (out_dir / "splits.json").write_text(
        json.dumps(splits_payload, indent=2),
        encoding="utf-8",
    )

    manifest = {
        "seed": seed,
        "chains": chains,
        "total_documents": len(documents_index),
        "fault_probability": fault_probability,
        "counts_by_split": dict(split_counts),
        "counts_by_doc_type": dict(doc_type_counts),
        "counts_by_script": dict(script_counts),
        "counts_by_degradation": dict(degradation_counts),
        "counts_by_fault": dict(fault_counts),
        "documents": documents_index,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for synthetic dataset generation."""
    parser = argparse.ArgumentParser(
        description="Generate reproducible synthetic land record dataset."
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument(
        "--chains",
        type=int,
        default=200,
        help="Number of 3-document chains to generate (200 chains = 600 docs).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/synthetic/output"),
        help="Output directory for generated dataset.",
    )
    parser.add_argument(
        "--fault-prob",
        type=float,
        default=0.55,
        help="Per-document fault injection probability.",
    )
    return parser.parse_args()


def main() -> None:
    """CLI entry point."""
    args = parse_args()
    manifest = generate_dataset(
        out_dir=args.out,
        chains=args.chains,
        seed=args.seed,
        fault_probability=args.fault_prob,
    )
    print(
        f"Generated {manifest['total_documents']} documents across "
        f"{manifest['chains']} chains in {args.out} "
        f"(splits={manifest['counts_by_split']})."
    )


if __name__ == "__main__":
    main()
