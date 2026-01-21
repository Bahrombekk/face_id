# faceid/collector/data_collector.py
import os
import cv2
import shutil
import numpy as np
from insightface.app import FaceAnalysis
from insightface.utils import face_align
import tensorflow as tf
from typing import Optional
from ..config.config import Config

# GPU yoki CPU ni avtomatik tanlash
gpus = tf.config.experimental.list_physical_devices('GPU')
if gpus:
    try:
        for gpu in gpus:
            tf.config.experimental.set_memory_growth(gpu, True)
        print("✅ GPU ishlatilmoqda")
    except RuntimeError as e:
        print(f"GPU xatosi: {e}")
else:
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    print("🚀 CPU rejimida ishlayapti")

class DataCollector:
    """Kameradan yuz ma'lumotlarini yig'ish va qayta ishlash uchun mas'ul sinf."""

    def __init__(self):
        """DataCollector ni konfiguratsiya va InsightFace modeli bilan ishga tushirish."""
        self.config = Config()
        self.app = FaceAnalysis(name=self.config.INSIGHTFACE_MODEL, providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=0)
        print("✅ InsightFace modeli yuklandi")

    def check_camera(self, video_source: int) -> tuple[bool, cv2.VideoCapture]:
        """Kamera mavjudligini va ishlayotganligini tekshirish."""
        cap = cv2.VideoCapture(video_source)
        if not cap.isOpened():
            print(f"❌ Kamera ochilmadi! Indeks: {video_source}")
            return False, None
        ret, frame = cap.read()
        if not ret or frame is None:
            print(f"❌ Kamera ochildi, lekin kadr o'qib bo'lmadi! Indeks: {video_source}")
            cap.release()
            return False, None
        print(f"✅ Kamera muvaffaqiyatli ochildi! Indeks: {video_source}")
        return True, cap

    def collect_user_data(self, user_id: str) -> bool:
        """Muayyan foydalanuvchi uchun yuz ma'lumotlarini kameradan yig'ish va saqlash.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.

        Returns:
            bool: Muvaffaqiyatli bo'lsa True, aks holda False.
        """
        user_dir = os.path.join(self.config.DATASET_DIR, str(user_id))
        aligned_user_dir = os.path.join(self.config.ALIGNED_DIR, str(user_id))
        os.makedirs(user_dir, exist_ok=True)
        os.makedirs(aligned_user_dir, exist_ok=True)

        # Kamera indeksini Config'dan olish va tekshirish
        video_source = self.config.VIDEO_SOURCE
        camera_available, cap = self.check_camera(video_source)
        
        # Agar standart indeks ishlamasa, boshqa indekslarni sinab ko'rish
        if not camera_available:
            for i in range(3):  # 0, 1, 2 indekslarini sinab ko'rish
                if i != video_source:
                    print(f"🔄 Kamera indeksini sinash: {i}")
                    camera_available, cap = self.check_camera(i)
                    if camera_available:
                        break
        
        if not camera_available or cap is None:
            print("❌ Mavjud kamera topilmadi! Iltimos, kamera ulanganligini tekshiring.")
            return False

        collected_positions = set(os.listdir(user_dir))
        print(f"🟢 Foydalanuvchi {user_id} uchun yuz ma'lumotlari yig'ish boshlandi")

        for position in self.config.REQUIRED_FACE_POSITIONS:
            if f"{position}.jpg" in collected_positions:
                print(f"✅ {position} allaqachon yig'ilgan!")
                continue

            print(f"\n📸 {position} holatida kameraga qarang va SPACE tugmasini bosing...")
            face_detected = False

            while True:
                ret, frame = cap.read()
                if not ret or frame is None:
                    print("❌ Kadr o'qib bo'lmadi!")
                    cap.release()
                    cap = cv2.VideoCapture(video_source)
                    if not cap.isOpened():
                        print("❌ Kamera qayta ochilmadi!")
                        return False
                    continue

                original_frame = frame.copy()
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                faces = self.app.get(rgb_frame)

                if not frame.shape[0] > 0:
                    print(f"❌ Kadr o'lchami noto'g'ri: {frame.shape}")
                    continue

                if not faces and face_detected:
                    cv2.putText(frame, "YUZ TOPILMADI!", (10, 30), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                elif faces:
                    face_detected = True
                    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
                    x, y, w, h = map(int, [face.bbox[0], face.bbox[1], 
                                          face.bbox[2] - face.bbox[0], face.bbox[3] - face.bbox[1]])
                    confidence = face.det_score

                    if confidence < self.config.MIN_CONFIDENCE:
                        cv2.putText(frame, f"ANIQLIK PAST: {confidence:.2f}", (10, 30), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)

                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    cv2.putText(frame, f"Aniqlik: {confidence:.2f}", (x, y - 10), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

                cv2.putText(frame, f"Pozitsiya: {position}", (10, frame.shape[0] - 60), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.putText(frame, "SPACE - Rasmni saqlash", (10, frame.shape[0] - 40), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.putText(frame, "ESC - Chiqish", (10, frame.shape[0] - 20), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

                cv2.imshow("Yuz Ma'lumotlari Yig'ish", frame)
                key = cv2.waitKey(1)

                if key == 32:  # SPACE
                    if not faces:
                        print("❌ Yuz topilmadi!")
                        continue

                    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
                    if face.det_score >= self.config.MIN_CONFIDENCE:
                        full_frame = original_frame
                        cropped_img_path = os.path.join(user_dir, f"{position}.jpg")
                        cv2.imwrite(cropped_img_path, full_frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

                        try:
                            # Alignment qilinganda yuzni crop qilmasdan to'liq rasmni saqlash
                            aligned_frame = original_frame  # To'liq rasmni ishlatamiz
                            aligned_img_path = os.path.join(aligned_user_dir, f"{position}.jpg")
                            cv2.imwrite(aligned_img_path, aligned_frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                            print(f"✅ {position} saqlandi: {cropped_img_path} (to'liq rasm)")
                            print(f"✅ {position} alignlandi: {aligned_img_path} (to'liq rasm, crop qilinmagan)")
                            break
                        except Exception as e:
                            print(f"⚠ Alignment xatosi: {e}")
                            print(f"✅ {position} saqlandi: {cropped_img_path} (to'liq rasm)")
                            break
                    else:
                        print("⚠ Yuz sifati past!")

                elif key == 27:  # ESC
                    print("\n❌ Rasm yig'ish jarayoni bekor qilindi.")
                    cap.release()
                    cv2.destroyAllWindows()
                    return False

        cap.release()
        cv2.destroyAllWindows()

        success = len([f for f in os.listdir(user_dir) if f.endswith('.jpg')]) >= len(self.config.REQUIRED_FACE_POSITIONS)
        if success:
            print(f"✅ Foydalanuvchi {user_id} uchun barcha {len(self.config.REQUIRED_FACE_POSITIONS)} pozitsiya to'plandi!")
        else:
            print(f"⚠ Foydalanuvchi {user_id} uchun {len(collected_positions)}/{len(self.config.REQUIRED_FACE_POSITIONS)} pozitsiya to'plandi.")
        
        return success

    def delete_user_data(self, user_id: str) -> None:
        """Foydalanuvchi bilan bog'liq barcha ma'lumotlarni o'chirish.

        Args:
            user_id: Foydalanuvchining noyob identifikatori.
        """
        user_dir = os.path.join(self.config.DATASET_DIR, str(user_id))
        aligned_user_dir = os.path.join(self.config.ALIGNED_DIR, str(user_id))
        
        if os.path.exists(user_dir):
            shutil.rmtree(user_dir)
            print(f"🗑 Foydalanuvchi {user_id} ma'lumotlari o'chirildi")
        else:
            print(f"⚠ Foydalanuvchi {user_id} ma'lumotlari mavjud emas")
            
        if os.path.exists(aligned_user_dir):
            shutil.rmtree(aligned_user_dir)
            print(f"🗑 Foydalanuvchi {user_id} alignment ma'lumotlari o'chirildi")

if __name__ == "__main__":
    collector = DataCollector()
    user_id = input("Foydalanuvchi ID raqamini kiriting: ")
    success = collector.collect_user_data(user_id)
    
    if success:
        print(f"✅ Foydalanuvchi {user_id} uchun ma'lumotlar to'plash muvaffaqiyatli yakunlandi!")
    else:
        print(f"❌ Foydalanuvchi {user_id} uchun ma'lumotlar to'plash muvaffaqiyatsiz yakunlandi.")