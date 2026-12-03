from __future__ import annotations

from datetime import date
from pathlib import Path

from app.agents.normalization import NormalizationAgent
from app.schemas.land_record import (
    Field,
    KhasraParcelItem,
    LandRecord,
    OwnerShare,
    absent_field,
)
from app.tools.date_parser import parse_date_deterministic
from app.tools.rule_engine import run_deterministic_rules
from app.tools.transliterate import fuzzy_name_match, transliterate_to_latin
from app.tools.unit_converter import convert_to_sqm
from evals.run_phase5_eval import evaluate_rule_engine_on_split


def _sample_record(share_nums: tuple[int, int] = (1, 1)) -> LandRecord:
    return LandRecord(
        doc_type="jamabandi",
        state=Field[str](value="Punjab (Sample)", confidence=0.98),
        district=Field[str](value="Suryapur", confidence=0.98),
        tehsil=Field[str](value="Tejpur", confidence=0.98),
        village=Field[str](value="Rampura", confidence=0.98),
        khasra_no=Field[str](value="64/8", confidence=0.98),
        khewat_no=Field[str](value="418", confidence=0.98),
        total_area=Field[float](value=4.0, confidence=0.98),
        area_unit=Field[str](value="कनाल", confidence=0.98),
        area_sqm=Field[float](value=0.0, confidence=0.5),
        owners=[
            OwnerShare(
                name_raw=Field[str](value="आरव शर्मा", confidence=0.95),
                name_en=Field[str](value=None, confidence=0.0, null_reason="absent"),
                father_or_spouse=Field[str](value="प्रकाश शर्मा", confidence=0.95),
                share_num=Field[int](value=share_nums[0], confidence=0.95),
                share_den=Field[int](value=2, confidence=0.95),
            ),
            OwnerShare(
                name_raw=Field[str](value="मीरा गिल", confidence=0.95),
                name_en=Field[str](value=None, confidence=0.0, null_reason="absent"),
                father_or_spouse=Field[str](value="हरप्रीत गिल", confidence=0.95),
                share_num=Field[int](value=share_nums[1], confidence=0.95),
                share_den=Field[int](value=2, confidence=0.95),
            ),
        ],
        mutation_no=absent_field(),
        mutation_date=absent_field(),
        seller=absent_field(),
        buyer=absent_field(),
        deed_date=absent_field(),
        acquisition_date=Field[date](value=date(2020, 1, 15), confidence=0.98),
        khasra_parcels=[
            KhasraParcelItem(
                khasra_no=Field[str](value="64/8", confidence=0.98),
                area=Field[float](value=4.0, confidence=0.98),
            )
        ],
    )


def test_transliteration_unit_and_date_tools() -> None:
    """Verify deterministic transliteration, fuzzy matching, unit conversion, and date parser."""
    latin = transliterate_to_latin("आरव शर्मा")
    assert "A" in latin or "a" in latin.lower()
    ok, score = fuzzy_name_match("आरव शर्मा", "Aarav Sharma", threshold=75.0)
    assert ok and score >= 75.0

    sqm = convert_to_sqm(2.0, "कनाल")
    assert abs(sqm - 1011.7141) < 0.01

    assert parse_date_deterministic("15/08/2021") == date(2021, 8, 15)
    assert parse_date_deterministic("२०२१-०८-१५") == date(2021, 8, 15)


def test_normalization_and_rules_detect_faults() -> None:
    """Verify NormalizationAgent and deterministic rules R01-R09."""
    agent = NormalizationAgent()
    clean_canon = agent.normalize_record(_sample_record((1, 1)))
    assert clean_canon.area_unit.value == "kanal"
    assert clean_canon.area_sqm.value is not None and clean_canon.area_sqm.value > 2000.0
    assert clean_canon.owners[0].name_en.value is not None
    assert run_deterministic_rules(clean_canon, reference_date=date(2026, 12, 31)) == []

    bad_rec = _sample_record((2, 1))  # 2/2 + 1/2 = 3/2 != 1
    bad_canon = agent.normalize_record(bad_rec)
    issues = run_deterministic_rules(bad_canon, reference_date=date(2026, 12, 31))
    assert any(iss.rule_id == "R01" for iss in issues)


def test_phase5_rules_meet_95_percent_recall_on_dev(tmp_path: Path) -> None:
    """Verify >=95% recall on rule-detectable injected faults on dev split."""
    res = evaluate_rule_engine_on_split(
        data_dir=Path("data/synthetic/output"),
        split="dev",
        out_dir=tmp_path,
    )
    assert float(res["micro"]["recall"]) >= 0.95
