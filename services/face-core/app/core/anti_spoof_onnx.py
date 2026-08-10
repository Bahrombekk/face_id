"""
Face Anti-Spoofing — 3-modelli ansambl (RGB-only, per-frame).

Modellar (barchasi Apache-2.0, CPU'da har biri <10ms):
  1) facenox MiniFASNetV2-SE  — 128x128, RGB, /255, 1.5x kvadrat crop, class 0 = real
     https://github.com/facenox/face-antispoof-onnx  (98.2% acc / 0.9984 AUC, CelebA-Spoof)
  2) minivision MiniFASNetV2   — 80x80, BGR, 0-255 (normalizatsiyasiz!), 2.7x crop, class 1 = real
  3) minivision MiniFASNetV1SE — 80x80, BGR, 0-255, 4.0x crop, class 1 = real
     https://github.com/minivision-ai/Silent-Face-Anti-Spoofing
     ONNX port: https://github.com/yakhyo/face-anti-spoofing

Ansambl: minivision juftligining softmax'lari o'rtachalanadi (upstream'dagi usul),
so'ng facenox balli bilan o'rtacha olinadi. Ikki scale (2.7/4.0) kontekstni
(ekran ramkasi, qo'l, qog'oz chetlari), facenox esa teri teksturasini ko'radi —
har xil arxitektura har xil adashadi, birgalikda barqarorroq.

MUHIM: har model o'z preprocessing kontraktini talab qiladi — minivision BGR
va 0-255 xom qiymat kutadi (/255 QILINMAYDI), facenox RGB va /255. Aralashtirish
natijani teskari qiladi.
"""
import os
import numpy as np
import cv2
import onnxruntime as ort

_MODELS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "models"))

# (fayl, turi) — turi preprocessing kontraktini belgilaydi
_MODEL_SPECS = {
    "facenox": {"file": "AntiSpoofing_facenox_128.onnx"},
    "mv2_27":  {"file": "MiniFASNetV2.onnx",   "scale": 2.7},
    "mv1se_40": {"file": "MiniFASNetV1SE.onnx", "scale": 4.0},
}

_sessions: dict[str, tuple[ort.InferenceSession, str]] = {}
_loaded = False


