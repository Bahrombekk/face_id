from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import cv2
import numpy as np
import base64
import os
import ssl

# Sizning modullaringizni import qilish
from faceid.encoder.models.face_encoder import FaceEncoder
from faceid.encoder.database.lmdb_database import EncodingDatabase
from faceid.config.config import Config

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')
CORS(app)

# Global o'zgaruvchilar
config = Config()
face_encoder = FaceEncoder(
    model_name=config.INSIGHTFACE_MODEL,
    det_size=config.DETECTION_SIZE,
    det_thresh=config.DETECTION_THRESHOLD
)
db = EncodingDatabase()


def base64_to_image(base64_string):
    """Base64 stringni OpenCV image ga aylantirish"""
    try:
        if ',' in base64_string:
            base64_string = base64_string.split(',')[1]
        img_data = base64.b64decode(base64_string)
        img_array = np.frombuffer(img_data, dtype=np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        print(f"Base64 to image error: {e}")
        return None


def image_to_base64(image):
    """OpenCV image ni base64 ga aylantirish"""
    try:
        _, buffer = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 85])
        img_base64 = base64.b64encode(buffer).decode('utf-8')
        return f"data:image/jpeg;base64,{img_base64}"
    except Exception as e:
        print(f"Image to base64 error: {e}")
        return None


def check_face_alignment(face, img_width, img_height):
    """Yuzning to'g'ri joylashganligini tekshirish"""
    bbox = face.bbox
    x1, y1, x2, y2 = bbox

    face_width = x2 - x1
    face_height = y2 - y1
    face_center_x = (x1 + x2) / 2
    face_center_y = (y1 + y2) / 2
    img_center_x = img_width / 2
    img_center_y = img_height / 2

    min_face_size = min(img_width, img_height) * 0.35
    max_face_size = min(img_width, img_height) * 0.65
    max_offset_x = img_width * 0.15
    max_offset_y = img_height * 0.15

    alignment_status = {
        'aligned': False,
        'too_small': face_width < min_face_size,
        'too_large': face_width > max_face_size,
        'too_left': face_center_x < (img_center_x - max_offset_x),
        'too_right': face_center_x > (img_center_x + max_offset_x),
        'too_high': face_center_y < (img_center_y - max_offset_y),
        'too_low': face_center_y > (img_center_y + max_offset_y)
    }

    if not any([alignment_status['too_small'], alignment_status['too_large'],
                alignment_status['too_left'], alignment_status['too_right'],
                alignment_status['too_high'], alignment_status['too_low']]):
        alignment_status['aligned'] = True

    return alignment_status


def get_alignment_message(status):
    """Yuz holatiga qarab xabar qaytarish"""
    if status['aligned']:
        return "✅ Juda yaxshi! Shunday turing..."

    messages = []
    if status['too_small']:
        messages.append("📱 Kameraga yaqinroq keling")
    if status['too_large']:
        messages.append("📱 Kameradan uzoqroq turing")
    if status['too_left']:
        messages.append("➡️ Chapga siljing")
    if status['too_right']:
        messages.append("⬅️ O'ngga siljing")
    if status['too_high']:
        messages.append("⬇️ Pastga tushiring")
    if status['too_low']:
        messages.append("⬆️ Yuqoriga ko'taring")

    return " | ".join(messages) if messages else "👤 Yuzingizni to'g'ri joylashtiring"


@app.route('/')
def index():
    return render_template('admin.html')

@app.route('/recognition')
def recognition():
    return render_template('recognition.html')
@app.route('/upload')
def upload():
    """Rasm yuklash sahifasi"""
    return render_template('upload.html')


@app.route('/api/upload_single_image', methods=['POST'])
def upload_single_image():
    """Bitta rasm orqali foydalanuvchi qo'shish"""
    try:
        data = request.json
        user_id = data.get('user_id')
        image_data = data.get('image')

        if not user_id or not image_data:
            return jsonify({
                'success': False,
                'message': 'User ID va rasm kerak!'
            }), 400

        # Rasmni decode qilish
        img = base64_to_image(image_data)
        if img is None:
            return jsonify({
                'success': False,
                'message': 'Rasmni o\'qib bo\'lmadi!'
            }), 400

        # Yuz topish
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        faces = face_encoder.app.get(rgb_img)

        if not faces:
            return jsonify({
                'success': False,
                'message': 'Rasmda yuz topilmadi! Iltimos, yuz aniq ko\'ringan boshqa rasm tanlang.'
            }), 400

        # Eng katta yuzni tanlash
        face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        embedding = face.embedding

        if embedding is None or not isinstance(embedding, np.ndarray):
            return jsonify({
                'success': False,
                'message': 'Yuz kodlanishida xatolik!'
            }), 400

        # Kataloglar yaratish
        user_dir = os.path.join(config.DATASET_DIR, user_id)
        aligned_user_dir = os.path.join(config.ALIGNED_DIR, user_id)
        os.makedirs(user_dir, exist_ok=True)
        os.makedirs(aligned_user_dir, exist_ok=True)

        # Rasmni saqlash
        img_path = os.path.join(user_dir, 'uploaded.jpg')
        cv2.imwrite(img_path, img, [cv2.IMWRITE_JPEG_QUALITY, 95])

        aligned_img_path = os.path.join(aligned_user_dir, 'uploaded.jpg')
        cv2.imwrite(aligned_img_path, img, [cv2.IMWRITE_JPEG_QUALITY, 95])

        # Bazaga qo'shish
        success = db.add_user_encodings(user_id, [embedding])

        if success:
            return jsonify({
                'success': True,
                'message': f'User {user_id} muvaffaqiyatli qo\'shildi!',
                'user_id': user_id
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Bazaga saqlashda xatolik!',
                'user_id': user_id
            }), 500

    except Exception as e:
        print(f"Upload single image error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'Xatolik: {str(e)}',
            'user_id': user_id if 'user_id' in locals() else None
        }), 500


