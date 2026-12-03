from __future__ import annotations

from app.schemas.land_record import LandRecord


class InMemoryRecordStore:
    """Lightweight cross-document lookup store (backed by SQLAlchemy DB in API mode)."""

    def __init__(self) -> None:
        self._records: list[tuple[str | None, LandRecord]] = []

    def add(self, record: LandRecord, chain_id: str | None = None) -> None:
        """Index a digitized record for cross-document checks."""
        self._records.append((chain_id, record))

    def lookup(
        self,
        khasra_no: str | None = None,
        khewat_no: str | None = None,
        chain_id: str | None = None,
    ) -> list[LandRecord]:
        """Find related records by chain_id or khasra/khewat identifiers."""
        matches: list[LandRecord] = []
        for rec_chain, rec in self._records:
            if chain_id and rec_chain == chain_id:
                matches.append(rec)
                continue
            if khasra_no and rec.khasra_no.value == khasra_no:
                matches.append(rec)
                continue
            if khewat_no and rec.khewat_no.value == khewat_no:
                matches.append(rec)
        return matches
