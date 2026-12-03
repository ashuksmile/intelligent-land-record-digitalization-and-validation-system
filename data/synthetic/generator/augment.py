from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

DEGRADATION_LEVELS = ("clean", "light", "medium", "heavy")


def apply_augmentations(
    image: Image.Image,
    level: str,
    rng: np.random.Generator,
) -> Image.Image:
    """Apply deterministic scan degradations (skew, blur, shadows, folds, stains, JPEG)."""
    if level == "clean":
        return image

    img = image.convert("RGB")
    arr: np.ndarray[Any, Any] = np.array(img, dtype=np.uint8)
    h, w = arr.shape[:2]

    # 1. Rotation / skew
    max_angle = {"light": 1.2, "medium": 2.4, "heavy": 3.8}[level]
    angle = float(rng.uniform(-max_angle, max_angle))
    center = (w / 2.0, h / 2.0)
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    arr = cv2.warpAffine(
        arr,
        rot_mat,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(248, 245, 236),
    )

    # 2. Uneven shadow / illumination gradient
    if level in ("medium", "heavy"):
        x_grad = np.linspace(float(rng.uniform(0.75, 0.95)), 1.0, w, dtype=np.float32)
        if rng.random() < 0.5:
            x_grad = x_grad[::-1]
        y_grad = np.linspace(1.0, float(rng.uniform(0.78, 0.96)), h, dtype=np.float32)
        shadow = np.outer(y_grad, x_grad)[:, :, None]
        arr = np.clip(arr.astype(np.float32) * shadow, 0, 255).astype(np.uint8)

    # 3. Gaussian blur
    if level in ("medium", "heavy"):
        ksize = 3 if level == "medium" else 5
        arr = cv2.GaussianBlur(arr, (ksize, ksize), sigmaX=0.6 if level == "medium" else 1.1)

    # 4. Crease / fold line + ink stain on medium/heavy
    pil_img = Image.fromarray(arr)
    draw = ImageDraw.Draw(pil_img, "RGBA")
    if level in ("medium", "heavy"):
        fold_y = int(rng.integers(int(h * 0.25), int(h * 0.75)))
        draw.line(
            [(0, fold_y), (w, fold_y + int(rng.integers(-12, 12)))],
            fill=(110, 100, 90, 55),
            width=2,
        )

    if level == "heavy":
        sx = int(rng.integers(int(w * 0.1), int(w * 0.85)))
        sy = int(rng.integers(int(h * 0.1), int(h * 0.85)))
        sr = int(rng.integers(18, 42))
        draw.ellipse([(sx - sr, sy - sr), (sx + sr, sy + sr)], fill=(165, 130, 85, 45))
        # Partial corner occlusion
        if rng.random() < 0.5:
            draw.polygon([(0, 0), (int(w * 0.08), 0), (0, int(h * 0.06))], fill=(40, 40, 40, 220))

    # 5. Low contrast adjustment
    if level in ("medium", "heavy"):
        factor = 0.88 if level == "medium" else 0.74
        pil_img = ImageEnhance.Contrast(pil_img).enhance(factor)

    # 6. Speckle noise
    arr = np.array(pil_img, dtype=np.int16)
    noise_sigma = {"light": 3.0, "medium": 6.0, "heavy": 11.0}[level]
    noise = rng.normal(0.0, noise_sigma, size=arr.shape).astype(np.int16)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)

    # 7. JPEG compression artifacts via OpenCV memory buffer
    jpeg_quality = {"light": 82, "medium": 65, "heavy": 45}[level]
    ok, buf = cv2.imencode(
        ".jpg", cv2.cvtColor(arr, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality]
    )
    if ok:
        decoded = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if decoded is not None:
            arr = cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)

    return Image.fromarray(arr)
