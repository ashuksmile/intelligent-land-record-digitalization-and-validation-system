from __future__ import annotations

from datetime import date, datetime

_INDIC_DIGITS = str.maketrans("०१२३४५६७८९੦੧੨੩੪੫੬੭੮੯", "01234567890123456789")
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y")


def parse_date_deterministic(raw: str | date | None) -> date | None:
    """Parse ASCII or Indic-numeral date strings deterministically."""
    if raw is None:
        return None
    if isinstance(raw, date):
        return raw
    cleaned = raw.strip().translate(_INDIC_DIGITS)
    if not cleaned:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None
