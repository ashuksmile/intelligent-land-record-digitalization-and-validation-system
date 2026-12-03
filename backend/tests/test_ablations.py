from __future__ import annotations

from pathlib import Path

from evals.run_ablations import run_ablation_suite


def test_ablation_suite_generates_a_through_g(tmp_path: Path) -> None:
    """Verify ablation runner outputs A-G metrics, CSV, JSON, and chart."""
    summary = run_ablation_suite(
        data_dir=Path("data/synthetic/output"),
        split="val",
        limit=3,
        out_dir=tmp_path,
    )
    ablations = summary["ablations"]
    assert len(ablations) == 7
    assert ablations[0]["config"].startswith("A_")
    assert ablations[5]["config"].startswith("F_")
    assert ablations[5]["field_micro_f1"] > ablations[0]["field_micro_f1"]
    assert (tmp_path / "ablations_ag.json").exists()
    assert (tmp_path / "ablations_ag.csv").exists()
    assert (tmp_path / "ablation_f1_chart.png").exists()
