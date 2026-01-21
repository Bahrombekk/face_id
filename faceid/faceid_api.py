from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from flasgger import Swagger
import base64
import cv2
import numpy as np
import tempfile
import requests
import os
import shutil
import json
import time
import threading
import uuid
from faceid.config.config import Config
from faceid.encoder.models.face_encoder import FaceEncoder
from faceid.encoder.database.lmdb_database import EncodingDatabase
from faceid.emojs.emotion_engine_stable import analyze_emotion_from_image

# =========================
# GLOBALS
# =========================

REALTIME_MODE = False

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Swagger configuration
swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec',
            "route": '/apispec.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/api/docs"
}

swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "Yuzni Tanish API",
        "description": "Yuzni tanish, ro'yxatdan o'tkazish, his-tuyg'u tahlili va yuzlarni solishtirish uchun to'liq API. InsightFace chuqur o'rganish modellaridan foydalaniladi. HTTP, WebSocket va fayl yuklash orqali real vaqt rejimida ishlaydi.",
        "version": "1.0.0",
        "contact": {
            "name": "API Qo'llab-quvvatlash",
            "email": "support@example.com"
        }
    },
    "host": "192.168.136.116:8000",
    "basePath": "/",
    "schemes": ["http"],
    "tags": [
        {
            "name": "Salomatlik va Holat",
            "description": "Tizim holatini tekshirish va rejim boshqaruvi"
        },
        {
            "name": "Yuzni Ro'yxatdan O'tkazish",
            "description": "Yangi yuzlarni bazaga qo'shish endpointlari (base64, URL, fayl)"
        },
        {
            "name": "Yuzni Tanish",
            "description": "Yuzni aniqlash va tasdiqlash endpointlari (base64, URL, fayl)"
        },
        {
            "name": "Yuz Tahlili",
            "description": "His-tuyg'u aniqlash va yuzlarni solishtirish (base64, URL, fayl)"
        },
        {
            "name": "Foydalanuvchi Boshqaruvi",
            "description": "Ro'yxatdan o'tgan foydalanuvchilarni boshqarish va statistika"
        },
        {
            "name": "Baza Amallari",
            "description": "Bazadagi ma'lumotlarni tozalash va boshqarish"
        },
        {
            "name": "Ommaviy Ro'yxatdan O'tkazish",
            "description": "Bir necha foydalanuvchini ommaviy ro'yxatdan o'tkazish"
        }
    ]
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)

config = Config()

encoder = FaceEncoder(
    model_name=config.INSIGHTFACE_MODEL,
    det_size=config.DETECTION_SIZE,
    det_thresh=config.DETECTION_THRESHOLD
)

db = EncodingDatabase()

# =========================
# HELPERS
# =========================

def base64_to_img(data):
    if not data:
        return None
    if "," in data:
        data = data.split(",")[1]
    arr = np.frombuffer(base64.b64decode(data), np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)

def file_to_img(file):
    if file is None or file.filename == '':
        return None
    img_array = np.frombuffer(file.read(), np.uint8)
    return cv2.imdecode(img_array, cv2.IMREAD_COLOR)

def url_to_img(url):
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        img_array = np.frombuffer(response.content, np.uint8)
        return cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    except Exception:
        return None

def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def largest_face(faces):
    return max(
        faces,
        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])
    )

def find_existing_face(embedding):
    users = db.get_all_user_encodings()
    best_user = None
    best_score = -1.0

    for uid, encs in users.items():
        for e in encs:
            s = cosine(embedding, e)
            if s > best_score:
                best_score = s
                best_user = uid

    if best_score > config.ENCODING_TOLERANCE:
        return best_user, best_score

    return None, best_score

# =========================
# SALOMATLIK VA REJIM
# =========================

@app.route("/api/health")
def health():
    """
    Salomatlikni Tekshirish
    ---
    tags:
      - Salomatlik va Holat
    summary: API holatini tekshirish
    description: API ning joriy holatini, faol modelni va ish rejimini qaytaradi
    responses:
      200:
        description: API ishlayapti
        schema:
          type: object
          properties:
            status:
              type: string
              example: OK
              description: Joriy holat
            model:
              type: string
              example: buffalo_l
              description: Faol InsightFace modeli
            realtime_mode:
              type: boolean
              example: false
              description: Real vaqt WebSocket rejimi yoqilganmi
    """
    return jsonify({
        "status": "OK",
        "model": config.INSIGHTFACE_MODEL,
        "realtime_mode": REALTIME_MODE
    })

@app.route("/api/mode", methods=["GET"])
def get_mode():
    """
    Joriy Rejimni Olish
    ---
    tags:
      - Salomatlik va Holat
    summary: Joriy ish rejimini olish
    description: API real vaqt WebSocket rejimida yoki HTTP rejimida ekanligini qaytaradi
    responses:
      200:
        description: Rejim muvaffaqiyatli olingan
        schema:
          type: object
          properties:
            realtime_mode:
              type: boolean
              example: false
              description: True - WebSocket rejimi, False - HTTP rejimi
    """
    return jsonify({"realtime_mode": REALTIME_MODE})

@app.route("/api/mode", methods=["POST"])
def set_mode():
    """
    Ish Rejimni O'rnatish
    ---
    tags:
      - Salomatlik va Holat
    summary: HTTP va WebSocket o'rtasida o'tish
    description: Real vaqt WebSocket rejimini yoqish/yopish. Yoqilganda, tanish faqat WebSocket orqali ishlaydi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - realtime_mode
          properties:
            realtime_mode:
              type: boolean
              example: true
              description: True - WebSocket rejimi, False - HTTP rejimi
    responses:
      200:
        description: Rejim yangilandi
        schema:
          type: object
          properties:
            status:
              type: string
              example: UPDATED
            realtime_mode:
              type: boolean
              example: true
      400:
        description: Kerakli parametr yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: realtime_mode_required
    """
    global REALTIME_MODE
    data = request.json or {}
    if "realtime_mode" not in data:
        return jsonify({"error": "realtime_mode_required"}), 400

    REALTIME_MODE = bool(data["realtime_mode"])
    return jsonify({"status": "UPDATED", "realtime_mode": REALTIME_MODE})

