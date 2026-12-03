# Synthetic Land Record Dataset (`data/synthetic/`)

Strictly fictional, seeded synthetic land records for **Jamabandi / Fard**, **Mutation / Intkal**, and **Sale Deeds** in **English**, **Hindi (Devanagari)**, and **Punjabi (Gurmukhi)**.

## Output Structure

Running the generator creates:

```
data/synthetic/output/
├── manifest.json          # Dataset summary, seed, chain list, counts
├── splits.json            # Chain-grouped dev (60%) / val (20%) / test (20%) splits
└── <split>/
    └── <doc_id>/
        ├── image.png              # Rendered and augmented document image
        ├── ground_truth.json      # Canonical + raw fields, chain metadata, bbox hints
        └── injected_faults.json   # List of injected faults (empty list if clean)
```

## Fault Taxonomy

| Fault ID | Description | Mapped Rule |
|---|---|---|
| `share_sum_mismatch` | Owner share fractions do not sum to 1 | R01 |
| `area_mismatch` | Sum of khasra areas differs from declared total area | R02 |
| `invalid_number_format` | Khasra or khewat identifier violates regional regex | R03 |
| `date_order_violation` | Mutation/deed date precedes acquisition date or is in future | R04 / R07 |
| `chain_break` | Seller in sale deed does not match prior owner of record | R05 |
| `duplicate_claim` | Overlapping conflicting owners claim the same khasra | R06 |
| `name_mismatch` | Owner/seller name altered across linked chain records | R09 |
| `overwritten_digits` | Area or share digits visually overwritten on the scan | Visual/OCR |

## Reproducibility

```bash
python -m data.synthetic.generator.cli --seed 42 --chains 200 --out data/synthetic/output
```

200 linked chains × 3 documents per chain = **600 documents**, grouped by `chain_id` into `dev` (120 chains / 360 docs), `val` (40 chains / 120 docs), and `test` (40 chains / 120 docs) with zero chain leakage across splits.
