# faceid/compare_image_with_database.py modulida ma'lumotlar bazasidagi kodlashlar bilan berilgan rasmni solishtirish uchun funksiya yozilgan.
import os
import cv2
import numpy as np
from faceid.encoder.models.face_encoder import FaceEncoder
from faceid.encoder.database.lmdb_database import EncodingDatabase
from faceid.encoder.models.face_encoder import FaceEncoder
from insightface.utils import face_align
from faceid.config.config import Config

def compare_image_with_database(image_path: str, confidence_threshold: float = 0.6) -> None:
    """Berilgan rasmni ma'lumotlar bazasidagi kodlashlar bilan solishtirish.

    Args:
        image_path: Solishtiriladigan rasmning yo‘li.
        confidence_threshold: Moslik uchun ishonchlilik chegarasi.
    """
    # Konfiguratsiyani yuklash
    config = Config()

    # FaceEncoder ni ishga tushirish
    face_encoder = FaceEncoder(
        model_name=config.INSIGHTFACE_MODEL,
        det_size=config.DETECTION_SIZE,
        det_thresh=config.DETECTION_THRESHOLD
    )

    # Rasmni o‘qish
    if not os.path.exists(image_path):
        print(f"❌ Rasm topilmadi: {image_path}")
        return

    image = cv2.imread(image_path)
    if image is None:
        print(f"❌ Rasmni o‘qib bo‘lmadi: {image_path}")
        return

    # Rasmni qayta ishlash
    processed_image = face_encoder.preprocess_image(image.copy())
    if processed_image is None:
        print("❌ Rasmni qayta ishlashda xatolik yuz berdi")
        return

    # Yuzlarni aniqlash
    faces = face_encoder.app.get(processed_image)
    if not faces:
        print("❌ Rasmda yuz topilmadi")
        return

    # Eng katta yuzni tanlash
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    # Yuzni alignment qilish
    try:
        aligned_face = face_align.norm_crop(image, face.kps)
        if aligned_face is None:
            print("❌ Yuz alignment qilib bo‘lmadi")
            return

        # Aligned rasmni qayta ishlash va kodlash
        processed_aligned_image = face_encoder.preprocess_image(aligned_face)
        if processed_aligned_image is None:
            print("❌ Aligned rasmni qayta ishlashda xatolik yuz berdi")
            return

        aligned_faces = face_encoder.app.get(processed_aligned_image)
        if not aligned_faces:
            print("❌ Aligned rasmda yuz topilmadi")
            return

        aligned_face = max(aligned_faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        face_embedding = aligned_face.embedding
        print(f"✅ Aligned rasm uchun yuz kodlashi olindi: {face_embedding[:5]}... (Shape: {face_embedding.shape})")

    except Exception as e:
        print(f"❌ Alignment jarayonida xatolik: {e}")
        return

    # Ma'lumotlar bazasini yuklash
    with EncodingDatabase() as db:
        user_encodings = db.get_all_user_encodings()

    if not user_encodings:
        print("❌ Ma'lumotlar bazasida foydalanuvchilar topilmadi")
        return

    print(f"ℹ️ Bazada {len(user_encodings)} ta foydalanuvchi mavjud")

    # Yuz kodlashini bazadagi kodlashlar bilan solishtirish
    best_match = None
    best_score = 0

    for user_id, encodings in user_encodings.items():
        print(f"ℹ️ Foydalanuvchi {user_id} uchun {len(encodings)} ta kodlash mavjud")
        for i, encoding in enumerate(encodings):
            try:
                # Kodlash shaklini tekshirish
                if encoding.shape != face_embedding.shape:
                    print(f"⚠ Kodlash shakli mos emas: {encoding.shape} vs {face_embedding.shape}")
                    continue

                similarity = 1 - np.linalg.norm(face_embedding - encoding)
                print(f"Foydalanuvchi: {user_id}, Kodlash #{i}, O‘xshashlik: {similarity:.4f}")
                if similarity > best_score and similarity > confidence_threshold:
                    best_score = similarity
                    best_match = user_id
            except Exception as e:
                print(f"⚠ O‘xshashlik hisoblashda xatolik (Foydalanuvchi: {user_id}, Kodlash #{i}): {e}")

    # Natijani chiqarish
    if best_match:
        print(f"✅ Moslik topildi! Foydalanuvchi ID: {best_match}, Ishonchlilik: {best_score:.2%}")
    else:
        print(f"❌ Moslik topilmadi. Eng yuqori o‘xshashlik: {best_score:.2%}, Chegara: {confidence_threshold}")

def main():
    """Asosiy funksiya."""
    try:
        # Foydalanuvchidan rasm yo‘lini so‘rash
        image_path = input("Solishtiriladigan rasm yo‘lini kiriting (masalan, /path/to/image.jpg): ")
        confidence_threshold = 0.6  # Standart chegara, o‘zgartirish mumkin

        # Rasmni bazadagi ma'lumotlar bilan solishtirish
        compare_image_with_database(image_path, confidence_threshold)

    except KeyboardInterrupt:
        print("\n👋 Dastur to‘xtatildi")
    except Exception as e:
        print(f"❌ Xatolik yuz berdi: {e}")

if __name__ == "__main__":
    main()