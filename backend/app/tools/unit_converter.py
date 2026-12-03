from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

UNIT_ALIASES: dict[str, str] = {
    "sqm": "sqm",
    "sq_m": "sqm",
    "sq.m": "sqm",
    "sqft": "sqft",
    "acre": "acre",
    "acres": "acre",
    "hectare": "hectare",
    "hectares": "hectare",
    "kanal": "kanal",
    "कनाल": "kanal",
    "ਕਨਾਲ": "kanal",
    "marla": "marla",
    "मरला": "marla",
    "ਮਰਲਾ": "marla",
    "sarsai": "sarsai",
    "bigha": "bigha",
    "बीघा": "bigha",
    "ਬੀਘਾ": "bigha",
    "biswa": "biswa",
    "biswansi": "biswansi",
}


@lru_cache(maxsize=1)
def load_units_config(path: Path | None = None) -> dict[str, Any]:
    """Load unit conversion factors from config/units.yaml."""
    cfg_path = path or Path(__file__).resolve().parents[3] / "config" / "units.yaml"
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid units.yaml configuration.")
    return data


def normalize_unit_name(unit: str) -> str:
    """Normalize multilingual unit label to canonical key."""
    key = unit.strip().lower()
    return UNIT_ALIASES.get(key, key)


def convert_to_sqm(
    value: float,
    unit: str,
    profile: str | None = None,
) -> float:
    """Convert an area value into square meters deterministically."""
    cfg = load_units_config()
    canon_unit = normalize_unit_name(unit)
    standard: dict[str, float] = cfg.get("standard_units", {})
    if canon_unit in standard:
        return round(float(value) * float(standard[canon_unit]), 4)

    prof_name = profile or str(cfg.get("default_profile", "punjab_haryana"))
    profiles: dict[str, Any] = cfg.get("profiles", {})
    prof_units: dict[str, float] = profiles.get(prof_name, {}).get("units", {})
    if canon_unit in prof_units:
        return round(float(value) * float(prof_units[canon_unit]), 4)

    raise ValueError(f"Unsupported area unit '{unit}' for profile '{prof_name}'.")
