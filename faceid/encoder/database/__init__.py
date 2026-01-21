# faceid/encoder/database/__init__.py
"""
Yuz kodlashlarini saqlash va boshqarish uchun ma'lumotlar bazasi moduli.
"""

from .lmdb_database import EncodingDatabase

__all__ = ['EncodingDatabase']