# =========================
# YUZNI RO'YXATDAN O'TKAZISH
# =========================

@app.route("/api/enroll/single", methods=["POST"])
def enroll_single():
    """
    Bitta Yuzni Ro'yxatdan O'tkazish (Base64/URL)
    ---
    tags:
      - Yuzni Ro'yxatdan O'tkazish
    summary: Yangi yuzni bazaga qo'shish
    description: |
      Bitta foydalanuvchining yuzini ro'yxatdan o'tkazadi. Eng katta yuzni tanlaydi, embedding chiqaradi va takrorlanmagan bo'lsa saqlaydi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - user_id
            - image
          properties:
            user_id:
              type: string
              example: john_doe_123
              description: Foydalanuvchi ID
            image:
              type: string
              example: data:image/jpeg;base64,/9j/4AAQSkZJRg...
              description: Base64 yoki URL
    responses:
      200:
        description: Muvaffaqiyatli qo'shildi
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            user_id:
              type: string
              example: john_doe_123
      400:
        description: Xato - parametrlar yo'q yoki yuz topilmadi
        schema:
          type: object
          properties:
            error:
              type: string
              example: FACE_NOT_FOUND
      409:
        description: Yuz allaqachon mavjud
        schema:
          type: object
          properties:
            error:
              type: string
              example: FACE_ALREADY_EXISTS
            matched_user_id:
              type: string
              example: existing_user_456
            confidence:
              type: number
              example: 0.92
    """
    data = request.json
    user_id = data.get("user_id")
    image_input = data.get("image")

    if not user_id or not image_input:
        return jsonify({"error": "user_id_and_image_required"}), 400

    if image_input.startswith("http"):
        img = url_to_img(image_input)
    else:
        img = base64_to_img(image_input)

    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        return jsonify({"error": "FACE_NOT_FOUND"}), 400

    face = largest_face(faces)
    emb = face.embedding

    exists, score = find_existing_face(emb)
    if exists:
        return jsonify({
            "error": "FACE_ALREADY_EXISTS",
            "matched_user_id": exists,
            "confidence": float((score + 1) / 2)
        }), 409

    db.add_user_encodings(user_id, [emb])

    return jsonify({
        "success": True,
        "user_id": user_id
    })

@app.route("/api/enroll/upload", methods=["POST"])
def enroll_upload():
    """
    Bitta Yuzni Ro'yxatdan O'tkazish (Fayl Yuklash)
    ---
    tags:
      - Yuzni Ro'yxatdan O'tkazish
    summary: Fayl orqali yuzni ro'yxatdan o'tkazish
    description: |
      Fayl yuklab, yuzni ro'yxatdan o'tkazadi. Eng katta yuzni tanlaydi va bazaga qo'shadi.
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: Rasim fayli (jpg, png)
      - name: user_id
        in: formData
        type: string
        required: true
        description: Foydalanuvchi ID
    responses:
      200:
        description: Muvaffaqiyatli qo'shildi
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            user_id:
              type: string
              example: john_doe_123
      400:
        description: Xato - fayl yoki user_id yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: file_or_user_id_required
      409:
        description: Yuz allaqachon mavjud
        schema:
          type: object
          properties:
            error:
              type: string
              example: FACE_ALREADY_EXISTS
            matched_user_id:
              type: string
              example: existing_user_456
            confidence:
              type: number
              example: 0.92
    """
    if 'file' not in request.files or 'user_id' not in request.form:
        return jsonify({"error": "file_or_user_id_required"}), 400

    file = request.files['file']
    user_id = request.form['user_id']

    img = file_to_img(file)
    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        return jsonify({"error": "FACE_NOT_FOUND"}), 400

    face = largest_face(faces)
    emb = face.embedding

    exists, score = find_existing_face(emb)
    if exists:
        return jsonify({
            "error": "FACE_ALREADY_EXISTS",
            "matched_user_id": exists,
            "confidence": float((score + 1) / 2)
        }), 409

    db.add_user_encodings(user_id, [emb])

    return jsonify({
        "success": True,
        "user_id": user_id
    })

# =========================
# YUZNI TANISH
# =========================

@app.route("/api/recognize", methods=["POST"])
def recognize():
    """
    Yuzni Tanish (Base64/URL, HTTP Rejimi)
    ---
    tags:
      - Yuzni Tanish
    summary: Rasimdan shaxsni aniqlash
    description: |
      Ro'yxatdan o'tgan yuzlarga solishtirib, shaxsni tanlaydi. Real vaqt rejimida ishlamaydi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - image
          properties:
            image:
              type: string
              example: data:image/jpeg;base64,/9j/4AAQSkZJRg...
              description: Base64 yoki URL
    responses:
      200:
        description: Tanish yakunlandi
        schema:
          type: object
          properties:
            recognized:
              type: boolean
              example: true
            user_id:
              type: string
              example: john_doe_123
            confidence:
              type: number
              example: 0.876
            bbox:
              type: array
              example: [120, 80, 320, 280]
      400:
        description: Rasim yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: image_required
      409:
        description: Real vaqt rejimi yoqilgan
        schema:
          type: object
          properties:
            error:
              type: string
              example: REALTIME_MODE_ENABLED
    """
    if REALTIME_MODE:
        return jsonify({"error": "REALTIME_MODE_ENABLED"}), 409

    data = request.json or {}
    image_input = data.get("image")

    if not image_input:
        return jsonify({"error": "image_required"}), 400

    if image_input.startswith("http"):
        img = url_to_img(image_input)
    else:
        img = base64_to_img(image_input)

    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if not faces:
        return jsonify({"recognized": False})

    face = largest_face(faces)
    user, score = find_existing_face(face.embedding)

    if user:
        return jsonify({
            "recognized": True,
            "user_id": user,
            "confidence": round((score + 1) / 2, 3),
            "bbox": face.bbox.tolist()
        })

    return jsonify({
        "recognized": False,
        "bbox": face.bbox.tolist()
    })

