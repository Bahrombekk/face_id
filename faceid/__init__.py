# faceid/__init__.py
__version__ = '0.1.0'

"""
Yuz tanib olish tizimi paketi.
Real vaqtli yuz aniqlash, tanib olish va ma'lumotlar boshqaruv vositalarini ta'minlaydi.
"""

from .config.config import Config
from .collector.data_collector import DataCollector
from .encoder.models.face_encoder import FaceEncoder
from .encoder.database.lmdb_database import EncodingDatabase
from .recognition.face_recognizer import FaceRecognizer

__all__ = [
    'Config',
    'DataCollector',
    'FaceEncoder',
    'EncodingDatabase',
    'FaceRecognizer'
]