def preload_models() -> list[str]:
    """Mavjud model fayllarini yuklaydi. Yuklangan model nomlari ro'yxatini qaytaradi."""
    global _loaded
    if not _loaded:
        for name, spec in _MODEL_SPECS.items():
            path = os.path.join(_MODELS_DIR, spec["file"])
            if not os.path.isfile(path):
                print(f"[anti_spoof] model fayli topilmadi: {spec['file']}")
                continue
            try:
                try:
                    sess = ort.InferenceSession(path, providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
                except Exception:
                    sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
                _sessions[name] = (sess, sess.get_inputs()[0].name)
            except Exception as e:
                print(f"[anti_spoof] model yuklanmadi ({spec['file']}): {e}")
        _loaded = True
    return list(_sessions.keys())


def _softmax(raw: np.ndarray) -> np.ndarray:
    exp = np.exp(raw - raw.max())
    return exp / exp.sum()


# ── facenox preprocessing: 1.5x kvadrat crop (qora padding), 128, RGB, /255 ──

def _increased_crop(img: np.ndarray, bbox, bbox_inc: float = 1.5) -> np.ndarray:
    """Expand bbox by bbox_inc factor and crop, padding with black if needed."""
    real_h, real_w = img.shape[:2]
    x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
    w, h = x2 - x1, y2 - y1
    l = max(w, h)
    xc, yc = x1 + w / 2, y1 + h / 2
    nx = int(xc - l * bbox_inc / 2)
    ny = int(yc - l * bbox_inc / 2)
    nl = int(l * bbox_inc)

    cx1 = max(0, nx)
    cy1 = max(0, ny)
    cx2 = min(real_w, nx + nl)
    cy2 = min(real_h, ny + nl)
    crop = img[cy1:cy2, cx1:cx2]

    pad_left   = cx1 - nx
    pad_top    = cy1 - ny
    pad_right  = (nx + nl) - cx2
    pad_bottom = (ny + nl) - cy2
    crop = cv2.copyMakeBorder(crop, pad_top, pad_bottom, pad_left, pad_right,
                              cv2.BORDER_CONSTANT, value=[0, 0, 0])
    return crop


def _facenox_crop(img: np.ndarray, bbox, factor: float = 1.5) -> np.ndarray:
    """facenox'ning o'z crop algoritmi: kvadrat kengaytirish, chetlar
    REFLECT_101 (ko'zgu) bilan to'ldiriladi — qora padding EMAS (model
    shunday o'qitilgan, qora chet 'foto rami' signalini beradi)."""
    real_h, real_w = img.shape[:2]
    x1, y1, x2, y2 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
    w, h = x2 - x1, y2 - y1
    max_dim = max(w, h)
    cx, cy = x1 + w / 2, y1 + h / 2
    nx = int(cx - max_dim * factor / 2)
    ny = int(cy - max_dim * factor / 2)
    nl = int(max_dim * factor)

    cx1, cy1 = max(0, nx), max(0, ny)
    cx2, cy2 = min(real_w, nx + nl), min(real_h, ny + nl)
    crop = img[cy1:cy2, cx1:cx2]
    return cv2.copyMakeBorder(
        crop,
        max(0, -ny), max(0, (ny + nl) - real_h),
        max(0, -nx), max(0, (nx + nl) - real_w),
        cv2.BORDER_REFLECT_101,
    )


def _facenox_score(img_bgr: np.ndarray, bbox) -> float | None:
    entry = _sessions.get("facenox")
    if entry is None:
        return None
    sess, input_name = entry
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    crop = _facenox_crop(img_rgb, bbox, factor=1.5)
    inp = cv2.resize(crop, (128, 128)).astype(np.float32) / 255.0
    inp = np.expand_dims(inp.transpose(2, 0, 1), axis=0)
    raw = sess.run([], {input_name: inp})[0]
    return float(_softmax(raw[0])[0])  # class 0 = real


# ── minivision preprocessing: chegarada kesilgan scale-crop, 80, BGR, 0-255 ──

def _minivision_crop(img_bgr: np.ndarray, bbox, scale: float) -> np.ndarray:
    """Original CropImage.get_new_box algoritmi — bbox atrofini `scale` marta
    kengaytiradi, kadr chegarasidan chiqsa ichkariga suradi (padding YO'Q)."""
    src_h, src_w = img_bgr.shape[:2]
    x1, y1, x2, y2 = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    box_w, box_h = x2 - x1, y2 - y1
    scale = min((src_h - 1) / box_h, (src_w - 1) / box_w, scale)
    new_w, new_h = box_w * scale, box_h * scale
    cx, cy = x1 + box_w / 2, y1 + box_h / 2

    lx, ly = cx - new_w / 2, cy - new_h / 2
    rx, ry = cx + new_w / 2, cy + new_h / 2
    if lx < 0:
        rx -= lx; lx = 0
    if ly < 0:
        ry -= ly; ly = 0
    if rx > src_w - 1:
        lx -= rx - (src_w - 1); rx = src_w - 1
    if ry > src_h - 1:
        ly -= ry - (src_h - 1); ry = src_h - 1
    lx, ly = int(max(0, lx)), int(max(0, ly))
    rx, ry = int(rx), int(ry)
    return img_bgr[ly:ry + 1, lx:rx + 1]


def _minivision_score(img_bgr: np.ndarray, bbox) -> float | None:
    """2.7x va 4.0x modellarning softmax o'rtachasi. class 1 = real (3 klass)."""
    probs = []
    for name in ("mv2_27", "mv1se_40"):
        entry = _sessions.get(name)
        if entry is None:
            continue
        sess, input_name = entry
        crop = _minivision_crop(img_bgr, bbox, _MODEL_SPECS[name]["scale"])
        if crop.size == 0:
            continue
        inp = cv2.resize(crop, (80, 80)).astype(np.float32)  # BGR, 0-255, /255 YO'Q
        inp = np.expand_dims(inp.transpose(2, 0, 1), axis=0)
        raw = sess.run([], {input_name: inp})[0]
        probs.append(_softmax(raw[0]))
    if not probs:
        return None
    return float(np.mean(probs, axis=0)[1])  # class 1 = real


# Shu qiymatdan past kontekst-scale'da minivision juftligi ishonchsiz: crop'lari
# 2.7x/4.0x ga yetmay qisiladi va real yuzga ham yolg'on-past ball berishi mumkin.
# Bunda score sifatida faqat facenox olinadi (REFLECT padding, masofaga bog'liq
# emas), LEKIN facenox yolg'iz aldanishi mumkin — shuning uchun WS bu rejimda
# harakatni MAJBURIY qiladi (confident-bypass ishlamaydi).
MIN_CONTEXT_SCALE = 2.0


def context_scale(img_bgr: np.ndarray, bbox) -> float:
    """Minivision kontekst modeli amalda qancha scale ola bilishi — kadr
    o'lchami bbox'ni `scale` marta kengaytirishga yetmasa qisiladi
    (_minivision_crop dagi min(...) bilan bir xil formula, 4.0 chegarasiz).
    Qiymat past bo'lsa (yuz kadrga nisbatan juda katta) kontekst juftligi
    ekran ramkasi/qo'lni ko'rmaydi va spoof'ni o'tkazib yuborishi mumkin."""
    src_h, src_w = img_bgr.shape[:2]
    box_w = max(1.0, float(bbox[2]) - float(bbox[0]))
    box_h = max(1.0, float(bbox[3]) - float(bbox[1]))
    return min((src_h - 1) / box_h, (src_w - 1) / box_w)


def check_spoof_detailed(img_bgr: np.ndarray, bbox: np.ndarray) -> dict:
    """
    Ansambl + har model balli alohida (kalibrlash/logging uchun).

    Fusion:
      - Normal masofa (ctx >= MIN_CONTEXT_SCALE): MIN(facenox, minivision) —
        o'rtacha EMAS. Replay hujumda ikkala model turlicha adashadi (telefon
        fx0.10/mv0.96; planshet fx0.86/mv0.30), o'rtacha 0.5 da o'tib ketardi.
        Min = "istalgan model spoof desa spoof". Real yuzda ikkalasi yuqori.
      - Yaqin (ctx < MIN_CONTEXT_SCALE): faqat facenox — minivision qisilgan
        crop'da ishonchsiz (real yuzga ham yolg'on-past berib min'ni yiqitadi).
        Bu rejimda WS harakatni majburiy qiladi (facenox yolg'iz foolable).

    Returns dict:
        is_real       — score >= 0.5
        score         — yakuniy fusion balli
        mode          — "min_fusion" | "facenox_lowctx" | "mv_lowctx" | "single" | "passthrough"
        facenox       — tekstura modeli balli (yoki None)
        minivision    — kontekst juftligi balli (yoki None)
        context_scale — minivision amalda olgan maksimal scale (diagnostika uchun)
    """
    if not _loaded:
        preload_models()

    fx = _facenox_score(img_bgr, bbox)
    mv = _minivision_score(img_bgr, bbox)
    ctx = context_scale(img_bgr, bbox)
    scores = [s for s in (fx, mv) if s is not None]

    if not scores:
        score, mode = 1.0, "passthrough"      # hech bir model mavjud emas
    elif ctx < MIN_CONTEXT_SCALE:
        if fx is not None:
            score, mode = fx, "facenox_lowctx"  # minivision ishonchsiz — faqat facenox
        else:
            # facenox yuklanmagan (deploy muammosi): qisilgan crop'da yolg'iz
            # minivision ikkala yo'nalishda ham adashadi — ball olinadi, lekin
            # mode'da ishonchsizlik belgilanadi (WS harakatni baribir majburlaydi).
            print("[anti_spoof] OGOHLANTIRISH: lowctx'da facenox modeli yo'q — minivision balli ishonchsiz")
            score, mode = mv, "mv_lowctx"
    elif len(scores) == 1:
        score, mode = scores[0], "single"     # bittasi yuklanmagan
    else:
        score, mode = float(min(scores)), "min_fusion"

    return {
        "is_real": score >= 0.5,
        "score": round(score, 4),
        "mode": mode,
        "facenox": None if fx is None else round(fx, 4),
        "minivision": None if mv is None else round(mv, 4),
        "context_scale": round(ctx, 2),
    }


def check_spoof(img_bgr: np.ndarray, bbox: np.ndarray) -> tuple[bool, float]:
    """
    Run anti-spoofing ensemble on a single face.

    Args:
        img_bgr: full frame in BGR (numpy array)
        bbox:    face bounding box [x1, y1, x2, y2]

    Returns:
        (is_real: bool, score: float) — score is probability of being a real
        face (0→spoof, 1→real), mavjud model ballarining o'rtachasi.
    """
    d = check_spoof_detailed(img_bgr, bbox)
    return d["is_real"], d["score"]