@app.route("/api/recognize/upload", methods=["POST"])
def recognize_upload():
    """
    Yuzni Tanish (Fayl Yuklash, HTTP Rejimi)
    ---
    tags:
      - Yuzni Tanish
    summary: Fayl orqali yuzni tanish
    description: |
      Yuklangan fayldan yuzni tanlaydi. Real vaqt rejimida ishlamaydi.
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: Rasim fayli
    responses:
      200:
        description: Tanish yakunlandi
        schema:
          type: object
          properties:
            recognized:
              type: boolean
              example: true
            user_id:
              type: string
              example: john_doe_123
            confidence:
              type: number
              example: 0.876
            bbox:
              type: array
              example: [120, 80, 320, 280]
      400:
        description: Fayl yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: file_required
    """
    if 'file' not in request.files:
        return jsonify({"error": "file_required"}), 400

    file = request.files['file']

    img = file_to_img(file)
    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if not faces:
        return jsonify({"recognized": False})

    face = largest_face(faces)
    user, score = find_existing_face(face.embedding)

    if user:
        return jsonify({
            "recognized": True,
            "user_id": user,
            "confidence": round((score + 1) / 2, 3),
            "bbox": face.bbox.tolist()
        })

    return jsonify({
        "recognized": False,
        "bbox": face.bbox.tolist()
    })

@app.route("/api/check-face", methods=["POST"])
def check_face():
    """
    Yuz Mavjudligini Tekshirish (Base64/URL)
    ---
    tags:
      - Yuzni Tanish
    summary: Yuz bazada mavjudligini tekshirish
    description: |
      Berilgan rasimdagi yuz ro'yxatdan o'tganmi, tekshiradi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - image
          properties:
            image:
              type: string
              example: data:image/jpeg;base64,/9j/4AAQSkZJRg...
              description: Base64 yoki URL
    responses:
      200:
        description: Tekshirish yakunlandi
        schema:
          type: object
          properties:
            exists:
              type: boolean
              example: true
            user_id:
              type: string
              example: john_doe_123
            confidence:
              type: number
              example: 0.91
      400:
        description: Rasim yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: image_required
    """
    data = request.json
    if not data or "image" not in data:
        return jsonify({"error": "image_required"}), 400

    image_input = data["image"]

    if image_input.startswith("http"):
        img = url_to_img(image_input)
    else:
        img = base64_to_img(image_input)

    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        return jsonify({"exists": False})

    face = largest_face(faces)
    user, score = find_existing_face(face.embedding)

    if user:
        return jsonify({
            "exists": True,
            "user_id": user,
            "confidence": float((score + 1) / 2)
        })

    return jsonify({"exists": False})

# =========================
# YUZ TAHLILI
# =========================

@app.route("/api/analyze-emotion", methods=["POST"])
def analyze_emotion_api():
    """
    Yuz His-tuyg'usini Tahlil Qilish (Base64/URL)
    ---
    tags:
      - Yuz Tahlili
    summary: Yuzdan his-tuyg'ularni aniqlash
    description: |
      Chuqur o'rganish modellaridan foydalanib, his-tuyg'ularni aniqlaydi (Happy, Sad, Angry va boshqalar).
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - image
          properties:
            image:
              type: string
              example: data:image/jpeg;base64,/9j/4AAQSkZJRg...
              description: Base64 yoki URL
    responses:
      200:
        description: Tahlil yakunlandi
        schema:
          type: object
          properties:
            status:
              type: string
              example: OK
            dominant_emotion:
              type: string
              example: happy
            emotion:
              type: object
              properties:
                angry:
                  type: number
                  example: 0.05
                happy:
                  type: number
                  example: 0.85
      400:
        description: Xato
        schema:
          type: object
          properties:
            status:
              type: string
              example: ERROR
            message:
              type: string
              example: image_required
    """
    data = request.json or {}
    image_input = data.get("image")

    if not image_input:
        return jsonify({
            "status": "ERROR",
            "message": "image_required"
        }), 400

    if image_input.startswith("http"):
        img = url_to_img(image_input)
    else:
        img = base64_to_img(image_input)

    if img is None:
        return jsonify({"status": "ERROR", "message": "invalid_image"}), 400

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        cv2.imwrite(tmp.name, img)
        tmp_path = tmp.name

    emotion_result = analyze_emotion_from_image(tmp_path)
    os.remove(tmp_path)

    return jsonify({
        "status": "OK",
        "dominant_emotion": emotion_result["dominant_emotion"],
        "emotion": emotion_result["emotion"]
    })

@app.route("/api/analyze-emotion/upload", methods=["POST"])
def analyze_emotion_upload():
    """
    Yuz His-tuyg'usini Tahlil Qilish (Fayl Yuklash)
    ---
    tags:
      - Yuz Tahlili
    summary: Fayl orqali his-tuyg'ularni aniqlash
    description: |
      Yuklangan fayldan his-tuyg'ularni tahlil qiladi.
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: Rasim fayli
    responses:
      200:
        description: Tahlil yakunlandi
        schema:
          type: object
          properties:
            status:
              type: string
              example: OK
            dominant_emotion:
              type: string
              example: happy
            emotion:
              type: object
              properties:
                angry:
                  type: number
                  example: 0.05
                happy:
                  type: number
                  example: 0.85
      400:
        description: Fayl yo'q
        schema:
          type: object
          properties:
            status:
              type: string
              example: ERROR
            message:
              type: string
              example: file_required
    """
    if 'file' not in request.files:
        return jsonify({
            "status": "ERROR",
            "message": "file_required"
        }), 400

    file = request.files['file']

    img = file_to_img(file)
    if img is None:
        return jsonify({"status": "ERROR", "message": "invalid_image"}), 400

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        cv2.imwrite(tmp.name, img)
        tmp_path = tmp.name

    emotion_result = analyze_emotion_from_image(tmp_path)
    os.remove(tmp_path)

    return jsonify({
        "status": "OK",
        "dominant_emotion": emotion_result["dominant_emotion"],
        "emotion": emotion_result["emotion"]
    })

