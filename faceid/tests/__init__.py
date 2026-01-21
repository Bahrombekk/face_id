# faceid/tests/__init__.py
"""
Yuz tanib olish tizimi uchun test moduli.
"""

from .test_data_collector import TestDataCollector
from .test_face_encoder import TestFaceEncoder
from .test_face_recognizer import TestFaceRecognizer

__all__ = ['TestDataCollector', 'TestFaceEncoder', 'TestFaceRecognizer']