@app.route('/api/add_user', methods=['POST'])
def add_user():
    try:
        data = request.json
        user_id = data.get('user_id')
        images = data.get('images')

        if not user_id or not images:
            return jsonify({'success': False, 'message': 'User ID va rasmlar kerak'}), 400

        user_dir = os.path.join(config.DATASET_DIR, user_id)
        aligned_user_dir = os.path.join(config.ALIGNED_DIR, user_id)
        os.makedirs(user_dir, exist_ok=True)
        os.makedirs(aligned_user_dir, exist_ok=True)

        encodings = []
        saved_count = 0

        for position, base64_img in images.items():
            img = base64_to_image(base64_img)
            if img is None:
                continue

            img_path = os.path.join(user_dir, f"{position}.jpg")
            cv2.imwrite(img_path, img, [cv2.IMWRITE_JPEG_QUALITY, 95])

            rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            faces = face_encoder.app.get(rgb_img)

            if faces:
                face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
                aligned_img_path = os.path.join(aligned_user_dir, f"{position}.jpg")
                cv2.imwrite(aligned_img_path, img, [cv2.IMWRITE_JPEG_QUALITY, 95])
                embedding = face.embedding
                if embedding is not None and isinstance(embedding, np.ndarray):
                    encodings.append(embedding)
                    saved_count += 1

        if len(encodings) == 0:
            return jsonify({
                'success': False,
                'message': 'Hech bir rasmda yuz topilmadi!'
            }), 400

        success = db.add_user_encodings(user_id, encodings)

        if success:
            return jsonify({
                'success': True,
                'message': f'User {user_id} muvaffaqiyatli qo\'shildi! {saved_count}/{len(images)} rasm saqlandi',
                'encodings_count': len(encodings)
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Bazaga saqlashda xatolik'
            }), 500

    except Exception as e:
        print(f"Add user error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/get_users', methods=['GET'])
def get_users():
    try:
        user_ids = db.get_all_user_ids()
        users = []
        for user_id in user_ids:
            encodings = db.get_user_encodings(user_id)
            users.append({
                'id': user_id,
                'encodings_count': len(encodings) if encodings else 0
            })
        return jsonify({'success': True, 'users': users})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/delete_user/<user_id>', methods=['DELETE'])
def delete_user(user_id):
    try:
        import shutil
        success = db.delete_encoding(user_id)
        user_dir = os.path.join(config.DATASET_DIR, user_id)
        aligned_user_dir = os.path.join(config.ALIGNED_DIR, user_id)
        if os.path.exists(user_dir):
            shutil.rmtree(user_dir)
        if os.path.exists(aligned_user_dir):
            shutil.rmtree(aligned_user_dir)
        if success:
            return jsonify({'success': True, 'message': f'User {user_id} o\'chirildi'})
        else:
            return jsonify({'success': False, 'message': 'Bazadan o\'chirishda xatolik'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/recognize_with_alignment', methods=['POST'])
def recognize_with_alignment():
    try:
        data = request.json
        base64_img = data.get('image')

        if not base64_img:
            return jsonify({'success': False, 'message': 'Rasm kerak'}), 400

        img = base64_to_image(base64_img)
        if img is None:
            return jsonify({'success': False, 'message': 'Rasmni o\'qib bo\'lmadi'}), 400

        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_height, img_width = rgb_img.shape[:2]
        faces = face_encoder.app.get(rgb_img)

        if not faces:
            return jsonify({
                'success': True,
                'face_detected': False,
                'aligned': False,
                'message': '👤 Yuzingizni oval ichiga joylashtiring',
                'recognized': False
            })

        face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        alignment_status = check_face_alignment(face, img_width, img_height)
        message = get_alignment_message(alignment_status)

        if not alignment_status['aligned']:
            return jsonify({
                'success': True,
                'face_detected': True,
                'aligned': False,
                'message': message,
                'recognized': False,
                'bbox': face.bbox.tolist()
            })

        face_embedding = face.embedding
        all_user_encodings = db.get_all_user_encodings()

        if not all_user_encodings:
            return jsonify({
                'success': True,
                'face_detected': True,
                'aligned': True,
                'recognized': False,
                'message': '✅ Juda yaxshi! Lekin bazada foydalanuvchilar yo\'q',
                'bbox': face.bbox.tolist()
            })

        best_match = None
        best_score = -1.0
        threshold = config.ENCODING_TOLERANCE

        for user_id, encodings in all_user_encodings.items():
            for encoding in encodings:
                similarity = np.dot(face_embedding, encoding) / (
                        np.linalg.norm(face_embedding) * np.linalg.norm(encoding)
                )
                if similarity > best_score and similarity > threshold:
                    best_score = similarity
                    best_match = user_id

        if best_match:
            confidence = (best_score + 1) / 2
            return jsonify({
                'success': True,
                'face_detected': True,
                'aligned': True,
                'recognized': True,
                'user_id': best_match,
                'confidence': float(confidence),
                'message': f'🎉 Xush kelibsiz, {best_match}!',
                'bbox': face.bbox.tolist()
            })
        else:
            confidence = (best_score + 1) / 2 if best_score > 0 else 0
            return jsonify({
                'success': True,
                'face_detected': True,
                'aligned': True,
                'recognized': False,
                'user_id': None,
                'confidence': float(confidence),
                'message': '❌ Noma\'lum shaxs',
                'bbox': face.bbox.tolist()
            })

    except Exception as e:
        print(f"Recognize error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    try:
        users_count = db.count_users()
        all_encodings = db.get_all_user_encodings()
        total_encodings = sum(len(encs) for encs in all_encodings.values())
        return jsonify({
            'success': True,
            'users_count': users_count,
            'total_encodings': total_encodings
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/identify')
def identify():
    """Rasm yuklash va kimligini aniqlash sahifasi"""
    return render_template('templates/identify.html')


@app.route('/api/identify_face', methods=['POST'])
def identify_face():
    """Rasmdan yuz topib kimligini aniqlash"""
    try:
        data = request.json
        image_data = data.get('image')

        if not image_data:
            return jsonify({
                'success': False,
                'message': 'Rasm kerak!'
            }), 400

        # Rasmni decode qilish
        img = base64_to_image(image_data)
        if img is None:
            return jsonify({
                'success': False,
                'message': "Rasmni o\'qib bo\'lmadi!"
            }), 400

        # Yuz topish
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        faces = face_encoder.app.get(rgb_img)

        if not faces:
            return jsonify({
                'success': False,
                'message': 'Rasmda yuz topilmadi!',
                'face_detected': False
            }), 400

        # Eng katta yuzni tanlash
        face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        face_embedding = face.embedding

        if face_embedding is None or not isinstance(face_embedding, np.ndarray):
            return jsonify({
                'success': False,
                'message': 'Yuz kodlanishida xatolik!',
                'face_detected': True
            }), 400

        # Bazadagi barcha foydalanuvchilar bilan solishtirish
        all_user_encodings = db.get_all_user_encodings()

        if not all_user_encodings:
            return jsonify({
                'success': False,
                'message': 'Bazada foydalanuvchilar yo\'q!',
                'face_detected': True
            }), 404

        best_match = None
        best_score = -1.0
        threshold = config.ENCODING_TOLERANCE

        for user_id, encodings in all_user_encodings.items():
            for encoding in encodings:
                similarity = np.dot(face_embedding, encoding) / (
                        np.linalg.norm(face_embedding) * np.linalg.norm(encoding)
                )
                if similarity > best_score:
                    best_score = similarity
                    if similarity > threshold:
                        best_match = user_id

        if best_match:
            confidence = (best_score + 1) / 2

            # Foydalanuvchining rasmini topish
            user_image = None
            user_dir = os.path.join(config.DATASET_DIR, best_match)
            if os.path.exists(user_dir):
                images = [f for f in os.listdir(user_dir) if f.endswith(('.jpg', '.jpeg', '.png'))]
                if images:
                    img_path = os.path.join(user_dir, images[0])
                    user_img = cv2.imread(img_path)
                    if user_img is not None:
                        user_image = image_to_base64(user_img)

            return jsonify({
                'success': True,
                'face_detected': True,
                'recognized': True,
                'user_id': best_match,
                'confidence': float(confidence),
                'similarity': float(best_score),
                'message': f'Shaxs aniqlandi: {best_match}',
                'user_image': user_image,
                'bbox': face.bbox.tolist()
            })
        else:
            confidence = (best_score + 1) / 2 if best_score > 0 else 0
            return jsonify({
                'success': False,
                'face_detected': True,
                'recognized': False,
                'user_id': None,
                'confidence': float(confidence),
                'similarity': float(best_score),
                'message': 'Noma\'lum shaxs - bazada mos keluvchi topilmadi',
                'bbox': face.bbox.tolist()
            })

    except Exception as e:
        print(f"Identify face error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': f'Xatolik: {str(e)}'
        }), 500


@app.route('/api/identify_batch', methods=['POST'])
def identify_batch():
    """Ko'p rasmlarni bir vaqtda aniqlash"""
    try:
        data = request.json
        images = data.get('images', [])

        if not images:
            return jsonify({
                'success': False,
                'message': 'Rasmlar kerak!'
            }), 400

        results = []
        for idx, image_data in enumerate(images):
            try:
                img = base64_to_image(image_data)
                if img is None:
                    results.append({
                        'index': idx,
                        'success': False,
                        'message': 'Rasmni o\'qib bo\'lmadi'
                    })
                    continue

                rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                faces = face_encoder.app.get(rgb_img)

                if not faces:
                    results.append({
                        'index': idx,
                        'success': False,
                        'message': 'Yuz topilmadi',
                        'face_detected': False
                    })
                    continue

                face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
                face_embedding = face.embedding

                all_user_encodings = db.get_all_user_encodings()
                best_match = None
                best_score = -1.0
                threshold = config.ENCODING_TOLERANCE

                for user_id, encodings in all_user_encodings.items():
                    for encoding in encodings:
                        similarity = np.dot(face_embedding, encoding) / (
                                np.linalg.norm(face_embedding) * np.linalg.norm(encoding)
                        )
                        if similarity > best_score:
                            best_score = similarity
                            if similarity > threshold:
                                best_match = user_id

                if best_match:
                    confidence = (best_score + 1) / 2
                    results.append({
                        'index': idx,
                        'success': True,
                        'recognized': True,
                        'user_id': best_match,
                        'confidence': float(confidence),
                        'similarity': float(best_score)
                    })
                else:
                    results.append({
                        'index': idx,
                        'success': False,
                        'recognized': False,
                        'message': 'Noma\'lum shaxs'
                    })

            except Exception as e:
                results.append({
                    'index': idx,
                    'success': False,
                    'message': str(e)
                })

        return jsonify({
            'success': True,
            'results': results,
            'total': len(images),
            'recognized': sum(1 for r in results if r.get('recognized', False))
        })

    except Exception as e:
        print(f"Identify batch error: {e}")
        return jsonify({
            'success': False,
            'message': f'Xatolik: {str(e)}'
        }), 500

@socketio.on('connect')
def handle_connect():
    print('Client ulandi')
    emit('connected', {'status': 'OK'})


@socketio.on('disconnect')
def handle_disconnect():
    print('Client uzildi')


def get_local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"


if __name__ == '__main__':
    os.makedirs(config.DATASET_DIR, exist_ok=True)
    os.makedirs(config.ALIGNED_DIR, exist_ok=True)
    os.makedirs('templates', exist_ok=True)

    local_ip = get_local_ip()
    use_https = os.path.exists('cert.pem') and os.path.exists('key.pem')

    print("=" * 60)
    print("🚀 Face Recognition Server")
    print("=" * 60)

    if not use_https:
        print("⚠️  SSL sertifikat topilmadi!")
        print("Telefonda ishlatish uchun avval sertifikat yarating:")
        print("   python setup_https.py")
        print("\nHozir HTTP rejimida ishlaymiz (faqat localhost)...")
    else:
        print("🔐 HTTPS rejimi!")

    protocol = "https" if use_https else "http"

    print(f"\n📱 Telefonda:")
    print(f"   {protocol}://{local_ip}:5000")
    print(f"   {protocol}://{local_ip}:5000/recognition")

    print(f"\n💻 Kompyuterda:")
    print(f"   {protocol}://localhost:5000")

    if use_https:
        print("\n⚠️  Birinchi ochganingizda:")
        print("   1. 'Not Secure' ogohlantiradi")
        print("   2. 'Advanced' > 'Proceed' bosing")
        print("   3. Keyin kamera ishlaydi!")

    print("=" * 60)

    if use_https:
        # eventlet bilan SSL ishlatish
        import eventlet
        import eventlet.wsgi

        # SSL wrap qilish
        eventlet_socket = eventlet.listen(('0.0.0.0', 5000))
        eventlet_socket = eventlet.wrap_ssl(
            eventlet_socket,
            certfile='cert.pem',
            keyfile='key.pem',
            server_side=True
        )

        eventlet.wsgi.server(eventlet_socket, app)
    else:
        socketio.run(app, debug=False, host='0.0.0.0', port=5000,
                     allow_unsafe_werkzeug=True)