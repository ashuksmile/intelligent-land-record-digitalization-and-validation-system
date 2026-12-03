from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rapidocr_onnxruntime import RapidOCR

UNIT_ALIAS_MAP: dict[str, str] = {
    "kanal": "kanal",
    "कनाल": "kanal",
    "ਕਨਾਲ": "kanal",
    "marla": "marla",
    "मरला": "marla",
    "ਮਰਲਾ": "marla",
    "bigha": "bigha",
    "बीघा": "bigha",
    "ਬੀਘਾ": "bigha",
    "acre": "acre",
    "hectare": "hectare",
}

_OCR_SINGLETON: RapidOCR | None = None


@dataclass(frozen=True)
class OcrLine:
    """Single recognized OCR line with confidence and quadrilateral polygon."""

    text: str
    confidence: float
    box: list[list[float]] | None = None


def get_ocr_engine() -> RapidOCR:
    """Return lazily initialized RapidOCR engine."""
    global _OCR_SINGLETON
    if _OCR_SINGLETON is None:
        _OCR_SINGLETON = RapidOCR()
    return _OCR_SINGLETON


def run_ocr(image_path: Path) -> list[OcrLine]:
    """Run RapidOCR on a scan image and return recognized lines."""
    engine = get_ocr_engine()
    result, _ = engine(str(image_path))
    if not result:
        return []
    lines: list[OcrLine] = []
    for item in result:
        box, text, score = item[0], str(item[1]), float(item[2])
        lines.append(
            OcrLine(
                text=text,
                confidence=score,
                box=[[float(pt[0]), float(pt[1])] for pt in box],
            )
        )
    return lines


def _classify_doc_type(full_text: str) -> str | None:
    lower = full_text.lower()
    if any(tok in lower for tok in ("jamabandi", "fard", "जमाबंदी", "फर्द", "ਜਮਾਂਬੰਦੀ", "ਫਰਦ")):
        return "jamabandi"
    if any(tok in lower for tok in ("mutation", "intkal", "इंतकाल", "दाखिल", "ਇੰਤਕਾਲ")):
        return "mutation"
    if any(tok in lower for tok in ("sale deed", "conveyance", "विक्रय", "बैनामा", "ਬੈਨਾਮਾ")):
        return "sale_deed"
    return None


def _match_next_line_value(
    lines: list[OcrLine],
    label_patterns: tuple[str, ...],
) -> str | None:
    for idx, line in enumerate(lines):
        norm = line.text.strip().lower()
        for pat in label_patterns:
            if pat in norm:
                # Check inline separator like "State: Punjab"
                after = re.split(r"[:\-]", line.text, maxsplit=1)
                if len(after) == 2 and after[1].strip():
                    return after[1].strip()
                if idx + 1 < len(lines):
                    candidate = lines[idx + 1].text.strip()
                    if candidate:
                        return candidate
    return None


def extract_with_regex(
    image_path: Path,
    ocr_lines: list[OcrLine] | None = None,
) -> dict[str, Any]:
    """Baseline OCR + regex structured extractor for land record scans."""
    lines = ocr_lines if ocr_lines is not None else run_ocr(image_path)
    full_text = "\n".join(line.text for line in lines)

    doc_type = _classify_doc_type(full_text)
    state = _match_next_line_value(lines, ("state", "राज्य", "ਰਾਜ"))
    district = _match_next_line_value(lines, ("district", "जिला", "ਜ਼ਿਲ੍ਹਾ"))
    tehsil = _match_next_line_value(lines, ("tehsil", "तहसील", "ਤਹਿਸੀਲ"))
    village = _match_next_line_value(lines, ("village", "ग्राम", "ਪਿੰਡ"))

    khewat_match = re.search(
        r"(?:khewat\s*no\.?|खेवट\s*संख्या|ਖੇਵਟ\s*ਨੰਬਰ)[:\s]*([0-9A-Za-z/#@-]+)",
        full_text,
        re.IGNORECASE,
    )
    khewat_no = (
        khewat_match.group(1)
        if khewat_match
        else _match_next_line_value(lines, ("khewat", "खेवट", "ਖੇਵਟ"))
    )

    khasra_match = re.search(
        r"(?:khasra\s*no\.?|खसरा\s*संख्या|ਖਸਰਾ\s*ਨੰਬਰ)[:\s]*([0-9A-Za-z/#@-]+)",
        full_text,
        re.IGNORECASE,
    )
    khasra_no = (
        khasra_match.group(1)
        if khasra_match
        else _match_next_line_value(lines, ("khasra", "खसरा", "ਖਸਰਾ"))
    )

    area_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(kanal|marla|bigha|acre|hectare|कनाल|मरला|बीघा|ਕਨਾਲ|ਮਰਲਾ|ਬੀਘਾ)",
        full_text,
        re.IGNORECASE,
    )
    total_area: float | None = float(area_match.group(1)) if area_match else None
    area_unit: str | None = UNIT_ALIAS_MAP.get(area_match.group(2).lower()) if area_match else None

    dates = re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", full_text)
    acquisition_date = dates[0] if dates else None

    mut_match = re.search(r"\b(M-\d{3,6})\b", full_text)
    mutation_no = mut_match.group(1) if mut_match else None
    mutation_date = (
        _match_next_line_value(lines, ("mutation date", "इंतकाल तिथि", "ਇੰਤਕਾਲ ਮਿਤੀ"))
        if doc_type == "mutation"
        else None
    )
    if doc_type == "mutation" and mutation_date is None and len(dates) >= 2:
        mutation_date = dates[1]

    deed_match = re.search(r"\b(SD-\d{4,6})\b", full_text)
    deed_no = deed_match.group(1) if deed_match else None
    deed_date = (
        _match_next_line_value(lines, ("deed date", "विलेख तिथि", "ਦਸਤਾਵੇਜ਼ ਮਿਤੀ"))
        if doc_type == "sale_deed"
        else None
    )
    if doc_type == "sale_deed" and deed_date is None and dates:
        deed_date = dates[0]

    seller = (
        _match_next_line_value(lines, ("seller", "विक्रेता", "ਵੇਚਣ ਵਾਲਾ"))
        if doc_type == "sale_deed"
        else None
    )
    buyer = (
        _match_next_line_value(lines, ("buyer", "क्रेता", "ਖਰੀਦਦਾਰ"))
        if doc_type == "sale_deed"
        else None
    )

    shares = [
        {"share_num": int(n), "share_den": int(d)}
        for n, d in re.findall(r"(?<![0-9/])\b(\d{1,2})/(\d{1,2})\b(?![0-9/])", full_text)
    ]

    return {
        "fields": {
            "doc_type": doc_type,
            "state": state,
            "district": district,
            "tehsil": tehsil,
            "village": village,
            "khewat_no": khewat_no,
            "khasra_no": khasra_no,
            "total_area": total_area,
            "area_unit": area_unit,
            "acquisition_date": acquisition_date,
            "mutation_no": mutation_no,
            "mutation_date": mutation_date,
            "deed_no": deed_no,
            "deed_date": deed_date,
            "seller": seller,
            "buyer": buyer,
            "shares": shares,
        },
        "raw_text": full_text,
        "num_ocr_lines": len(lines),
    }
