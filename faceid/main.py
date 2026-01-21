#faceid/main.py
from faceid.recognition.face_recognizer import FaceRecognizer
from faceid.collector.data_collector import DataCollector
from faceid.encoder.models.face_encoder import FaceEncoder
from faceid.encoder.database.lmdb_database import EncodingDatabase
from faceid.config.config import Config
import os
import numpy as np
import cv2

def main():
    """Asosiy funksiya, yuz tanib olish tizimini boshqarish."""
    while True:
        print("\nYuz Tanib Olish Tizimi")
        print("1. Foydalanuvchi yuz ma'lumotlarini yig'ish")
        print("2. Ma'lumotlar to'plamidagi foydalanuvchilarni kodlash")
        print("3. Ma'lumotlar bazasiga yangi foydalanuvchi qo'shish")
        print("4. Ma'lumotlar bazasidan foydalanuvchi o'chirish")
        print("5. Barcha foydalanuvchilar kodlashlarini ko'rish")
        print("6. Foydalanuvchi kodlashlarini olish")
        print("7. Ma'lumotlar bazasidagi foydalanuvchilar sonini olish")
        print("8. Ma'lumotlar bazasini tozalash")
        print("9. Ma'lumotlar bazasini zaxiralash")
        print("10. Ma'lumotlar bazasini zaxiradan tiklash")
        print("11. Real vaqtli tanib olishni boshlash")
        print("12. Chiqish")

        choice = input("Tanlovni kiriting: ")

        if choice == "1":
            try:
                collector = DataCollector()
                user_id = input("Foydalanuvchi ID raqamini kiriting: ")
                success = collector.collect_user_data(user_id)
                if success:
                    print(f"✅ Foydalanuvchi {user_id} uchun ma'lumotlar muvaffaqiyatli to'plandi!")
                else:
                    print(f"❌ Foydalanuvchi {user_id} uchun ma'lumotlar to'plash muvaffaqiyatsiz yakunlandi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "2":
            try:
                face_encoder = FaceEncoder()
                aligned_dataset_path = Config.ALIGNED_DIR
                print(f"📁 {aligned_dataset_path} papkasidagi rasmlar qayta ishlanmoqda...")
                
                if not os.path.exists(aligned_dataset_path):
                    print(f"❌ {aligned_dataset_path} papkasi topilmadi!")
                    continue
                
                embeddings = face_encoder.process_aligned_dataset(aligned_dataset_path)
                
                if not embeddings:
                    print("❌ Hech qanday embedding topilmadi!")
                    continue
                
                with EncodingDatabase() as db:
                    total_encodings = 0
                    for user_id, user_embeddings in embeddings.items():
                        db.add_user_encodings(user_id, user_embeddings)
                        total_encodings += len(user_embeddings)
                        print(f"🔍 {user_id} uchun {len(user_embeddings)} ta kodlash bazaga qo'shildi")
                
                print(f"✅ Jami {len(embeddings)} foydalanuvchi uchun {total_encodings} kodlashlar bazaga qo'shildi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "3":
            try:
                user_id = input("Foydalanuvchi ID raqamini kiriting: ")
                face_encoder = FaceEncoder()
                aligned_user_dir = os.path.join(Config.ALIGNED_DIR, user_id)
                
                if not os.path.exists(aligned_user_dir):
                    print(f"❌ {aligned_user_dir} fayli topilmadi!")
                    continue
                
                # Faqat bitta foydalanuvchi uchun embeddinglar ro'yxatini olish
                embeddings = []
                for img_file in os.listdir(aligned_user_dir):
                    if img_file.endswith('.jpg'):
                        img_path = os.path.join(aligned_user_dir, img_file)
                        print(f"Rasm qayta ishlanmoqda: {img_path}")
                        img = cv2.imread(img_path)
                        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                        faces = face_encoder.app.get(rgb_img)
                        if faces:
                            embedding = faces[0].embedding  # Birinchi yuzning embeddingini olish
                            embeddings.append(embedding)
                            print(f"Embedding muvaffaqiyatli olindi: {img_path}")
                
                if not embeddings:
                    print("❌ Hech qanday embedding topilmadi!")
                    continue
                
                # Embeddinglar numpy massivi ekanligini tekshirish
                valid_embeddings = []
                for emb in embeddings:
                    if isinstance(emb, np.ndarray):
                        valid_embeddings.append(emb)
                    else:
                        print(f"⚠️ Embedding numpy massivi emas: {type(emb)}, o'tkazib yuborilmoqda")
                
                if not valid_embeddings:
                    print("❌ Hech qanday to'g'ri embedding topilmadi!")
                    continue
                
                # Bazaga qo'shish
                with EncodingDatabase() as db:
                    success = db.add_user_encodings(user_id, valid_embeddings)
                    if success:
                        print(f"✅ {user_id} ID raqamli foydalanuvchi bazaga muvaffaqiyatli qo'shildi, {len(valid_embeddings)} ta kodlash saqlandi")
                    else:
                        print(f"❌ {user_id} foydalanuvchi qo'shilmadi!")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")
        elif choice == "4":
            try:
                user_id = input("O'chiriladigan foydalanuvchi ID raqamini kiriting: ")
                with EncodingDatabase() as db:
                    success = db.delete_encoding(user_id)
                
                if success:
                    print(f"✅ {user_id} raqamli foydalanuvchi muvaffaqiyatli o'chirildi")
                else:
                    print(f"❌ {user_id} foydalanuvchini o'chirishda xatolik yuz berdi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "5":
            try:
                with EncodingDatabase() as db:
                    all_encodings = db.get_all_user_encodings()
                
                if not all_encodings:
                    print("❌ Bazada hech qanday foydalanuvchi topilmadi")
                    continue
                
                print(f"👤 Foydalanuvchilar soni: {len(all_encodings)}")
                for user_id, encodings in all_encodings.items():
                    print(f"📌 {user_id}: {len(encodings)} ta kodlash")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "6":
            try:
                user_id = input("Kodlashini olish uchun foydalanuvchi ID raqamini kiriting: ")
                with EncodingDatabase() as db:
                    encodings = db.get_user_encodings(user_id)
                
                if encodings:
                    print(f"🔍 {user_id} raqamli foydalanuvchi uchun {len(encodings)} ta kodlash topildi")
                    print(f"Birinchi kodlash: {encodings[0][:5]}... (qisqartirilgan)")
                else:
                    print(f"❌ {user_id} raqamli foydalanuvchi topilmadi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "7":
            try:
                with EncodingDatabase() as db:
                    users_count = db.count_users()
                print(f"👤 Ma'lumotlar bazasidagi foydalanuvchilar soni: {users_count}")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "8":
            try:
                confirm = input("⚠️ Ma'lumotlar bazasi to'liq tozalanadi. Davom etishni istaysizmi? (ha/yo'q): ")
                if confirm.lower() in ['ha', 'h', 'yes', 'y']:
                    with EncodingDatabase() as db:
                        success = db.clear_database()
                    
                    if success:
                        print("✅ Ma'lumotlar bazasi muvaffaqiyatli tozalandi")
                    else:
                        print("❌ Ma'lumotlar bazasini tozalashda xatolik yuz berdi")
                else:
                    print("🛑 Amal bekor qilindi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "9":
            try:
                backup_path = input("Zaxira faylining yo'lini kiriting: ")
                with EncodingDatabase() as db:
                    success = db.backup_database(backup_path)
                
                if success:
                    print(f"✅ Ma'lumotlar bazasi muvaffaqiyatli zaxiralandi: {backup_path}")
                else:
                    print("❌ Ma'lumotlar bazasini zaxiralashda xatolik yuz berdi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "10":
            try:
                backup_path = input("Zaxira faylining yo'lini kiriting: ")
                
                if not os.path.exists(backup_path):
                    print(f"❌ {backup_path} fayli topilmadi!")
                    continue
                
                confirm = input("⚠️ Joriy ma'lumotlar bazasi ustidan yoziladi. Davom etishni istaysizmi? (ha/yo'q): ")
                if confirm.lower() in ['ha', 'h', 'yes', 'y']:
                    with EncodingDatabase() as db:
                        success = db.restore_database(backup_path)
                    
                    if success:
                        print("✅ Ma'lumotlar bazasi muvaffaqiyatli zaxiradan tiklandi")
                    else:
                        print("❌ Ma'lumotlar bazasini tiklashda xatolik yuz berdi")
                else:
                    print("🛑 Amal bekor qilindi")
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "11":
            try:
                face_recognizer = FaceRecognizer(
                    confidence_threshold=Config.ENCODING_TOLERANCE,
                    min_face_size=30,
                    recognition_interval=0.5
                )
                face_recognizer.start_recognition()
            except Exception as e:
                print(f"❌ Xatolik yuz berdi: {e}")

        elif choice == "12":
            print("👋 Dasturdan chiqilmoqda...")
            break

        else:
            print("❌ Noto'g'ri tanlov")

if __name__ == "__main__":
    main()