from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.schemas.land_record import BBox, LandRecord
from app.tools.date_parser import parse_date_deterministic
from app.tools.image_ops import image_region_crop
from app.tools.legal_rag import legal_rag_search
from app.tools.rule_engine import run_deterministic_rules
from app.tools.transliterate import fuzzy_name_match, transliterate_to_latin
from app.tools.unit_converter import convert_to_sqm

mcp = FastMCP("land-record-tools")


@mcp.tool()
def tool_unit_converter(value: float, unit: str, profile: str = "punjab_haryana") -> float:
    """Convert a regional land area value to square meters."""
    return float(convert_to_sqm(value=value, unit=unit, profile=profile))


@mcp.tool()
def tool_transliterate(text: str) -> str:
    """Transliterate Devanagari or Gurmukhi text to Latin."""
    return str(transliterate_to_latin(text))


@mcp.tool()
def tool_fuzzy_name_match(name_a: str, name_b: str, threshold: float = 85.0) -> dict[str, Any]:
    """Compare two names across scripts using transliteration + RapidFuzz."""
    matched, score = fuzzy_name_match(name_a, name_b, threshold=threshold)
    return {"matched": matched, "score": score}


@mcp.tool()
def tool_date_parser(raw_date: str) -> str | None:
    """Parse a date string (including Indic digits) to ISO YYYY-MM-DD."""
    parsed = parse_date_deterministic(raw_date)
    return parsed.isoformat() if parsed else None


@mcp.tool()
def tool_legal_rag_search(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Search legal and format knowledge base passages."""
    return [
        {
            "chunk_id": p.chunk_id,
            "source": p.source,
            "heading": p.heading,
            "text": p.text,
            "score": p.score,
        }
        for p in legal_rag_search(query, top_k=top_k)
    ]


@mcp.tool()
def tool_rule_engine(record_json: str) -> list[dict[str, Any]]:
    """Run deterministic validation rules R01-R09 on a LandRecord JSON payload."""
    rec = LandRecord.model_validate_json(record_json)
    return [iss.model_dump() for iss in run_deterministic_rules(rec)]


@mcp.tool()
def tool_image_region_crop(
    image_path: str,
    page: int,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> str:
    """Crop a normalized bounding box region from a scanned page."""
    out = image_region_crop(
        Path(image_path),
        BBox(page=page, x1=x1, y1=y1, x2=x2, y2=y2),
    )
    return str(out)