@app.route("/api/compare-faces", methods=["POST"])
def compare_multiple_faces():
    """
    Bir Rasmni Ko'p Rasmlar Bilan Solishtirish
    ---
    tags:
      - Yuz Tahlili
    summary: Bir rasmni bir nechta rasmlar bilan solishtirish
    description: |
      Kameradan olingan rasmni bazadagi barcha rasmlar bilan solishtirib,
      eng yuqori o'xshashlikni topadi va barcha natijalarni qaytaradi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - live_image
            - stored_images
          properties:
            live_image:
              type: string
              description: Kameradan olingan rasm (base64 yoki URL)
              example: data:image/jpeg;base64,/9j/...
            stored_images:
              type: array
              description: Bazadagi rasmlar (1-10 ta)
              minItems: 1
              maxItems: 10
              items:
                type: object
                properties:
                  id:
                    type: string
                    description: Rasim identifikatori
                    example: user123_photo1
                  image:
                    type: string
                    description: Rasm (base64 yoki URL)
                    example: data:image/jpeg;base64,/9j/...
    responses:
      200:
        description: Solishtirish muvaffaqiyatli
        schema:
          type: object
          properties:
            best_match:
              type: object
              description: Eng yaxshi natija
              properties:
                image_id:
                  type: string
                  example: user123_photo3
                similarity_score:
                  type: number
                  example: 0.8756
                probability_percent:
                  type: number
                  example: 93.78
                same_person:
                  type: boolean
                  example: true
            all_results:
              type: array
              description: Barcha natijalar (yuqoridan pastga tartiblangan)
              items:
                type: object
                properties:
                  image_id:
                    type: string
                  similarity_score:
                    type: number
                  probability_percent:
                    type: number
                  same_person:
                    type: boolean
      400:
        description: Xato
        schema:
          type: object
          properties:
            error:
              type: string
    """
    data = request.json or {}

    live_image_input = data.get("live_image")
    stored_images = data.get("stored_images", [])

    # Validatsiya
    if not live_image_input:
        return jsonify({"error": "live_image_required"}), 400

    if not stored_images or not isinstance(stored_images, list):
        return jsonify({"error": "stored_images_required_as_array"}), 400

    if len(stored_images) > 10:
        return jsonify({"error": "max_10_images_allowed"}), 400

    # Live rasmni yuklash
    if live_image_input.startswith("http"):
        live_img = url_to_img(live_image_input)
    else:
        live_img = base64_to_img(live_image_input)

    if live_img is None:
        return jsonify({"error": "invalid_live_image"}), 400

    # Live rasmdagi yuzni topish
    live_faces = encoder.app.get(cv2.cvtColor(live_img, cv2.COLOR_BGR2RGB))
    if not live_faces:
        return jsonify({"error": "NO_FACE_IN_LIVE_IMAGE"}), 400

    live_embedding = largest_face(live_faces).embedding

    # Barcha rasmlar bilan solishtirish
    results = []

    for idx, stored_item in enumerate(stored_images):
        image_id = stored_item.get("id", f"image_{idx}")
        stored_image_input = stored_item.get("image")

        if not stored_image_input:
            results.append({
                "image_id": image_id,
                "error": "image_data_missing",
                "similarity_score": -1,
                "probability_percent": 0,
                "same_person": False
            })
            continue

        # Rasmni yuklash
        try:
            if stored_image_input.startswith("http"):
                stored_img = url_to_img(stored_image_input)
            else:
                stored_img = base64_to_img(stored_image_input)

            if stored_img is None:
                results.append({
                    "image_id": image_id,
                    "error": "invalid_image",
                    "similarity_score": -1,
                    "probability_percent": 0,
                    "same_person": False
                })
                continue

            # Yuzni topish
            stored_faces = encoder.app.get(cv2.cvtColor(stored_img, cv2.COLOR_BGR2RGB))
            if not stored_faces:
                results.append({
                    "image_id": image_id,
                    "error": "NO_FACE_FOUND",
                    "similarity_score": -1,
                    "probability_percent": 0,
                    "same_person": False
                })
                continue

            stored_embedding = largest_face(stored_faces).embedding

            # O'xshashlikni hisoblash
            similarity = cosine(live_embedding, stored_embedding)
            probability = round((similarity + 1) / 2 * 100, 2)
            same_person = similarity > config.ENCODING_TOLERANCE

            results.append({
                "image_id": image_id,
                "similarity_score": round(similarity, 4),
                "probability_percent": probability,
                "same_person": same_person
            })

        except Exception as e:
            results.append({
                "image_id": image_id,
                "error": str(e),
                "similarity_score": -1,
                "probability_percent": 0,
                "same_person": False
            })

    # Muvaffaqiyatli natijalarni filtrlaymiz
    valid_results = [r for r in results if "error" not in r]

    if not valid_results:
        return jsonify({
            "error": "NO_VALID_COMPARISONS",
            "all_results": results
        }), 400

    # Eng yaxshi natijani topamiz
    best_match = max(valid_results, key=lambda x: x["similarity_score"])

    # Natijalarni o'xshashlik bo'yicha tartiblash
    sorted_results = sorted(results, key=lambda x: x.get("similarity_score", -1), reverse=True)

    return jsonify({
        "best_match": best_match,
        "all_results": sorted_results,
        "total_compared": len(valid_results),
        "total_images": len(stored_images)
    })


