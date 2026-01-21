# faceid/encoder/database/lmdb_database.py
import os
import lmdb
import pickle
import numpy as np
import logging
from typing import Dict, List, Optional, Any, Tuple
from ...config.config import Config

# Logging sozlamalari
logger = logging.getLogger(__name__)
handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)

class EncodingDatabase:
    """LMDB ma'lumotlar bazasi yordamida yuz kodlashlarini boshqarish uchun sinf."""

    def __init__(self, map_size_gb: int = 10):
        """Kodlash ma'lumotlar bazasini konfiguratsion o'lcham bilan ishga tushirish.

        Args:
            map_size_gb: Ma'lumotlar bazasi hajmi gigabaytlarda (standart: 10).
        """
        self.config = Config()
        self.env = None
        self._initialize_db(map_size_gb)

    def _initialize_db(self, map_size_gb: int) -> None:
        """LMDB ma'lumotlar bazasini ishga tushirish.

        Args:
            map_size_gb: Ma'lumotlar bazasi hajmi gigabaytlarda.
        """
        try:
            self.env = lmdb.open(
                self.config.LMDB_PATH,
                map_size=map_size_gb * (1024 * 1024 * 1024),
                subdir=True,
                map_async=True,
                writemap=True,
                max_readers=self.config.THREAD_COUNT,
                max_spare_txns=self.config.THREAD_COUNT
            )
            logger.info(f"Ma'lumotlar bazasi muvaffaqiyatli ishga tushirildi: {self.config.LMDB_PATH}")
        except Exception as e:
            logger.error(f"Ma'lumotlar bazasini ishga tushirishda xatolik: {e}")
            raise

    def __enter__(self) -> 'EncodingDatabase':
        """Kontekst menejer uchun kirish metodi."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Kontekst menejer uchun chiqish metodi."""
        self.close()

    def _validate_user_id(self, user_id: str) -> bool:
        """Foydalanuvchi ID'sini tekshirish.

        Args:
            user_id: Tekshirilishi kerak bo'lgan foydalanuvchi identifikatori.

        Returns:
            bool: ID valid bo'lsa True, aks holda ValueError chiqaradi.

        Raises:
            ValueError: Agar ID bo'sh yoki noto'g'ri formatda bo'lsa.
        """
        if not user_id or not isinstance(user_id, str):
            raise ValueError("Foydalanuvchi ID bo'sh bo'lmasligi va string tipida bo'lishi kerak")
        return True

    def _validate_encoding(self, encoding: np.ndarray) -> Tuple[bool, str]:
        """Kodlash massivini tekshirish.

        Args:
            encoding: Tekshirilishi kerak bo'lgan kodlash massivi.

        Returns:
            Tuple[bool, str]: (validlik, xatolik xabari).

        Raises:
            TypeError: Agar kodlash numpy massivi bo'lmasa.
            ValueError: Agar kodlash noto'g'ri formatda bo'lsa.
        """
        if not isinstance(encoding, np.ndarray):
            raise TypeError("Kodlash numpy massivi tipida bo'lishi kerak")
        
        if encoding.ndim != 1:
            raise ValueError(f"Kodlash bir o'lchamli massiv bo'lishi kerak, hozirgi o'lcham: {encoding.ndim}")
        
        return True, ""

    def save_encoding(self, user_id: str, encoding: np.ndarray) -> bool:
        """Foydalanuvchi kodlashini ma'lumotlar bazasiga saqlash.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.
            encoding: Yuz kodlashini o'z ichiga olgan numpy massivi.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        try:
            self._validate_user_id(user_id)
            self._validate_encoding(encoding)
            
            with self.env.begin(write=True) as txn:
                txn.put(user_id.encode('utf-8'), pickle.dumps(encoding))
            logger.info(f"Foydalanuvchi kodlash saqlandi: {user_id}")
            return True
        except Exception as e:
            logger.error(f"Kodlashni saqlashda xatolik: {e}")
            return False

    def add_user_encodings(self, user_id: str, encodings: List[np.ndarray]) -> bool:
        """Foydalanuvchining bir nechta kodlashlarini saqlash.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.
            encodings: Yuz kodlashlarini o'z ichiga olgan numpy massivlari ro'yxati.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        try:
            self._validate_user_id(user_id)
            
            if not encodings or not isinstance(encodings, list):
                raise ValueError("Kodlashlar bo'sh bo'lmasligi va ro'yxat tipida bo'lishi kerak")
            
            all_encodings = []
            existing_encodings = self.get_user_encodings(user_id)
            if existing_encodings is not None and isinstance(existing_encodings, list):
                all_encodings.extend(existing_encodings)
            
            for encoding in encodings:
                self._validate_encoding(encoding)
                all_encodings.append(encoding)
            
            with self.env.begin(write=True) as txn:
                txn.put(user_id.encode('utf-8'), pickle.dumps(all_encodings))
            
            logger.info(f"Foydalanuvchi kodlashlari saqlandi: {user_id}, jami: {len(all_encodings)}")
            return True
        except Exception as e:
            logger.error(f"Kodlashlarni saqlashda xatolik: {e}")
            return False

    def get_user_encodings(self, user_id: str) -> Optional[List[np.ndarray]]:
        """Foydalanuvchining barcha kodlashlarini olish.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.

        Returns:
            Optional[List[np.ndarray]]: Foydalanuvchi kodlashlari ro'yxati topilgan bo'lsa, aks holda None.
        """
        try:
            self._validate_user_id(user_id)
            
            with self.env.begin() as txn:
                encoding_bytes = txn.get(user_id.encode('utf-8'))
                if encoding_bytes:
                    result = pickle.loads(encoding_bytes)
                    if isinstance(result, np.ndarray):
                        return [result]
                    return result
                logger.info(f"Foydalanuvchi kodlashlari topilmadi: {user_id}")
                return None
        except Exception as e:
            logger.error(f"Kodlashlarni olishda xatolik: {e}")
            return None

    def get_encoding(self, user_id: str) -> Optional[np.ndarray]:
        """Foydalanuvchining birinchi kodlashini olish.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.

        Returns:
            Optional[np.ndarray]: Foydalanuvchi kodlash topilgan bo'lsa, aks holda None.
        """
        try:
            self._validate_user_id(user_id)
            
            with self.env.begin() as txn:
                encoding_bytes = txn.get(user_id.encode('utf-8'))
                if encoding_bytes:
                    result = pickle.loads(encoding_bytes)
                    if isinstance(result, list) and len(result) > 0:
                        return result[0]
                    return result
                logger.info(f"Foydalanuvchi kodlash topilmadi: {user_id}")
                return None
        except Exception as e:
            logger.error(f"Kodlashni olishda xatolik: {e}")
            return None

    def get_all_encodings(self) -> Dict[str, np.ndarray]:
        """Barcha foydalanuvchilarning kodlashlarini olish.

        Returns:
            Dict[str, np.ndarray]: Foydalanuvchi ID'larini birinchi kodlashlarga bog'lovchi lug'at.
        """
        encodings = {}
        try:
            with self.env.begin() as txn:
                cursor = txn.cursor()
                for key, value in cursor:
                    user_id = key.decode('utf-8')
                    encoding = pickle.loads(value)
                    if isinstance(encoding, list) and len(encoding) > 0:
                        encodings[user_id] = encoding[0]
                    else:
                        encodings[user_id] = encoding
            logger.info(f"Barcha kodlashlar olindi, jami: {len(encodings)}")
        except Exception as e:
            logger.error(f"Barcha kodlashlarni olishda xatolik: {e}")
        return encodings

    def get_all_user_encodings(self) -> Dict[str, List[np.ndarray]]:
        """Barcha foydalanuvchilarning barcha kodlashlarini olish.

        Returns:
            Dict[str, List[np.ndarray]]: Foydalanuvchi ID'larini kodlashlar ro'yxatiga bog'lovchi lug'at.
        """
        all_encodings = {}
        try:
            with self.env.begin() as txn:
                cursor = txn.cursor()
                for key, value in cursor:
                    user_id = key.decode('utf-8')
                    encoding = pickle.loads(value)
                    if not isinstance(encoding, list):
                        all_encodings[user_id] = [encoding]
                    else:
                        all_encodings[user_id] = encoding
            logger.info(f"Barcha foydalanuvchilar kodlashlari olindi, jami: {len(all_encodings)}")
        except Exception as e:
            logger.error(f"Barcha foydalanuvchilar kodlashlarini olishda xatolik: {e}")
        return all_encodings

    def delete_encoding(self, user_id: str) -> bool:
        """Foydalanuvchi kodlashini ma'lumotlar bazasidan o'chirish.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        try:
            self._validate_user_id(user_id)
            
            with self.env.begin(write=True) as txn:
                if not txn.get(user_id.encode('utf-8')):
                    logger.warning(f"O'chirishga urinilgan foydalanuvchi mavjud emas: {user_id}")
                    return False
                
                result = txn.delete(user_id.encode('utf-8'))
                if result:
                    logger.info(f"Foydalanuvchi kodlash o'chirildi: {user_id}")
                return result
        except Exception as e:
            logger.error(f"Kodlashni o'chirishda xatolik: {e}")
            return False

    def get_all_user_ids(self) -> List[str]:
        """Ma'lumotlar bazasidagi barcha foydalanuvchi ID'larini olish.

        Returns:
            List[str]: Barcha foydalanuvchi ID'lari ro'yxati.
        """
        user_ids = []
        try:
            with self.env.begin() as txn:
                cursor = txn.cursor()
                for key, _ in cursor:
                    user_ids.append(key.decode('utf-8'))
            logger.info(f"Barcha foydalanuvchi ID'lari olindi, jami: {len(user_ids)}")
        except Exception as e:
            logger.error(f"Foydalanuvchi ID'larini olishda xatolik: {e}")
        return user_ids

    def count_users(self) -> int:
        """Ma'lumotlar bazasidagi foydalanuvchilar sonini hisoblash.

        Returns:
            int: Foydalanuvchilar soni.
        """
        count = 0
        try:
            with self.env.begin() as txn:
                stat = txn.stat()
                count = stat['entries']
            logger.info(f"Foydalanuvchilar soni: {count}")
        except Exception as e:
            logger.error(f"Foydalanuvchilarni sanashda xatolik: {e}")
        return count

    def clear_database(self) -> bool:
        """Ma'lumotlar bazasini to'liq tozalash.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        try:
            with self.env.begin(write=True) as txn:
                cursor = txn.cursor()
                result = cursor.first()
                while result:
                    cursor.delete()
                    result = cursor.next()
            logger.info("Ma'lumotlar bazasi muvaffaqiyatli tozalandi")
            return True
        except Exception as e:
            logger.error(f"Ma'lumotlar bazasini tozalashda xatolik: {e}")
            return False

    def backup_database(self, backup_path: str) -> bool:
        """Ma'lumotlar bazasini zaxiralash.

        Args:
            backup_path: Zaxira faylining yo'li.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        import shutil
        
        try:
            all_data = self.get_all_user_encodings()
            
            temp_env = lmdb.open(
                backup_path,
                map_size=10 * (1024 * 1024 * 1024),
                subdir=True,
                map_async=True
            )
            
            with temp_env.begin(write=True) as txn:
                for user_id, encodings in all_data.items():
                    txn.put(user_id.encode('utf-8'), pickle.dumps(encodings))
            
            temp_env.close()
            logger.info(f"Ma'lumotlar bazasi muvaffaqiyatli zaxiralandi: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Ma'lumotlar bazasini zaxiralashda xatolik: {e}")
            return False

    def restore_database(self, backup_path: str) -> bool:
        """Ma'lumotlar bazasini zaxiradan tiklash.

        Args:
            backup_path: Zaxira faylining yo'li.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        try:
            backup_env = lmdb.open(backup_path, readonly=True)
            
            self.clear_database()
            
            with backup_env.begin() as backup_txn:
                cursor = backup_txn.cursor()
                with self.env.begin(write=True) as txn:
                    for key, value in cursor:
                        txn.put(key, value)
            
            backup_env.close()
            logger.info(f"Ma'lumotlar bazasi zaxiradan muvaffaqiyatli tiklandi: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Ma'lumotlar bazasini tiklashda xatolik: {e}")
            return False

    def close(self) -> None:
        """Ma'lumotlar bazasi ulanishini yopish."""
        if self.env:
            self.env.close()
            self.env = None
            logger.info("Ma'lumotlar bazasi ulanishi yopildi")