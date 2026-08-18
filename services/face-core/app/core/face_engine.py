import cv2
import numpy as np
import base64
import ipaddress
import socket
from urllib.parse import urlparse
import requests
from io import BytesIO
from PIL import Image
from insightface.app import FaceAnalysis
from app.config import settings
from app.core.infer_lock import INFER_LOCK


def _assert_public_url(url: str) -> None:
    """SSRF himoyasi: URL xosti ichki/loopback/link-local IP'ga hal bo'lmasligini
    tekshiradi. Aks holda foydalanuvchi bergan URL orqali ichki servislar yoki
    cloud metadata (169.254.169.254) so'raladi."""
    host = urlparse(url).hostname
    if not host:
        raise ValueError("URL xosti yo'q")
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception as e:
        raise ValueError(f"URL xostini aniqlab bo'lmadi: {e}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
            raise ValueError("Ichki/xususiy manzilga so'rov taqiqlangan")

_face_app: FaceAnalysis | None = None


def get_face_app() -> FaceAnalysis:
    global _face_app
    with INFER_LOCK:
        if _face_app is None:
            _face_app = FaceAnalysis(
                name=settings.FACE_MODEL,
                providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
                # genderage o'chirilgan (kerak emas). landmark_3d_68 — planarity/burun
                # harakati uchun. landmark_2d_106 — blink/mimika uchun QAYTA YOQILDI:
                # 3d68 qovoq/labni silliqlab yuboradi (yumilgan ko'zda ham EAR ~0.23),
                # 2d106 esa qovoqni aniq kuzatadi (ochiq ~0.30-0.37, yumilgan <0.15).
                allowed_modules=["detection", "recognition", "landmark_3d_68", "landmark_2d_106"],
            )
            _face_app.prepare(ctx_id=0, det_size=(640, 640))
        return _face_app


def detect_faces_padded(img: np.ndarray) -> tuple[list, np.ndarray]:
    """Yuz aniqlash — bo'sh chiqsa hoshiya bilan QAYTA urinadi.

    RetinaFace (det 640) kadrni deyarli to'ldirib turgan juda yaqin yuzni
    o'tkazib yuboradi (tor kadrlangan hujjat/exam rasmlari). Chetlarni
    replicate-hoshiya bilan kengaytirsak yuz kadr nisbatida kichrayadi va
    detektor topadi. (Replicate — sun'iy simmetrik polosa hosil qilmaydi,
    aks holda letterbox ekran-signali yolg'on ishlab ketardi.)

    Returns (faces, ishlatilgan_img) — bbox koordinatalari AYNAN qaytarilgan
    img'ga tegishli, chaqiruvchi keyingi hisoblarda shu img'ni ishlatishi SHART.
    """
    app = get_face_app()
    with INFER_LOCK:
        faces = app.get(img)
    if faces:
        return faces, img
    h, w = img.shape[:2]
    padded = cv2.copyMakeBorder(img, h // 2, h // 2, w // 2, w // 2, cv2.BORDER_REPLICATE)
    with INFER_LOCK:
        faces = app.get(padded)
    return faces, padded


def load_image_from_source(image_source: str) -> np.ndarray:
    """Load image from base64 string or URL. Raises ValueError on invalid input."""
    if not image_source or not isinstance(image_source, str):
        raise ValueError("Bo'sh yoki noto'g'ri image manba")

    if image_source.startswith("data:image") or (not image_source.startswith("http") and _is_base64(image_source)):
        # Base64
        try:
            if "," in image_source:
                image_source = image_source.split(",", 1)[1]
            # Padding tuzatish
            padding = 4 - len(image_source) % 4
            if padding != 4:
                image_source += "=" * padding
            img_bytes = base64.b64decode(image_source)
            img = Image.open(BytesIO(img_bytes)).convert("RGB")
            return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        except Exception as e:
            raise ValueError(f"Base64 rasm noto'g'ri: {e}") from e
    elif image_source.startswith("http://") or image_source.startswith("https://"):
        # URL
        try:
            _assert_public_url(image_source)
            resp = requests.get(image_source, timeout=10, allow_redirects=False,
                                headers={"User-Agent": "FaceID-Platform/1.0"})
            resp.raise_for_status()
            img_array = np.frombuffer(resp.content, np.uint8)
            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError("URL dan yuklangan fayl rasm emas")
            return img
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"URL dan rasm yuklab bo'lmadi: {e}") from e
    else:
        raise ValueError("image maydon base64 yoki http(s):// URL bo'lishi kerak")


def _is_base64(s: str) -> bool:
    try:
        if len(s) % 4 == 0:
            base64.b64decode(s)
            return True
    except Exception:
        pass
    return False


def _face_image_quality(face_crop_bgr: np.ndarray) -> tuple[float, float, float]:
    """
    Compute image quality metrics on face crop.
    Returns (laplacian_score, contrast_score, brightness_score) each in [0, 1].
    """
    gray = cv2.cvtColor(face_crop_bgr, cv2.COLOR_BGR2GRAY)

    # 1. Laplacian variance — blur detection
    #    Sharp face crop: var > 200. Retouched/blurry: var < 80.
    lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    lap_score = float(min(lap_var / 300.0, 1.0))

    # 2. Contrast — std of gray pixel values
    #    Good contrast: std > 40. Low (flat/retouched): std < 20.
    contrast_score = float(min(gray.std() / 60.0, 1.0))

    # 3. Brightness — mean gray value, ideal range 70–200
    mean_val = float(gray.mean())
    if 70 <= mean_val <= 200:
        brightness_score = 1.0
    elif mean_val < 70:
        brightness_score = mean_val / 70.0
    else:
        brightness_score = max(0.0, 1.0 - (mean_val - 200) / 55.0)

    return lap_score, contrast_score, brightness_score


def extract_embedding(image_source: str) -> tuple[np.ndarray, float, dict] | None:
    """
    Extract face embedding from image.
    Returns (embedding, composite_quality, metrics_dict) or None if no face detected.
    Raises ValueError for invalid image format.
    """
    img = load_image_from_source(image_source)  # ValueError ni yuqoriga uzatadi
    r = extract_embedding_img(img)
    return None if r is None else r[:3]


def extract_embedding_img(img: np.ndarray) -> tuple[np.ndarray, float, dict, np.ndarray] | None:
    """extract_embedding'ning allaqachon dekodlangan rasm bilan ishlaydigan
    varianti. Qo'shimcha 4-element — ishlatilgan img (hoshiya qo'shilgan
    bo'lishi mumkin): chaqiruvchi snapshot'ni shu arraydan saqlasa, URL
    manbani QAYTA yuklab o'tirmaydi (sekin/yiqiladigan ikkinchi fetch yo'q).
    Returns (embedding, composite_quality, metrics, img) yoki None.
    """
    faces, img = detect_faces_padded(img)

    if not faces:
        return None

    # Select largest face
    best_face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    det_score = float(best_face.det_score)

    # Crop face region for image quality metrics
    x1, y1, x2, y2 = [int(v) for v in best_face.bbox]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(img.shape[1], x2), min(img.shape[0], y2)
    face_crop = img[y1:y2, x1:x2]

    if face_crop.size == 0:
        metrics = {"det_score": det_score, "laplacian": 0.0, "contrast": 0.0, "brightness": 0.0,
                   "bbox": best_face.bbox.tolist()}
        return best_face.embedding, det_score, metrics, img

    lap, contrast, brightness = _face_image_quality(face_crop)

    # Composite quality: det 35%, laplacian 35%, contrast 20%, brightness 10%
    composite = 0.35 * det_score + 0.35 * lap + 0.20 * contrast + 0.10 * brightness

    metrics = {
        "det_score":  round(det_score, 4),
        "laplacian":  round(lap, 4),
        "contrast":   round(contrast, 4),
        "brightness": round(brightness, 4),
        "bbox":       best_face.bbox.tolist(),
    }
    return best_face.embedding, composite, metrics, img


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    a = a / (np.linalg.norm(a) + 1e-8)
    b = b / (np.linalg.norm(b) + 1e-8)
    return float(np.dot(a, b))


def extract_liveness_frame(image_source: str) -> dict | None:
    """
    Extract face info needed for liveness detection in one pass.
    Returns {"face_width": float, "bbox": list[float]} or None if no face.
    """
    img = load_image_from_source(image_source)
    faces, img = detect_faces_padded(img)
    if not faces:
        return None
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    h, w = img.shape[:2]
    face_width = float((face.bbox[2] - face.bbox[0]) / w)
    return {"face_width": face_width, "bbox": face.bbox.tolist(), "img": img}


def _eye_aspect_ratio(lmk2d: np.ndarray, p0: int, p1: int, p2: int, p3: int, p4: int, p5: int) -> float:
    """
    EAR = (||p1-p5|| + ||p2-p4||) / (2 * ||p0-p3||)
    Standard 6-point eye formula (Soukupova & Cech, 2016).
    p0=outer corner, p3=inner corner, p1/p2=upper lid, p4/p5=lower lid.
    """
    def dist(a, b):
        return float(np.linalg.norm(lmk2d[a] - lmk2d[b]))
    return (dist(p1, p5) + dist(p2, p4)) / (2.0 * max(dist(p0, p3), 1e-6))


def _mouth_aspect_ratio(lmk2d: np.ndarray) -> float:
    """MAR = ichki og'iz vertikal / gorizontal masofasi. Og'iz ochilsa oshadi.
    Ichki og'iz nuqtalari: 60(chap burchak) 64(o'ng burchak) 62(yuqori) 66(past)."""
    def dist(a, b):
        return float(np.linalg.norm(lmk2d[a] - lmk2d[b]))
    return dist(62, 66) / max(dist(60, 64), 1e-6)


# landmark_2d_106 guruh indekslari (buffalo_l 2d106det, konteynerda empirik
# tekshirilgan 2026-07-24): 0-32 kontur, 33-42 chap ko'z, 43-51 chap qosh,
# 52-71 og'iz, 72-86 burun, 87-96 o'ng ko'z, 97-105 o'ng qosh.
_LMK106_LEFT_EYE  = slice(33, 43)
_LMK106_RIGHT_EYE = slice(87, 97)
_LMK106_MOUTH     = slice(52, 72)


def _extent_ratio(pts: np.ndarray) -> float:
    """Nuqtalar to'plamining vertikal/gorizontal kengligi nisbati — ko'z/og'iz
    ochilishining indeks-semantikasiz o'lchovi (kontur nuqtalari yetarli)."""
    w = float(pts[:, 0].max() - pts[:, 0].min())
    h = float(pts[:, 1].max() - pts[:, 1].min())
    return h / max(w, 1e-6)


def liveness_landmarks(face, bbox) -> dict | None:
    """InsightFace face obyektidan active-liveness ishoralari (harakat uchun):
      ear  — ko'z ochilishi (blink)
      mar  — og'iz ochilishi (mimika)
      nose — burun uchi (30) yuz-ramkasiga NISBIY [nx, ny]; bosh burilganda
             siljiydi, tekis foto qimirlaganda o'zgarmaydi (3D vs 2D signal)

    ear/mar ASOSIY manbasi landmark_2d_106 (qovoq/labni aniq kuzatadi;
    kalibrlash: ochiq ko'z ~0.30-0.37, yumilgan <0.15). 3d68 esa qovoqni
    silliqlab yuboradi (yumilganda ham ~0.23) — faqat fallback va
    nose/pts (planarity) uchun ishlatiladi. landmark_3d_68 yo'q bo'lsa None."""
    lmk = getattr(face, "landmark_3d_68", None)
    if lmk is None or lmk.shape != (68, 3):
        return None
    lmk2d = lmk[:, :2]
    x1, y1, x2, y2 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
    bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
    nose = lmk2d[30]

    lmk106 = getattr(face, "landmark_2d_106", None)
    if lmk106 is not None and lmk106.shape == (106, 2):
        ear = (_extent_ratio(lmk106[_LMK106_LEFT_EYE]) +
               _extent_ratio(lmk106[_LMK106_RIGHT_EYE])) / 2.0
        mar = _extent_ratio(lmk106[_LMK106_MOUTH])
    else:
        # Fallback: 3d68 (siqilgan diapazon — blink kam sezilishi mumkin)
        left_ear  = _eye_aspect_ratio(lmk2d, 36, 37, 38, 39, 40, 41)
        right_ear = _eye_aspect_ratio(lmk2d, 42, 43, 44, 45, 46, 47)
        ear = (left_ear + right_ear) / 2.0
        mar = _mouth_aspect_ratio(lmk2d)

    return {
        "ear": float(ear),
        "mar": float(mar),
        "nose": [float((nose[0] - x1) / bw), float((nose[1] - y1) / bh)],
        # Planarity testi uchun xom 2D landmarklar + yuz kengligi:
        # tekis foto qiyshaytirilsa nuqtalar gomografiyaga aniq tushadi,
        # tirik bosh burilsa 3D parallaks qoldiq xato beradi.
        "pts": lmk2d.copy(),
        "bw": float(bw),
    }


def extract_face_info(image_source: str) -> dict | None:
    """
    Extract face_width and EAR (Eye Aspect Ratio) for blink-based liveness.
    Uses landmark_3d_68 (indices 36-41 left eye, 42-47 right eye).
    Returns {"face_width": float, "ear": float | None} or None if no face.
    """
    img = load_image_from_source(image_source)
    faces, img = detect_faces_padded(img)
    if not faces:
        return None
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    h, w = img.shape[:2]
    face_width = float((face.bbox[2] - face.bbox[0]) / w)

    ear = None
    lmk = getattr(face, "landmark_3d_68", None)
    if lmk is not None and lmk.shape == (68, 3):
        lmk2d = lmk[:, :2]  # use x,y only
        # Left eye: 36(outer),37,38,39(inner),40,41
        left_ear  = _eye_aspect_ratio(lmk2d, 36, 37, 38, 39, 40, 41)
        # Right eye: 42(outer),43,44,45(inner),46,47
        right_ear = _eye_aspect_ratio(lmk2d, 42, 43, 44, 45, 46, 47)
        ear = float((left_ear + right_ear) / 2.0)

    return {"face_width": face_width, "ear": ear}
