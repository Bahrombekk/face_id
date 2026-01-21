# faceid/recognition/face_recognizer.py
import os
import cv2
import numpy as np
import time
from threading import Thread
from typing import Optional, Tuple
import pickle  # pickle modulini import qilish qo'shildi
from ..config.config import Config
from ..encoder.models.face_encoder import FaceEncoder
from ..encoder.database.lmdb_database import EncodingDatabase

class FaceRecognizer:
    """Real vaqtli yuz aniqlash va tanib olish uchun mas'ul sinf."""

    def __init__(self, confidence_threshold: float = 0.6, min_face_size: int = 20, recognition_interval: float = 1.0):
        """FaceRecognizer ni ishga tushirish."""
        self.config = Config()
        self.confidence_threshold = confidence_threshold
        self.min_face_size = min_face_size
        self.recognition_interval = recognition_interval
        
        self.face_encoder = FaceEncoder(
            model_name=self.config.INSIGHTFACE_MODEL,
            det_size=self.config.DETECTION_SIZE,
            det_thresh=self.config.DETECTION_THRESHOLD
        )
        
        self.db = EncodingDatabase()
        self.user_encodings = {}
        self.load_encodings()
        
        self.camera_index = self.config.VIDEO_SOURCE
        self.running = False
        self.last_recognition_time = 0
        
        print("FaceRecognizer tizimi ishga tushirildi")

    def load_encodings(self) -> None:
        """Ma'lumotlar bazasidan barcha kodlashlarni yuklash."""
        try:
            # Agar self.db.env None bo'lsa, qayta ishga tushirish
            if self.db.env is None:
                self.db._initialize_db(10)  # 10 GB map_size bilan qayta ochish
            
            with self.db.env.begin() as txn:
                cursor = txn.cursor()
                self.user_encodings = {}
                for key, value in cursor:
                    user_id = key.decode('utf-8')
                    encodings = pickle.loads(value)
                    self.user_encodings[user_id] = encodings if isinstance(encodings, list) else [encodings]
            
            users_count = len(self.user_encodings)
            total_encodings = sum(len(encodings) for encodings in self.user_encodings.values())
            
            print(f"{users_count} ta foydalanuvchi uchun {total_encodings} ta kodlash yuklandi")
            if users_count == 0:
                print("⚠️ Ma'lumotlar bazasida foydalanuvchilar mavjud emas. Avval foydalanuvchilarni qo'shing.")
        except Exception as e:
            print(f"❌ Kodlashlarni yuklashda xatolik: {e}")

    def compare_face(self, face_embedding: np.ndarray) -> Tuple[Optional[str], float]:
        """Yuz kodlashini ma'lumotlar bazasidagi kodlashlar bilan solishtirish."""
        best_match = None
        best_score = -1.0  # Kosinus o'xshashligi -1 dan 1 gacha
        
        for user_id, encodings in self.user_encodings.items():
            for encoding in encodings:
                # Kosinus o'xshashligini hisoblash
                similarity = np.dot(face_embedding, encoding) / (np.linalg.norm(face_embedding) * np.linalg.norm(encoding))
                if similarity > best_score and similarity > self.confidence_threshold:
                    best_score = similarity
                    best_match = user_id
        
        # O'xshashlikni foizga aylantirish uchun (0-1 dan 0-100 ga)
        confidence = (best_score + 1) / 2  # [-1, 1] ni [0, 1] ga o'tkazish
        return best_match, confidence

    def get_face_embedding(self, frame: np.ndarray) -> Optional[np.ndarray]:
        """Kadr yoki rasmdan yuz embeddingini olish."""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        faces = self.face_encoder.app.get(rgb_frame)
        if not faces:
            print("❌ Kadrda yuz topilmadi!")
            return None
        face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        if face.det_score < self.config.DETECTION_THRESHOLD:
            print(f"❌ Yuz aniqligi past: {face.det_score}")
            return None
        return face.embedding

    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Kameradan olingan kadrni qayta ishlash va yuzlarni aniqlash."""
        try:
            processed_frame = frame.copy()
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            faces = self.face_encoder.app.get(rgb_frame)
            
            if not faces:
                return frame

            for face in faces:
                bbox = face.bbox.astype(int)
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                
                if width < self.min_face_size or height < self.min_face_size:
                    continue
                
                cv2.rectangle(frame, (bbox[0], bbox[1]), (bbox[2], bbox[3]), (0, 255, 0), 2)
                
                current_time = time.time()
                if current_time - self.last_recognition_time >= self.recognition_interval:
                    self.last_recognition_time = current_time
                    
                    embedding = face.embedding
                    user_id, confidence = self.compare_face(embedding)
                    
                    print(f"Tekshirish natijalari - user_id: {user_id}, confidence: {confidence:.4f}, chegarasi: {self.confidence_threshold}")
                    
                    if user_id:
                        color = (0, 255, 0)  # Yashil - tanilgan
                        user_text = f"ID: {user_id}"
                        confidence_text = f"{confidence:.2%}"
                    else:
                        color = (0, 0, 255)  # Qizil - tanilmagan
                        user_text = "Noma'lum"
                        confidence_text = ""
                    
                    cv2.putText(frame, user_text, (bbox[0], bbox[1] - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                    if confidence_text:
                        cv2.putText(frame, confidence_text, (bbox[0], bbox[3] + 20),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            return frame
        except Exception as e:
            print(f"❌ Kadrni qayta ishlashda xatolik: {e}")
            return frame

    def start_recognition(self) -> None:
        """Real vaqtli yuz tanib olishni boshlash."""
        try:
            cap = cv2.VideoCapture(self.camera_index)
            if not cap.isOpened():
                print(f"❌ Kamera indeksi {self.camera_index} bilan bog'lanib bo'lmadi.")
                return
            
            window_name = "Real vaqtli Yuz Tanib Olish"
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            
            self.running = True
            update_thread = Thread(target=self.update_encodings_periodically, args=(60,))
            update_thread.daemon = True
            update_thread.start()
            
            print("🎥 Yuz tanib olish boshlandi. Chiqish uchun 'q' tugmasini bosing...")
            
            while self.running:
                ret, frame = cap.read()
                if not ret:
                    print("❌ Kameradan kadr o'qib bo'lmadi.")
                    break
                
                processed_frame = self.process_frame(frame)
                
                current_time = time.strftime("%H:%M:%S", time.localtime())
                cv2.putText(processed_frame, f"Vaqt: {current_time}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                users_count = len(self.user_encodings)
                #cv2.putText(processed_frame, f"Bazada: {users_count} foydalanuvchi", (10, 60),
                #            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                cv2.imshow(window_name, processed_frame)
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    print("👋 Yuz tanib olish to'xtatildi.")
                    break
                elif key == ord('r'):
                    print("🔄 Kodlashlar qayta yuklanmoqda...")
                    self.load_encodings()
            
            self.running = False
            cap.release()
            cv2.destroyAllWindows()
        except Exception as e:
            print(f"❌ Xatolik yuz berdi: {e}")
            self.running = False

    def update_encodings_periodically(self, interval: float) -> None:
        """Ma'lumotlar bazasidagi kodlashlarni vaqti-vaqti bilan yangilash."""
        while self.running:
            time.sleep(interval)
            try:
                self.load_encodings()
                print(f"Kodlashlar {interval} sekunddan so'ng yangilandi")
            except Exception as e:
                print(f"❌ Kodlashlarni yangilashda xatolik: {e}")

def main() -> None:
    """Asosiy funksiya."""
    try:
        face_recognizer = FaceRecognizer(
            confidence_threshold=Config.ENCODING_TOLERANCE,
            min_face_size=30,
            recognition_interval=0.5
        )
        face_recognizer.start_recognition()
    except KeyboardInterrupt:
        print("\n👋 Dastur to'xtatildi.")
    except Exception as e:
        print(f"❌ Dasturda xatolik yuz berdi: {e}")

if __name__ == "__main__":
    main()