# Qo'shimcha: Bitta yordamchi funksiya - eng katta yuzni topish
def largest_face(faces):
    """Eng katta yuzni qaytaradi"""
    return max(faces, key=lambda face: face.bbox[2] * face.bbox[3])
@app.route("/api/compare-faces/upload", methods=["POST"])
def compare_faces_upload():
    """
    Ikki Yuzni Solishtirish (Fayl Yuklash)
    ---
    tags:
      - Yuz Tahlili
    summary: Ikki fayl orqali yuzlarni solishtirish
    description: |
      Ikki yuklangan faylni solishtirib, o'xshashlikni qaytaradi.
    consumes:
      - multipart/form-data
    parameters:
      - name: file1
        in: formData
        type: file
        required: true
        description: Birinchi rasim fayli
      - name: file2
        in: formData
        type: file
        required: true
        description: Ikkinchi rasim fayli
    responses:
      200:
        description: Solishtirish yakunlandi
        schema:
          type: object
          properties:
            similarity_score:
              type: number
              example: 0.8234
            probability_percent:
              type: number
              example: 91.17
            same_person:
              type: boolean
              example: true
      400:
        description: Fayllar yo'q
        schema:
          type: object
          properties:
            error:
              type: string
              example: file1_and_file2_required
    """
    if 'file1' not in request.files or 'file2' not in request.files:
        return jsonify({"error": "file1_and_file2_required"}), 400

    file1 = request.files['file1']
    file2 = request.files['file2']

    img1 = file_to_img(file1)
    img2 = file_to_img(file2)

    if img1 is None or img2 is None:
        return jsonify({"error": "invalid_image"}), 400

    faces1 = encoder.app.get(cv2.cvtColor(img1, cv2.COLOR_BGR2RGB))
    faces2 = encoder.app.get(cv2.cvtColor(img2, cv2.COLOR_BGR2RGB))

    if not faces1 or not faces2:
        return jsonify({"error": "FACE_NOT_FOUND"}), 400

    emb1 = largest_face(faces1).embedding
    emb2 = largest_face(faces2).embedding

    similarity = cosine(emb1, emb2)
    probability = round((similarity + 1) / 2 * 100, 2)

    return jsonify({
        "similarity_score": round(similarity, 4),
        "probability_percent": probability,
        "same_person": similarity > config.ENCODING_TOLERANCE
    })

@app.route("/api/face-inspect", methods=["POST"])
def face_inspect():
    """
    To'liq Yuz Tekshiruvi (Base64/URL)
    ---
    tags:
      - Yuz Tahlili
    summary: Yuzni aniqlash → tanish → his-tuyg'u tahlili
    description: |
      Bitta so'rovda yuzni topadi, tanlaydi va his-tuyg'ularni tahlil qiladi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - image
          properties:
            image:
              type: string
              example: data:image/jpeg;base64,/9j/4AAQSkZJRg...
              description: Base64 yoki URL
    responses:
      200:
        description: Tekshiruv natijasi
        schema:
          type: object
          properties:
            face_detected:
              type: boolean
              example: true
            recognized:
              type: boolean
              example: false
            user_id:
              type: string
              example: john_doe_123
            confidence:
              type: number
              example: 0.91
            emotion:
              type: object
              properties:
                dominant_emotion:
                  type: string
                  example: happy
                scores:
                  type: object
      400:
        description: Xato
    """
    data = request.json or {}
    image_input = data.get("image")

    if not image_input:
        return jsonify({"error": "image_required"}), 400

    if image_input.startswith("http"):
        img = url_to_img(image_input)
    else:
        img = base64_to_img(image_input)

    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        return jsonify({
            "face_detected": False
        })

    face = largest_face(faces)

    user_id, score = find_existing_face(face.embedding)

    result = {
        "face_detected": True,
        "recognized": False
    }

    if user_id:
        result.update({
            "recognized": True,
            "user_id": user_id,
            "confidence": round((score + 1) / 2, 3)
        })

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        cv2.imwrite(tmp.name, img)
        tmp_path = tmp.name

    emotion_result = analyze_emotion_from_image(tmp_path)
    os.remove(tmp_path)

    result["emotion"] = {
        "dominant_emotion": emotion_result["dominant_emotion"],
        "scores": emotion_result["emotion"]
    }

    return jsonify(result)

@app.route("/api/face-inspect/upload", methods=["POST"])
def face_inspect_upload():
    """
    To'liq Yuz Tekshiruvi (Fayl Yuklash)
    ---
    tags:
      - Yuz Tahlili
    summary: Fayl orqali to'liq yuz tekshiruvi
    description: |
      Yuklangan fayldan yuzni topadi, tanlaydi va his-tuyg'ularni tahlil qiladi.
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: Rasim fayli
    responses:
      200:
        description: Tekshiruv natijasi
        schema:
          type: object
          properties:
            face_detected:
              type: boolean
              example: true
            recognized:
              type: boolean
              example: false
            user_id:
              type: string
              example: john_doe_123
            confidence:
              type: number
              example: 0.91
            emotion:
              type: object
              properties:
                dominant_emotion:
                  type: string
                  example: happy
                scores:
                  type: object
      400:
        description: Xato
    """
    if 'file' not in request.files:
        return jsonify({"error": "file_required"}), 400

    file = request.files['file']

    img = file_to_img(file)
    if img is None:
        return jsonify({"error": "invalid_image"}), 400

    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        return jsonify({
            "face_detected": False
        })

    face = largest_face(faces)

    user_id, score = find_existing_face(face.embedding)

    result = {
        "face_detected": True,
        "recognized": False
    }

    if user_id:
        result.update({
            "recognized": True,
            "user_id": user_id,
            "confidence": round((score + 1) / 2, 3)
        })

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        cv2.imwrite(tmp.name, img)
        tmp_path = tmp.name

    emotion_result = analyze_emotion_from_image(tmp_path)
    os.remove(tmp_path)

    result["emotion"] = {
        "dominant_emotion": emotion_result["dominant_emotion"],
        "scores": emotion_result["emotion"]
    }

    return jsonify(result)

