# faceid/encoder/utils/encoding_utils.py
import numpy as np
from typing import Tuple

def validate_encoding(encoding: np.ndarray) -> Tuple[bool, str]:
    """Yuz kodlashini tekshirish.

    Args:
        encoding: Tekshirilishi kerak bo'lgan kodlash massivi.

    Returns:
        Tuple[bool, str]: (validlik, xatolik xabari).
    """
    if not isinstance(encoding, np.ndarray):
        return False, "Kodlash numpy massivi tipida bo'lishi kerak"
    if encoding.ndim != 1:
        return False, f"Kodlash bir o'lchamli massiv bo'lishi kerak, hozirgi o'lcham: {encoding.ndim}"
    if encoding.size == 0:
        return False, "Kodlash bo'sh bo'lmasligi kerak"
    return True, ""

def normalize_embedding(encoding: np.ndarray) -> np.ndarray:
    """Yuz kodlashini birlik uzunligiga normalizatsiya qilish.

    Args:
        encoding: Kirish kodlash sifatida numpy massivi.

    Returns:
        Normalizatsiya qilingan kodlash.
    """
    norm = np.linalg.norm(encoding)
    if norm == 0:
        return encoding
    return encoding / norm