import cv2
from deepface import DeepFace
import os


class StableEmotionAnalyzer:
    def __init__(self):
        self.emotion_uzbek = {
            "angry": "G'azab",
            "disgust": "Jirkanish",
            "fear": "Qo'rquv",
            "happy": "Xursand",
            "sad": "Qayg'u",
            "surprise": "Hayrat",
            "neutral": "Neytral",
        }

        self.face_detector = "retinaface"

    def _largest_face(self, faces):
        return max(
            faces,
            key=lambda f: f["facial_area"]["w"] * f["facial_area"]["h"],
        )

    def analyze_image(self, img_path):
        img = cv2.imread(img_path)
        if img is None:
            return None

        try:
            detections = DeepFace.extract_faces(
                img_path=img_path,
                detector_backend=self.face_detector,
                enforce_detection=True,
            )
        except Exception:
            return None

        if not detections:
            return None

        face = self._largest_face(detections)
        fa = face["facial_area"]

        face_img = img[
            fa["y"]: fa["y"] + fa["h"],
            fa["x"]: fa["x"] + fa["w"],
        ]

        analysis = DeepFace.analyze(
            img_path=face_img,
            actions=["emotion"],
            enforce_detection=False,
        )

        result = analysis[0] if isinstance(analysis, list) else analysis
        emotions = result["emotion"]

        angry = emotions.get("angry", 0.0)
        sad = emotions.get("sad", 0.0)
        neutral = emotions.get("neutral", 0.0)
        happy = emotions.get("happy", 0.0)

        dominant = result["dominant_emotion"]
        dominant_score = emotions[dominant]

        # ===== SMART EMOTION LOGIC =====

        # ❌ False Angry protection
        if dominant == "angry":
            if angry < 45 or sad >= 35 or neutral >= 25:
                dominant = "neutral"
                dominant_score = neutral

        # ❌ False Sad protection
        if dominant == "sad":
            if sad < 60 and neutral >= 20 and happy < 5:
                dominant = "neutral"
                dominant_score = neutral

        # ✅ Neutral priority
        if neutral >= 30 and happy < 5 and angry < 40:
            dominant = "neutral"
            dominant_score = neutral

        # ===============================

        return {
            "emotion": dominant,
            "emotion_uz": self.emotion_uzbek[dominant],
            "confidence": round(float(dominant_score), 2),
            "all": {k: round(float(v), 2) for k, v in emotions.items()},
        }
if __name__ == "__main__":
    analyzer = StableEmotionAnalyzer()

    result = analyzer.analyze_image(
        "/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/face1.jpg"
    )

    if result is None:
        print("❌ Yuz topilmadi")
    else:
        print("🎭 EMOTSIYA:", result["emotion_uz"])
        print("📊 ISHONCH:", result["confidence"], "%")
        print("📈 BARCHASI:", result["all"])