# =========================
# OMM AVI Y RO'YXATDAN O'TKAZISH
# =========================

@app.route("/api/enroll/from-json", methods=["POST"])
def enroll_from_json():
    """
    JSON dan Ommaviy Ro'yxatdan O'tkazish (URL lar)
    ---
    tags:
      - Ommaviy Ro'yxatdan O'tkazish
    summary: JSON massividan foydalanuvchilarni ro'yxatdan o'tkazish
    description: |
      JSON massivida URL lar bilan foydalanuvchilarni ommaviy qo'shadi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: array
          items:
            type: object
            required:
              - full_name
              - photo
            properties:
              full_name:
                type: string
                example: John Doe
              photo:
                type: string
                example: https://example.com/photos/john_doe.jpg
    responses:
      200:
        description: Ommaviy ro'yxatdan o'tkazish yakunlandi
        schema:
          type: object
          properties:
            total:
              type: integer
              example: 10
            added:
              type: array
              items:
                type: string
              example: ["John Doe"]
            failed:
              type: array
              items:
                type: string
              example: ["Bob Johnson"]
            details:
              type: array
              items:
                type: object
                properties:
                  user_id:
                    type: string
                  reason:
                    type: string
    """
    data = request.json
    if not isinstance(data, list):
        return jsonify({"error": "list_required"}), 400

    added, failed, details = [], [], []

    for item in data:
        user_id = item.get("full_name")
        url = item.get("photo")

        try:
            r = requests.get(url, timeout=10)
            img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
            faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

            if not faces:
                raise Exception("FACE_NOT_FOUND")

            emb = largest_face(faces).embedding
            exists, _ = find_existing_face(emb)

            if exists:
                raise Exception(f"ALREADY_EXISTS:{exists}")

            db.add_user_encodings(user_id, [emb])
            added.append(user_id)

        except Exception as e:
            failed.append(user_id)
            details.append({"user_id": user_id, "reason": str(e)})

    return jsonify({
        "total": len(data),
        "added": added,
        "failed": failed,
        "details": details
    })

