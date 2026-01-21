import cv2
import numpy as np
from deepface import DeepFace
import matplotlib.pyplot as plt
from datetime import datetime
import os


class AdvancedEmotionAnalyzer:
    def __init__(self):
        self.emotion_colors = {
            'angry': (0, 0, 255),  # Qizil
            'disgust': (0, 128, 128),  # To'q ko'k
            'fear': (128, 0, 128),  # Binafsha
            'happy': (0, 255, 0),  # Yashil
            'sad': (255, 0, 0),  # Ko'k
            'surprise': (0, 255, 255),  # Sariq
            'neutral': (128, 128, 128)  # Kulrang
        }

        self.emotion_uzbek = {
            'angry': 'G\'azab',
            'disgust': 'Jirkanish',
            'fear': 'Qo\'rquv',
            'happy': 'Xursand',
            'sad': 'Qayg\'u',
            'surprise': 'Hayrat',
            'neutral': 'Neytral'
        }

    def analyze_image(self, img_path, show_details=True):
        """Rasmni tahlil qilish va natijalarni ko'rsatish"""
        try:
            # Rasmni yuklash
            img = cv2.imread(img_path)
            if img is None:
                print(f"❌ Rasm yuklanmadi: {img_path}")
                return None

            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            # DeepFace tahlili
            print("🔍 Tahlil boshlandi...")
            results = DeepFace.analyze(
                img_path=img_path,
                actions=['emotion', 'age', 'gender', 'race'],
                enforce_detection=False
            )

            result = results[0] if isinstance(results, list) else results

            # Asosiy ma'lumotlarni chiqarish
            self._print_results(result)

            # Vizualizatsiya
            if show_details:
                self._visualize_results(img_rgb, result)

            return result

        except Exception as e:
            print(f"❌ Xatolik: {str(e)}")
            return None

    def _print_results(self, result):
        """Natijalarni konsolga chiqarish"""
        print("\n" + "=" * 60)
        print("📊 TAHLIL NATIJALARI")
        print("=" * 60)

        # Emotsiya
        dominant = result['dominant_emotion']
        print(f"\n🎭 Asosiy emotsiya: {self.emotion_uzbek[dominant]} ({dominant})")

        print(f"\n📈 Barcha emotsiyalar:")
        emotions = result['emotion']
        sorted_emotions = sorted(emotions.items(), key=lambda x: x[1], reverse=True)

        for emotion, score in sorted_emotions:
            bar = "█" * int(score / 5)
            print(f"  {self.emotion_uzbek[emotion]:12} {score:5.2f}% {bar}")

        # Boshqa ma'lumotlar
        print(f"\n👤 Yosh: {result.get('age', 'N/A')} yosh")
        print(f"⚧  Jins: {result.get('dominant_gender', 'N/A')}")
        print(f"🌍 Irq: {result.get('dominant_race', 'N/A')}")
        print("=" * 60 + "\n")

    def _visualize_results(self, img_rgb, result):
        """Natijalarni grafik ko'rinishda ko'rsatish"""
        fig, axes = plt.subplots(1, 2, figsize=(15, 6))

        # Rasm va ma'lumotlar
        ax1 = axes[0]
        ax1.imshow(img_rgb)
        ax1.axis('off')

        # Emotsiya ma'lumotlarini rasmlarga qo'shish
        dominant = result['dominant_emotion']
        age = result.get('age', 'N/A')
        gender = result.get('dominant_gender', 'N/A')

        title = f"{self.emotion_uzbek[dominant]} | {age} yosh | {gender}"
        ax1.set_title(title, fontsize=14, fontweight='bold', pad=20)

        # Emotsiyalar grafikasi
        ax2 = axes[1]
        emotions = result['emotion']
        sorted_emotions = sorted(emotions.items(), key=lambda x: x[1], reverse=True)

        labels = [self.emotion_uzbek[e] for e, _ in sorted_emotions]
        values = [v for _, v in sorted_emotions]
        colors = [self.emotion_colors[e] for e, _ in sorted_emotions]
        colors_rgb = [(c[2] / 255, c[1] / 255, c[0] / 255) for c in colors]

        bars = ax2.barh(labels, values, color=colors_rgb)
        ax2.set_xlabel('Foiz (%)', fontsize=12)
        ax2.set_title('Emotsiyalar Taqsimoti', fontsize=14, fontweight='bold')
        ax2.set_xlim(0, 100)

        # Qiymatlarni ko'rsatish
        for i, (bar, val) in enumerate(zip(bars, values)):
            ax2.text(val + 1, i, f'{val:.1f}%', va='center', fontsize=10)

        plt.tight_layout()
        plt.show()

    def analyze_video_stream(self, source=0, save_results=False):
        """Real-time video tahlili"""
        cap = cv2.VideoCapture(source)

        if not cap.isOpened():
            print("❌ Kamera ochilmadi!")
            return

        print("📹 Video tahlil boshlandi. 'q' bosing to'xtatish uchun.")
        print("'s' bosing screenshot olish uchun.")

        frame_skip = 30  # Har 30-frameda tahlil
        frame_count = 0
        last_result = None

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame_count += 1
            display_frame = frame.copy()

            # Periodic tahlil
            if frame_count % frame_skip == 0:
                try:
                    temp_path = "temp_frame.jpg"
                    cv2.imwrite(temp_path, frame)

                    result = DeepFace.analyze(
                        img_path=temp_path,
                        actions=['emotion'],
                        enforce_detection=False
                    )[0]

                    last_result = result
                    os.remove(temp_path)

                except Exception as e:
                    print(f"Tahlil xatosi: {e}")

            # Ma'lumotlarni ko'rsatish
            if last_result:
                emotion = last_result['dominant_emotion']
                emotion_uz = self.emotion_uzbek[emotion]
                score = last_result['emotion'][emotion]

                # Emotsiya rangini olish
                color = self.emotion_colors[emotion]

                # Matn qo'shish
                text = f"{emotion_uz}: {score:.1f}%"
                cv2.putText(display_frame, text, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

                # Top 3 emotsiyalarni ko'rsatish
                y_offset = 70
                sorted_emotions = sorted(last_result['emotion'].items(),
                                         key=lambda x: x[1], reverse=True)[:3]

                for emo, val in sorted_emotions:
                    text = f"{self.emotion_uzbek[emo]}: {val:.1f}%"
                    cv2.putText(display_frame, text, (10, y_offset),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                                self.emotion_colors[emo], 2)
                    y_offset += 30

            cv2.imshow('Emotsiya Tahlili', display_frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s') and save_results:
                # Screenshot saqlash
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"emotion_capture_{timestamp}.jpg"
                cv2.imwrite(filename, display_frame)
                print(f"💾 Saqlandi: {filename}")

        cap.release()
        cv2.destroyAllWindows()

    def batch_analyze(self, folder_path, save_report=True):
        """Bir nechta rasmlarni tahlil qilish"""
        results_list = []

        image_files = [f for f in os.listdir(folder_path)
                       if f.lower().endswith(('.jpg', '.jpeg', '.png'))]

        print(f"📁 {len(image_files)} ta rasm topildi.\n")

        for idx, img_file in enumerate(image_files, 1):
            img_path = os.path.join(folder_path, img_file)
            print(f"[{idx}/{len(image_files)}] Tahlil: {img_file}")

            result = self.analyze_image(img_path, show_details=False)
            if result:
                results_list.append({
                    'file': img_file,
                    'emotion': result['dominant_emotion'],
                    'score': result['emotion'][result['dominant_emotion']],
                    'age': result.get('age'),
                    'gender': result.get('dominant_gender')
                })

        # Hisobot
        if save_report and results_list:
            self._generate_report(results_list)

        return results_list

    def _generate_report(self, results_list):
        """Umumiy hisobot yaratish"""
        print("\n" + "=" * 60)
        print("📊 UMUMIY HISOBOT")
        print("=" * 60)

        # Emotsiyalar statistikasi
        emotion_counts = {}
        for r in results_list:
            emotion = r['emotion']
            emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1

        print("\n🎭 Emotsiyalar taqsimoti:")
        for emotion, count in sorted(emotion_counts.items(),
                                     key=lambda x: x[1], reverse=True):
            percentage = (count / len(results_list)) * 100
            print(f"  {self.emotion_uzbek[emotion]:12} {count:3} ta ({percentage:.1f}%)")

        print("=" * 60 + "\n")


# Foydalanish misollari
if __name__ == "__main__":
    analyzer = AdvancedEmotionAnalyzer()

    # 1. Bitta rasmni tahlil qilish
    print("🎯 BITTA RASM TAHLILI")
    analyzer.analyze_image("/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/face5.jpg")

    # 2. Real-time kamera tahlili (ixtiyoriy)
    # print("\n🎯 REAL-TIME TAHLIL")
    # analyzer.analyze_video_stream(source=0, save_results=True)

    # 3. Bir nechta rasmlarni tahlil qilish (ixtiyoriy)
    # print("\n🎯 BATCH TAHLIL")
    # analyzer.batch_analyze("/home/bahrombek/Downloads/Telegram Desktop/face_recognition_backup_full/")