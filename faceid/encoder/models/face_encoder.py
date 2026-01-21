# faceid/encoder/models/face_encoder.py
import os
import cv2
import numpy as np
from insightface.app import FaceAnalysis
import logging
import tensorflow as tf
from typing import Dict, List, Optional, Tuple
from ...config.config import Config

# Logging sozlamalari
#logging.basicConfig(
#    level=logging.INFO,
#    format='%(asctime)s - %(levelname)s - %(message)s',
#    handlers=[
#        logging.FileHandler(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'logs', 'face_encoder.log')),
#        logging.StreamHandler()
#    ]
#)
#logger = logging.getLogger('face_encoder')

# GPU yoki CPU ni avtomatik tanlash
gpus = tf.config.experimental.list_physical_devices('GPU')
if gpus:
    try:
        for gpu in gpus:
            tf.config.experimental.set_memory_growth(gpu, True)
        print("🚀 GPU ishlatilmoqda")  # logger.info("✅ GPU ishlatilmoqda")
    except RuntimeError as e:
        print(f"GPU xatosi: {e}")  # logger.error(f"GPU xatosi: {e}")
else:
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    print("🚀 CPU rejimida ishlayapti")  # logger.info("🚀 CPU rejimida ishlayapti")

class FaceEncoder:
    """InsightFace modellari yordamida yuzlarni kodlash uchun mas'ul sinf."""

    def __init__(self, model_name: str = 'buffalo_l', det_size: Tuple[int, int] = (320, 320), det_thresh: float = 0.5):
        """FaceEncoder ni model va aniqlash parametrlari bilan ishga tushirish.

        Args:
            model_name: InsightFace modelining nomi.
            det_size: Yuz aniqlash uchun o'lcham (eni, bo'yi).
            det_thresh: Aniqlash ishonchlilik chegarasi.
        """
        self.config = Config()
        self.app = FaceAnalysis(name=model_name, allowed_modules=['detection', 'recognition'])
        self.det_size = det_size
        self.det_thresh = det_thresh
        self.initialize_model()

    def initialize_model(self) -> None:
        """InsightFace modelini tayyorlash va yuklash."""
        try:
            self.app.prepare(ctx_id=0, det_size=self.det_size, det_thresh=self.det_thresh)
            print("Model muvaffaqiyatli ishga tushirildi")  # logger.info("Model muvaffaqiyatli ishga tushirildi")
        except Exception as e:
            print(f"Modelni ishga tushirishda xatolik: {str(e)}")  # logger.error(f"Modelni ishga tushirishda xatolik: {str(e)}")
            raise

    def preprocess_image(self, img: np.ndarray) -> Optional[np.ndarray]:
        """Yuzlarni yaxshiroq aniqlash uchun rasmni qayta ishlash.

        Args:
            img: Kirish rasm sifatida numpy massivi.

        Returns:
            Qayta ishlangan rasm yoki xatolik bo'lsa None.
        """
        try:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            max_size = 1280
            height, width = img.shape[:2]
            if height > max_size or width > max_size:
                scale = max_size / max(height, width)
                img = cv2.resize(img, (int(width * scale), int(height * scale)))
            
            img = cv2.convertScaleAbs(img, alpha=1.1, beta=5)  # Kontrastni oshirish
            return img
        except Exception as e:
            print(f"Rasmni qayta ishlashda xatolik: {str(e)}")  # logger.error(f"Rasmni qayta ishlashda xatolik: {str(e)}")
            return None

    def get_face_embedding(self, image_path: str) -> Optional[np.ndarray]:
        """Rasmdan yuz embedding vektorini olish.

        Args:
            image_path: Rasm faylining yo'li.

        Returns:
            Yuz embedding sifatida numpy massivi yoki xatolik bo'lsa None.
        """
        try:
            img = cv2.imread(image_path)
            if img is None:
                print(f"Rasm o'qib bo'lmadi: {image_path}")  # logger.error(f"Rasm o'qib bo'lmadi: {image_path}")
                return None
            
            print(f"Rasm qayta ishlanmoqda: {image_path}")  # logger.info(f"Rasm qayta ishlanmoqda: {image_path}")
            print(f"Asl rasm o'lchami: {img.shape}")  # logger.info(f"Asl rasm o'lchami: {img.shape}")
            
            processed_img = self.preprocess_image(img)
            if processed_img is None:
                return None
            
            faces = self.app.get(processed_img)
            print(f"Aniqlangan yuzlar soni: {len(faces)}")  # logger.info(f"Aniqlangan yuzlar soni: {len(faces)}")
            
            if len(faces) == 0:
                print(f"Rasmda yuz aniqlanmadi: {image_path}")  # logger.warning(f"Rasmda yuz aniqlanmadi: {image_path}")
                return None
            
            embedding = faces[0].embedding
            
            if embedding is None or not isinstance(embedding, np.ndarray):
                print(f"Noto'g'ri embedding yaratildi: {image_path}")  # logger.error(f"Noto'g'ri embedding yaratildi: {image_path}")
                return None
            
            print(f"Embedding muvaffaqiyatli olindi: {image_path}")  # logger.info(f"Embedding muvaffaqiyatli olindi: {image_path}")
            return embedding
        except Exception as e:
            print(f"{image_path} ni qayta ishlashda xatolik: {str(e)}")  # logger.error(f"{image_path} ni qayta ishlashda xatolik: {str(e)}")
            return None

    def process_user_directory(self, user_dir: str) -> Dict[str, List[np.ndarray]]:
        """Foydalanuvchi katalogidagi barcha rasmlarni qayta ishlash va embeddinglarni olish.

        Args:
            user_dir: Foydalanuvchi katalogining yo'li.

        Returns:
            Foydalanuvchi ID ni embeddinglar ro'yxatiga bog'lovchi lug'at.
        """
        user_id = os.path.basename(user_dir)
        embeddings = []
        
        print(f"'{user_id}' foydalanuvchisi uchun rasmlar qayta ishlanmoqda...")  # logger.info(f"'{user_id}' foydalanuvchisi uchun rasmlar qayta ishlanmoqda...")
        
        for filename in os.listdir(user_dir):
            if filename.lower().endswith(('.jpg', '.jpeg', '.png')):
                image_path = os.path.join(user_dir, filename)
                embedding = self.get_face_embedding(image_path)
                if embedding is not None:
                    embeddings.append(embedding)
        
        print(f"'{user_id}' foydalanuvchisi uchun {len(embeddings)} ta rasm muvaffaqiyatli qayta ishlandi")  # logger.info(f"'{user_id}' foydalanuvchisi uchun {len(embeddings)} ta rasm muvaffaqiyatli qayta ishlandi")
        return {user_id: embeddings} if embeddings else {}

    def process_aligned_dataset(self, dataset_path: str) -> Dict[str, List[np.ndarray]]:
        """Align qilingan ma'lumotlar to'plamini qayta ishlash va barcha foydalanuvchilar uchun embeddinglarni olish.

        Args:
            dataset_path: Ma'lumotlar to'plami katalogining yo'li.

        Returns:
            Barcha foydalanuvchilar uchun embeddinglar ro'yxatini o'z ichiga olgan lug'at.
        """
        try:
            if not os.path.exists(dataset_path):
                print(f"Ma'lumotlar to'plami yo'li mavjud emas: {dataset_path}")  # logger.error(f"Ma'lumotlar to'plami yo'li mavjud emas: {dataset_path}")
                return {}
            
            all_embeddings = {}
            total_users = 0
            processed_users = 0
            
            for user_dir in os.listdir(dataset_path):
                user_path = os.path.join(dataset_path, user_dir)
                if os.path.isdir(user_path):
                    total_users += 1
                    user_embeddings = self.process_user_directory(user_path)
                    if user_embeddings:
                        all_embeddings.update(user_embeddings)
                        processed_users += 1
            
            print(f"Jami {processed_users}/{total_users} ta foydalanuvchi ma'lumotlari qayta ishlandi")  # logger.info(f"Jami {processed_users}/{total_users} ta foydalanuvchi ma'lumotlari qayta ishlandi")
            return all_embeddings
        except Exception as e:
            print(f"Ma'lumotlar to'plamini qayta ishlashda xatolik: {str(e)}")  # logger.error(f"Ma'lumotlar to'plamini qayta ishlashda xatolik: {str(e)}")
            return {}

    def try_different_detection_sizes(self, dataset_path: str) -> Dict[str, List[np.ndarray]]:
        """Turli aniqlash o'lchamlari bilan sinov o'tkazish.

        Args:
            dataset_path: Ma'lumotlar to'plami yo'li.

        Returns:
            Muvaffaqiyatli bo'lsa embeddinglar lug'ati, aks holda bo'sh lug'at.
        """
        detection_sizes = [(320, 320), (640, 640), (112, 112)]
        
        for det_size in detection_sizes:
            print(f"\nAniqlash o'lchami sinab ko'rilmoqda: {det_size}")  # logger.info(f"\nAniqlash o'lchami sinab ko'rilmoqda: {det_size}")
            self.det_size = det_size
            self.initialize_model()
            
            embeddings = self.process_aligned_dataset(dataset_path)
            if embeddings:
                print(f"Detektlash o'lchami {det_size} bilan yuzlar muvaffaqiyatli aniqlandi")  # logger.info(f"Detektlash o'lchami {det_size} bilan yuzlar muvaffaqiyatli aniqlandi")
                return embeddings
            else:
                print(f"Detektlash o'lchami {det_size} bilan yuzlar aniqlanmadi")  # logger.warning(f"Detektlash o'lchami {det_size} bilan yuzlar aniqlanmadi")
        
        return {}