from __future__ import annotations

from typing import Any, cast

from app.graph.state import LandGraphState
from app.schemas.land_record import Field, LandRecord
from app.tools.date_parser import parse_date_deterministic
from app.tools.transliterate import transliterate_to_latin
from app.tools.unit_converter import convert_to_sqm, normalize_unit_name


class NormalizationAgent:
    """Agent 3: Deterministically transliterate names, parse dates, and convert units."""

    def __init__(self, unit_profile: str = "punjab_haryana") -> None:
        self.unit_profile = unit_profile

    def normalize_record(self, raw: LandRecord) -> LandRecord:
        """Return a canonical copy of raw LandRecord without mutating raw values."""
        canon = raw.model_copy(deep=True)

        # Normalize unit and compute area_sqm deterministically
        if canon.area_unit.value is not None:
            norm_unit = normalize_unit_name(canon.area_unit.value)
            canon.area_unit = Field[str](
                value=norm_unit,
                raw_text=raw.area_unit.raw_text or raw.area_unit.value,
                confidence=raw.area_unit.confidence,
                bbox=raw.area_unit.bbox,
            )
            if canon.total_area.value is not None:
                try:
                    sqm = convert_to_sqm(
                        canon.total_area.value,
                        norm_unit,
                        profile=self.unit_profile,
                    )
                    canon.area_sqm = Field[float](
                        value=sqm,
                        raw_text=str(canon.total_area.value),
                        confidence=min(canon.total_area.confidence, canon.area_unit.confidence),
                        bbox=canon.total_area.bbox,
                    )
                except ValueError:
                    pass

        # Transliterate owner names when English canonical name is absent
        for owner in canon.owners:
            if owner.name_raw.value is not None and owner.name_en.value is None:
                latin = transliterate_to_latin(owner.name_raw.value)
                if latin:
                    owner.name_en = Field[str](
                        value=latin,
                        raw_text=owner.name_raw.value,
                        confidence=owner.name_raw.confidence,
                        bbox=owner.name_raw.bbox,
                    )

        # Normalize date fields if raw_text was captured but value wasn't parsed
        for fname in ("mutation_date", "deed_date", "acquisition_date"):
            fld = getattr(canon, fname, None)
            if fld is not None and fld.value is None and fld.raw_text:
                parsed = parse_date_deterministic(fld.raw_text)
                if parsed is not None:
                    setattr(
                        canon,
                        fname,
                        Field(
                            value=parsed,
                            raw_text=fld.raw_text,
                            confidence=fld.confidence,
                            bbox=fld.bbox,
                        ),
                    )

        return canon

    def run(self, state: LandGraphState) -> LandGraphState:
        """Execute Normalization node on raw_record in state."""
        raw = state.get("raw_record")
        if raw is None:
            raise ValueError("NormalizationAgent requires raw_record in state.")

        updated: dict[str, Any] = dict(state)
        updated["canonical_record"] = self.normalize_record(raw)
        return cast(LandGraphState, updated)
