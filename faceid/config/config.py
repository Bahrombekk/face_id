import os
from enum import Enum
from typing import List


class FacePosition(Enum):
    """Ma'lumot yig'ish paytida talab qilinadigan turli yuz pozitsiyalari uchun Enum."""
    STRAIGHT = "to'g'ri"
    LEFT = "chap"
    RIGHT = "o'ng"
    SMILE = "tabassum"
    LIGHT_DARK = "yorug'qorong'u"


class Config:
    """Yuz tanib olish tizimi uchun konfiguratsion sozlamalar."""

    # Loyiha uchun asosiy katalog
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Ma'lumotlar va saqlash kataloglari
    DATASET_DIR = os.path.join(BASE_DIR, "data/dataset")
    ALIGNED_DIR = os.path.join(BASE_DIR, "data/aligned_dataset")
    LMDB_PATH = os.path.join(BASE_DIR, "data/face_encodings_db")

    # Ma'lumot yig'ish uchun talab qilinadigan yuz pozitsiyalari
    REQUIRED_FACE_POSITIONS: List[str] = [
        FacePosition.STRAIGHT.value,
        FacePosition.LEFT.value,
        FacePosition.RIGHT.value,
        FacePosition.SMILE.value,
        FacePosition.LIGHT_DARK.value
    ]

    # Model konfiguratsiyalari
    FACE_DETECTION_MODEL = "mtcnn"  # Variantlar: 'mtcnn', 'hog', 'cnn' (GPU bo'lsa)
    ENCODER_MODEL = "ArcFace"  # Variantlar: 'ArcFace', 'FaceNet' va boshqalar
    ENCODING_TOLERANCE = 0.55  # Kodlash moslashuvi uchun chegarasi
    MIN_CONFIDENCE = 0.65  # Yuz aniqlash uchun minimal ishonchlilik
    INSIGHTFACE_MODEL = "buffalo_l"  # InsightFace model nomi
    DETECTION_SIZE = (320, 320)  # Yuz aniqlash uchun o'lcham
    DETECTION_THRESHOLD = 0.4  # Yuz aniqlash ishonchlilik chegarasi

    # Tizim konfiguratsiyalari
    THREAD_COUNT = 2  # Ma'lumotlar bazasi operatsiyalari uchun threadlar soni

    # Kamera sozlamalari
    # Local kamera uchun: VIDEO_SOURCE = 0
    # IP-kamera uchun: VIDEO_SOURCE = "http://admin:1q2w3e4r5t@192.168.1.114:8080/video"
    VIDEO_SOURCE = "rtsp://admin:1q2w3e4r5t@192.168.136.84:554/Streaming/Channels/101"  # O'zgartiring: local uchun 0, IP uchun URL

    def __init__(self):
        """Konfiguratsiyani ishga tushirish va zarur kataloglarni yaratish."""
        self._create_directories()

    def _create_directories(self) -> None:
        """Zarur kataloglar mavjud bo'lmasa yaratish."""
        directories = [self.DATASET_DIR, self.ALIGNED_DIR]
        for directory in directories:
            if not os.path.exists(directory):
                os.makedirs(directory)
                print(f"Katalog yaratildi: {directory}")