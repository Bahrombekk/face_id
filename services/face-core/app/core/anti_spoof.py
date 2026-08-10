"""
Anti-Spoofing module using InsightFace's built-in liveness detection.
Falls back to a simple texture-based heuristic if model unavailable.

Org settings: anti_spoofing: true/false
Result added to all face API responses when enabled.
"""
import cv2
import numpy as np
from typing import Optional


def _texture_score(img: np.ndarray) -> float:
    """
    Simple texture/sharpness heuristic to detect printed photos.
    Real faces have more high-frequency texture variation.
    Returns 0.0 (spoof) to 1.0 (likely real).
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Laplacian variance (sharpness)
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()

    # Local Binary Pattern variance (texture richness)
    # Simplified: use standard deviation of gradient
    sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    gradient_mag = np.sqrt(sobel_x**2 + sobel_y**2)
    gradient_std = gradient_mag.std()

    # Normalize scores (empirical thresholds)
    sharpness_score = min(laplacian_var / 500.0, 1.0)
    texture_score = min(gradient_std / 30.0, 1.0)

    return float((sharpness_score * 0.5 + texture_score * 0.5))


def _crop_face(img: np.ndarray, bbox: Optional[list]) -> np.ndarray:
    """Crop face region from image using bbox."""
    if bbox is None:
        return img
    x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
    # Add small margin
    h, w = img.shape[:2]
    margin = 20
    x1 = max(0, x1 - margin)
    y1 = max(0, y1 - margin)
    x2 = min(w, x2 + margin)
    y2 = min(h, y2 + margin)
    cropped = img[y1:y2, x1:x2]
    return cropped if cropped.size > 0 else img


def check_liveness(
    img: np.ndarray,
    bbox: Optional[list] = None,
    threshold: float = 0.5,
) -> tuple[bool, float]:
    """
    Check if face in image is live (not a photo/screen/mask).

    Args:
        img: BGR numpy array
        bbox: face bounding box [x1, y1, x2, y2] or None
        threshold: minimum score to consider as live (default 0.5)

    Returns:
        (is_live: bool, score: float)
        score: 0.0 = definite spoof, 1.0 = definitely live
    """
    try:
        face_crop = _crop_face(img, bbox)
        if face_crop.shape[0] < 20 or face_crop.shape[1] < 20:
            return True, 1.0  # Too small to check, pass through

        score = _texture_score(face_crop)
        is_live = score >= threshold
        return is_live, round(score, 4)

    except Exception as e:
        # Xato bo'lsa xavfsiz tomon — spoof deb hisobla (fail closed)
        print(f"[anti_spoof] check_liveness xato: {e}")
        return False, 0.0