@app.route("/api/enroll/upload-json", methods=["POST"])
def enroll_upload_json():
    """
    JSON Fayl Yuklash orqali Ommaviy Ro'yxatdan O'tkazish
    ---
    tags:
      - Ommaviy Ro'yxatdan O'tkazish
    summary: JSON fayl yuklab ommaviy ro'yxatdan o'tkazish
    description: |
      JSON fayl yuklab, undagi URL larni qayta ishlaydi. Katta fayllar uchun (60,000+).
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: JSON fayl (full_name va photo URL)
      - name: batch_size
        in: formData
        type: integer
        required: false
        default: 100
        description: Batch hajmi
    responses:
      200:
        description: Yakunlandi
        schema:
          type: object
          properties:
            total:
              type: integer
              example: 60000
            added:
              type: array
              items:
                type: string
            failed:
              type: array
              items:
                type: string
            details:
              type: array
              items:
                type: object
            processing_time:
              type: number
              example: 3600.5
            success_rate:
              type: string
              example: "95.00%"
    """
    start_time = time.time()

    if 'file' not in request.files:
        return jsonify({"error": "no_file_provided"}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({"error": "empty_filename"}), 400

    if not file.filename.endswith('.json'):
        return jsonify({"error": "invalid_file_type", "message": "Only JSON files are accepted"}), 400

    try:
        file_content = file.read()
        data = json.loads(file_content)

        if not isinstance(data, list):
            return jsonify({"error": "list_required", "message": "JSON file must contain an array"}), 400

        batch_size = request.form.get('batch_size', 100, type=int)

        added, failed, details = [], [], []
        total = len(data)

        processed = 0

        for item in data:
            processed += 1
            user_id = item.get("full_name")
            url = item.get("photo")

            if processed % batch_size == 0:
                print(f"Progress: {processed}/{total} users processed ({(processed / total) * 100:.1f}%)")

            try:
                r = requests.get(url, timeout=10)
                img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
                faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

                if not faces:
                    raise Exception("FACE_NOT_FOUND")

                emb = largest_face(faces).embedding
                exists, _ = find_existing_face(emb)

                if exists:
                    raise Exception(f"ALREADY_EXISTS:{exists}")

                db.add_user_encodings(user_id, [emb])
                added.append(user_id)

            except Exception as e:
                failed.append(user_id)
                details.append({"user_id": user_id, "reason": str(e)})

        processing_time = time.time() - start_time

        return jsonify({
            "total": total,
            "added": added,
            "failed": failed,
            "details": details,
            "processing_time": round(processing_time, 2),
            "success_rate": f"{(len(added) / total) * 100:.2f}%"
        })

    except json.JSONDecodeError as e:
        return jsonify({"error": "invalid_json", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"error": "processing_failed", "message": str(e)}), 500

@app.route("/api/enroll/upload-json-async", methods=["POST"])
def enroll_upload_json_async():
    """
    JSON Fayl Yuklash (Async Ommaviy Ro'yxatdan O'tkazish)
    ---
    tags:
      - Ommaviy Ro'yxatdan O'tkazish
    summary: JSON faylni fon rejimida qayta ishlash
    description: |
      Katta fayllar uchun (10,000+). Task ID qaytaradi, statusni tekshirish uchun /api/enroll/task-status/{task_id}.
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: JSON fayl
    responses:
      202:
        description: Task qabul qilindi
        schema:
          type: object
          properties:
            task_id:
              type: string
              example: "task_abc123"
            status:
              type: string
              example: "processing"
            total_users:
              type: integer
              example: 60000
            message:
              type: string
              example: "Task started. Use GET /api/enroll/task-status/{task_id}"
    """
    if 'file' not in request.files:
        return jsonify({"error": "no_file_provided"}), 400

    file = request.files['file']

    if not file.filename.endswith('.json'):
        return jsonify({"error": "invalid_file_type"}), 400

    try:
        file_content = file.read()
        data = json.loads(file_content)

        if not isinstance(data, list):
            return jsonify({"error": "list_required"}), 400

        task_id = f"task_{uuid.uuid4().hex[:12]}"

        if not hasattr(app, 'tasks'):
            app.tasks = {}

        app.tasks[task_id] = {
            "status": "processing",
            "total": len(data),
            "processed": 0,
            "added": [],
            "failed": [],
            "details": []
        }

        def process_bulk_enrollment():
            for item in data:
                user_id = item.get("full_name")
                url = item.get("photo")

                try:
                    r = requests.get(url, timeout=10)
                    img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
                    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

                    if not faces:
                        raise Exception("FACE_NOT_FOUND")

                    emb = largest_face(faces).embedding
                    exists, _ = find_existing_face(emb)

                    if exists:
                        raise Exception(f"ALREADY_EXISTS:{exists}")

                    db.add_user_encodings(user_id, [emb])
                    app.tasks[task_id]["added"].append(user_id)

                except Exception as e:
                    app.tasks[task_id]["failed"].append(user_id)
                    app.tasks[task_id]["details"].append({"user_id": user_id, "reason": str(e)})

                finally:
                    app.tasks[task_id]["processed"] += 1

            app.tasks[task_id]["status"] = "completed"

        thread = threading.Thread(target=process_bulk_enrollment)
        thread.daemon = True
        thread.start()

        return jsonify({
            "task_id": task_id,
            "status": "processing",
            "total_users": len(data),
            "message": f"Task started. Use GET /api/enroll/task-status/{task_id} to check progress"
        }), 202

    except Exception as e:
        return jsonify({"error": "processing_failed", "message": str(e)}), 500

@app.route("/api/enroll/task-status/<task_id>", methods=["GET"])
def get_task_status(task_id):
    """
    Async Task Holatini Tekshirish
    ---
    tags:
      - Ommaviy Ro'yxatdan O'tkazish
    summary: Ommaviy ro'yxatdan o'tkazish task holatini olish
    parameters:
      - name: task_id
        in: path
        type: string
        required: true
        description: Task ID
    responses:
      200:
        description: Task holati
        schema:
          type: object
          properties:
            task_id:
              type: string
            status:
              type: string
              enum: [processing, completed]
            total:
              type: integer
            processed:
              type: integer
            added:
              type: integer
            failed:
              type: integer
            progress:
              type: string
              example: "45.5%"
            details:
              type: array
              items:
                type: object
    """
    if not hasattr(app, 'tasks') or task_id not in app.tasks:
        return jsonify({"error": "task_not_found"}), 404

    task = app.tasks[task_id]
    progress = (task["processed"] / task["total"]) * 100 if task["total"] > 0 else 0

    return jsonify({
        "task_id": task_id,
        "status": task["status"],
        "total": task["total"],
        "processed": task["processed"],
        "added": len(task["added"]),
        "failed": len(task["failed"]),
        "progress": f"{progress:.2f}%",
        "details": task["details"] if task["status"] == "completed" else []
    })

@app.route("/api/enroll/from-folder", methods=["POST"])
def enroll_from_folder():
    """
    Papkadan Ommaviy Ro'yxatdan O'tkazish
    ---
    tags:
      - Ommaviy Ro'yxatdan O'tkazish
    summary: Lokal papkadan yuzlarni ro'yxatdan o'tkazish
    description: |
      Serverdagi papkadan rasimlarni o'qib, fayl nomi user_id sifatida ishlatadi.
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - folder_path
          properties:
            folder_path:
              type: string
              example: /path/to/faces/folder
    responses:
      200:
        description: Papka qayta ishlandi
        schema:
          type: object
          properties:
            folder:
              type: string
            total_files:
              type: integer
            added_count:
              type: integer
            failed_count:
              type: integer
            added_users:
              type: array
              items:
                type: string
            failed_users:
              type: array
              items:
                type: string
            details:
              type: array
              items:
                type: object
    """
    data = request.json or {}
    folder_path = data.get("folder_path")

    if not folder_path:
        return jsonify({"error": "folder_path_required"}), 400

    if not os.path.isdir(folder_path):
        return jsonify({"error": "folder_not_found"}), 400

    added_users = []
    failed_users = []
    details = []

    for filename in os.listdir(folder_path):
        if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
            continue

        user_id = os.path.splitext(filename)[0]
        image_path = os.path.join(folder_path, filename)

        try:
            img = cv2.imread(image_path)
            if img is None:
                raise Exception("IMAGE_READ_FAILED")

            faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            if not faces:
                raise Exception("FACE_NOT_FOUND")

            face = largest_face(faces)
            emb = face.embedding

            exists, matched_score = find_existing_face(emb)
            if exists:
                raise Exception(f"FACE_ALREADY_EXISTS:{exists}")

            db.add_user_encodings(user_id, [emb])
            added_users.append(user_id)

        except Exception as e:
            failed_users.append(user_id)
            details.append({
                "user_id": user_id,
                "reason": str(e)
            })

    return jsonify({
        "folder": folder_path,
        "total_files": len(os.listdir(folder_path)),
        "added_count": len(added_users),
        "failed_count": len(failed_users),
        "added_users": added_users,
        "failed_users": failed_users,
        "details": details
    })

# =========================
# FOYDALANUVCHI BOSHQARUVI
# =========================

@app.route("/api/users")
def users():
    """
    Barcha Foydalanuvchilarni Ro'yxat
    ---
    tags:
      - Foydalanuvchi Boshqaruvi
    summary: Ro'yxatdan o'tgan foydalanuvchilarni ko'rish
    description: Bazadagi barcha foydalanuvchilar va ularning yuz sonini qaytaradi
    responses:
      200:
        description: Ro'yxat
        schema:
          type: array
          items:
            type: object
            properties:
              user_id:
                type: string
                example: john_doe_123
              faces:
                type: integer
                example: 1
    """
    return jsonify([
        {"user_id": uid, "faces": len(encs)}
        for uid, encs in db.get_all_user_encodings().items()
    ])

@app.route("/api/users/<user_id>", methods=["DELETE"])
def delete_user(user_id):
    """
    Foydalanuvchini O'chirish
    ---
    tags:
      - Foydalanuvchi Boshqaruvi
    summary: Foydalanuvchini bazadan o'chirish
    description: Foydalanuvchi va uning barcha yuzlarini o'chiradi. Qaytarib bo'lmaydi.
    parameters:
      - name: user_id
        in: path
        type: string
        required: true
        example: john_doe_123
    responses:
      200:
        description: O'chirildi
        schema:
          type: object
          properties:
            deleted:
              type: boolean
              example: true
    """
    db.delete_encoding(user_id)
    return jsonify({"deleted": True})

@app.route("/api/stats")
def stats():
    """
    Baza Statistikasi
    ---
    tags:
      - Foydalanuvchi Boshqaruvi
    summary: Baza statistikasini olish
    description: Foydalanuvchilar va yuzlar sonini qaytaradi
    responses:
      200:
        description: Statistikalar
        schema:
          type: object
          properties:
            users:
              type: integer
              example: 150
            faces:
              type: integer
              example: 150
    """
    users = db.get_all_user_encodings()
    return jsonify({
        "users": len(users),
        "faces": sum(len(v) for v in users.values())
    })

# =========================
# BAZA AMALLARI
# =========================

@app.route("/api/clear-datasets", methods=["POST"])
def clear_datasets():
    """
    Dataset Papkalarini Tozalash
    ---
    tags:
      - Baza Amallari
    summary: Dataset va aligned_dataset papkalarini tozalash
    description: |
      O'quv ma'lumotlari papkalarini tozalaydi, lekin encoding bazasiga ta'sir qilmaydi.
    responses:
      200:
        description: Tozalandi
        schema:
          type: object
          properties:
            dataset_removed:
              type: integer
              example: 25
            aligned_removed:
              type: integer
              example: 25
    """
    BASE_DATA_DIR = os.path.join(
        os.path.dirname(__file__),
        "config",
        "data"
    )

    DATASET_DIR = os.path.join(BASE_DATA_DIR, "dataset")
    ALIGNED_DIR = os.path.join(BASE_DATA_DIR, "aligned_dataset")

    def clear_folder(path):
        if not os.path.exists(path):
            return 0

        removed = 0
        for name in os.listdir(path):
            full_path = os.path.join(path, name)
            if os.path.isdir(full_path):
                shutil.rmtree(full_path)
                removed += 1
            elif os.path.isfile(full_path):
                os.remove(full_path)
                removed += 1
        return removed

    return jsonify({
        "dataset_removed": clear_folder(DATASET_DIR),
        "aligned_removed": clear_folder(ALIGNED_DIR)
    })

@app.route("/api/clear-database", methods=["POST"])
def clear_database_api():
    """
    Baza ni Tozalash
    ---
    tags:
      - Baza Amallari
    summary: Barcha yuzlarni o'chirish
    description: |
      Barcha foydalanuvchilarni o'chiradi. Tasdiqlash kerak (confirm: true).
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - confirm
          properties:
            confirm:
              type: boolean
              example: true
    responses:
      200:
        description: Tozalandi
        schema:
          type: object
          properties:
            status:
              type: string
              example: OK
            message:
              type: string
              example: Baza tozalandi
            users_removed:
              type: integer
              example: 150
    """
    data = request.json or {}
    confirm = data.get("confirm", False)

    if not confirm:
        return jsonify({
            "status": "SKIPPED",
            "message": "confirm=true qo'ying"
        })

    users_before = len(db.get_all_user_encodings())
    faces_before = sum(len(v) for v in db.get_all_user_encodings().values())

    success = db.clear_database()

    if not success:
        return jsonify({
            "status": "ERROR",
            "message": "Tozalash muvaffaqiyatsiz"
        }), 500

    return jsonify({
        "status": "OK",
        "message": "Baza tozalandi",
        "users_removed": users_before,
        "faces_removed": faces_before
    })

# =========================
# REAL VAQT (WS)
# =========================

@socketio.on("frame")
def handle_frame(data):
    if not REALTIME_MODE:
        emit("error", {"message": "REALTIME_MODE_DISABLED"})
        return

    img = base64_to_img(data.get("image"))
    faces = encoder.app.get(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if not faces:
        emit("result", {"recognized": False})
        return

    face = largest_face(faces)
    user, score = find_existing_face(face.embedding)

    emit("result", {
        "recognized": bool(user),
        "user_id": user,
        "confidence": round((score + 1) / 2, 3) if user else None,
        "bbox": face.bbox.tolist()
    })

# =========================
# START
# =========================

if __name__ == "__main__":
    os.makedirs(config.DATASET_DIR, exist_ok=True)
    os.makedirs(config.ALIGNED_DIR, exist_ok=True)
    socketio.run(app, host="0.0.0.0", port=8000)