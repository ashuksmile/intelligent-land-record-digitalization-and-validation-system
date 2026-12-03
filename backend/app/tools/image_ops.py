from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import fitz
import numpy as np
from PIL import Image

from app.graph.state import PageInfo
from app.schemas.land_record import BBox


def compute_quality_score(image_bgr: np.ndarray[Any, Any]) -> float:
    """Compute a deterministic [0, 1] scan quality score from sharpness and contrast."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharpness = min(lap_var / 500.0, 1.0)
    contrast = min(float(gray.std()) / 64.0, 1.0)
    score = 0.65 * sharpness + 0.35 * contrast
    return round(max(0.0, min(1.0, score)), 4)


def deskew_image(image_bgr: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    """Deskew an image slightly when dominant text/border skew exceeds 0.4 degrees."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    inv = cv2.bitwise_not(gray)
    _, thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 50:
        return image_bgr

    angle = float(cv2.minAreaRect(coords)[-1])
    angle = -(90.0 + angle) if angle < -45.0 else -angle

    if abs(angle) < 0.4 or abs(angle) > 10.0:
        return image_bgr

    h, w = image_bgr.shape[:2]
    mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
    rotated: np.ndarray[Any, Any] = cv2.warpAffine(
        image_bgr,
        mat,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return rotated


def _enhance_image(image_bgr: np.ndarray[Any, Any], strong_denoise: bool) -> np.ndarray[Any, Any]:
    deskewed = deskew_image(image_bgr)
    if strong_denoise:
        denoised = cv2.fastNlMeansDenoisingColored(deskewed, None, 8, 8, 7, 21)
        lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
        l_chan, a_chan, b_chan = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_eq = clahe.apply(l_chan)
        merged = cv2.merge((l_eq, a_chan, b_chan))
        result: np.ndarray[Any, Any] = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)
        return result
    filtered: np.ndarray[Any, Any] = cv2.bilateralFilter(
        deskewed, d=5, sigmaColor=35, sigmaSpace=35
    )
    return filtered


def preprocess_document(
    input_path: Path,
    out_dir: Path,
    strong_denoise: bool = False,
) -> list[PageInfo]:
    """Render PDF or load image, deskew/denoise, score quality, and save PNG pages."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_pages: list[np.ndarray[Any, Any]] = []

    if input_path.suffix.lower() == ".pdf":
        with fitz.open(str(input_path)) as doc:
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width, pix.n
                )
                if pix.n == 4:
                    bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                elif pix.n == 3:
                    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                else:
                    bgr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
                raw_pages.append(bgr)
    else:
        pil_img = Image.open(input_path).convert("RGB")
        bgr = cv2.cvtColor(np.array(pil_img, dtype=np.uint8), cv2.COLOR_RGB2BGR)
        raw_pages.append(bgr)

    pages: list[PageInfo] = []
    for idx, bgr in enumerate(raw_pages, start=1):
        processed = _enhance_image(bgr, strong_denoise=strong_denoise)
        quality = compute_quality_score(processed)
        out_path = out_dir / f"{input_path.stem}_page_{idx}.png"
        cv2.imwrite(str(out_path), processed)
        h, w = processed.shape[:2]
        pages.append(
            PageInfo(
                page_num=idx,
                image_path=str(out_path),
                width=w,
                height=h,
                quality_score=quality,
                reprocessed=strong_denoise,
            )
        )
    return pages


def image_region_crop(
    image_path: Path,
    bbox: BBox,
    out_path: Path | None = None,
    padding: float = 0.02,
) -> Path:
    """Crop a normalized [0, 1] bounding box region from a page image."""
    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    x1 = max(0, int((bbox.x1 - padding) * w))
    y1 = max(0, int((bbox.y1 - padding) * h))
    x2 = min(w, int((bbox.x2 + padding) * w))
    y2 = min(h, int((bbox.y2 + padding) * h))
    if x2 <= x1:
        x2 = min(w, x1 + 10)
    if y2 <= y1:
        y2 = min(h, y1 + 10)

    cropped = img.crop((x1, y1, x2, y2))
    target = out_path or image_path.with_name(f"{image_path.stem}_crop.png")
    cropped.save(target, format="PNG")
    return target
