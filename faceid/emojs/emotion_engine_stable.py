from deepface import DeepFace

def analyze_emotion_from_image(image_path: str) -> dict:
    result = DeepFace.analyze(
        img_path=image_path,
        actions=["emotion"],
        enforce_detection=False
    )

    r = result[0] if isinstance(result, list) else result

    emotions = {
        k: round(float(v), 2)
        for k, v in r["emotion"].items()
    }

    dominant = max(emotions, key=emotions.get)

    neutral_val = emotions.get("neutral", 0)
    dominant_val = emotions[dominant]

    if dominant in ("sad", "angry"):
        if abs(dominant_val - neutral_val) < 20:
            dominant = "neutral"

    return {
        "status": "OK",
        "dominant_emotion": dominant,
        "emotion": emotions
    }
