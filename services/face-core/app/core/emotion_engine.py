import tempfile
import os
import cv2
import numpy as np


def analyze_emotion_from_image_bgr(img_bgr: np.ndarray) -> dict:
    """
    Analyze emotion from a BGR numpy image.
    Returns {"dominant_emotion": str, "emotion": {str: float}}.
    """
    from deepface import DeepFace

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        cv2.imwrite(tmp.name, img_bgr)
        tmp_path = tmp.name

    try:
        result = DeepFace.analyze(
            img_path=tmp_path,
            actions=["emotion"],
            enforce_detection=False,
        )
    finally:
        os.remove(tmp_path)

    r = result[0] if isinstance(result, list) else result

    emotions = {k: round(float(v), 2) for k, v in r["emotion"].items()}
    dominant = max(emotions, key=emotions.get)

    # If dominant is sad/angry but very close to neutral → use neutral
    neutral_val = emotions.get("neutral", 0)
    if dominant in ("sad", "angry") and abs(emotions[dominant] - neutral_val) < 20:
        dominant = "neutral"

    return {"dominant_emotion": dominant, "emotion": emotions}
