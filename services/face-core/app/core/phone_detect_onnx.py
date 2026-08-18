"""
Replay-hujum uchun maxsus telefon-detektor (single-class YOLOv8).

Anti-spoof ansambl teri teksturasi va kontekstga qaraydi, lekin ekran o'rta
masofada (yuz + qo'l + ramka ko'rinadigan holatda) tutilsa ba'zan adashadi.
Bu modul mustaqil signal beradi: kadrda telefon bor-yo'qligi va yuz aynan shu
telefon ekranida turibdimi.

Model: `phone_detect.onnx` — Bahrombek Auto-proctoring loyihasida o'qitilgan
single-class ("mobile-phone") YOLOv8n. Kirish 640x640, chiqish [1, 5, 8400]
(4 bbox + 1 conf, objectness yo'q). CPU'da ~30-50ms/kadr.

MUHIM: model fon obyektlariga (stul, konditsioner) yolg'on-pozitiv beradi,
shuning uchun FAQAT yuz bbox bilan >=60% kesishgan aniqlash spoof-signal
hisoblanadi (replay = yuz ekran ustida). Fondagi telefonlar hisobga olinmaydi.
Yaqin (butun kadrni egallagan) telefon/planshetni model ko'rmaydi — u holat
uchun asosiy himoya min-fusion ansamblda.
"""
import os
import numpy as np
import cv2
import onnxruntime as ort

from app.core.infer_lock import INFER_LOCK

_MODEL_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "models", "phone_detect.onnx")
)

_INPUT_SIZE = 640
_CONF_THR = 0.40   # aniqlash uchun minimal ishonch
_NMS_THR = 0.45
_TRIGGER_CONF = 0.50    # spoof-reject uchun minimal ishonch
_TRIGGER_OVERLAP = 0.60  # yuz maydonining shuncha qismi telefon bbox ichida bo'lsa

_session: ort.InferenceSession | None = None
_input_name: str | None = None
_load_failed = False


def _get_session() -> ort.InferenceSession | None:
    global _session, _input_name, _load_failed
    if _session is None and not _load_failed:
        if not os.path.isfile(_MODEL_PATH):
            print(f"[phone_detect] model fayli topilmadi: {_MODEL_PATH}")
            _load_failed = True
            return None
        try:
            _session = ort.InferenceSession(_MODEL_PATH, providers=["CPUExecutionProvider"])
            _input_name = _session.get_inputs()[0].name
        except Exception as e:
            print(f"[phone_detect] model yuklanmadi: {e}")
            _load_failed = True
    return _session


def _letterbox(img: np.ndarray, size: int) -> tuple[np.ndarray, float, int, int]:
    """Nisbatni saqlab resize + kulrang (114) padding. (img, gain, pad_x, pad_y)"""
    h, w = img.shape[:2]
    gain = min(size / h, size / w)
    new_w, new_h = int(round(w * gain)), int(round(h * gain))
    pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
    resized = cv2.resize(img, (new_w, new_h))
    out = np.full((size, size, 3), 114, dtype=np.uint8)
    out[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
    return out, gain, pad_x, pad_y


def detect_screens(img_bgr: np.ndarray) -> list[dict]:
    """Kadrdagi telefonlarni topadi.

    Returns: [{"cls": "mobile-phone", "conf": 0.87, "bbox": [x1, y1, x2, y2]}, ...]
    Model mavjud bo'lmasa bo'sh ro'yxat (fail-open — asosiy himoya ansamblda).
    """
    with INFER_LOCK:
        sess = _get_session()
    if sess is None:
        return []

    padded, gain, pad_x, pad_y = _letterbox(img_bgr, _INPUT_SIZE)
    inp = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    inp = np.expand_dims(inp.transpose(2, 0, 1), axis=0)

    with INFER_LOCK:
        out = sess.run(None, {_input_name: inp})[0][0]  # (5, 8400)
    preds = out.T  # (8400, 5): cx, cy, w, h, conf

    confs = preds[:, 4]
    mask = confs >= _CONF_THR
    if not mask.any():
        return []

    boxes_xywh = preds[mask, :4]
    confs = confs[mask]

    # cx,cy,w,h (letterbox) → x,y,w,h (asl kadr)
    xy = (boxes_xywh[:, :2] - boxes_xywh[:, 2:] / 2 - [pad_x, pad_y]) / gain
    wh = boxes_xywh[:, 2:] / gain
    nms_boxes = np.concatenate([xy, wh], axis=1).tolist()

    keep = cv2.dnn.NMSBoxes(nms_boxes, confs.tolist(), _CONF_THR, _NMS_THR)
    if len(keep) == 0:
        return []

    h, w = img_bgr.shape[:2]
    frame_area = float(max(1, w * h))
    results = []
    for i in np.array(keep).flatten():
        x, y, bw, bh = nms_boxes[i]
        bx1, by1 = max(0, int(x)), max(0, int(y))
        bx2, by2 = min(w, int(x + bw)), min(h, int(y + bh))
        results.append({
            "cls": "mobile-phone",
            "conf": round(float(confs[i]), 3),
            "bbox": [bx1, by1, bx2, by2],
            # Box kadrning qancha qismini qoplashi — plausibility filtri uchun
            "area_frac": round((bx2 - bx1) * (by2 - by1) / frame_area, 3),
        })
    return results


# Yuz kadrning shundan katta qismini egallasa telefon-veto O'CHIRILADI:
# replay hujumida (model o'qitilgan o'rta masofa stsenariysi) telefon ichidagi
# yuz kadrda KICHIK bo'ladi. Katta/yaqin yuz = jonli odam yoki kadr-to'ldirgan
# replay — ikkinchisini bu model baribir ko'rmaydi (hujjatga qarang), uni
# tekstura (FLIP/ansambl) qatlami ushlaydi. Sinf/ofisdagi monitorlar esa katta
# yuz bilan kesishib yolg'on PHONE_TRIGGER berardi.
_FACE_FRAC_VETO_OFF = 0.20


def face_in_screens(
    screens: list[dict],
    face_bbox,
    frame_shape=None,
    min_overlap: float = _TRIGGER_OVERLAP,
) -> tuple[bool, dict | None]:
    """Yuz bbox'i ishonchli telefon bbox ichida turibdimi.

    Yuz maydonining `min_overlap` qismi (conf >= _TRIGGER_CONF) telefon bbox
    bilan kesishsa True — yuz ekranda ko'rsatilayapti (replay hujum). Fondagi
    telefonlar (yuz bilan kesishmaydigan) hisobga olinmaydi — model fon
    obyektlariga yolg'on-pozitiv beradi, overlap sharti buni to'sadi.

    `frame_shape` (img.shape) berilsa qo'shimcha plausibility: yuz kadrning
    _FACE_FRAC_VETO_OFF dan katta qismini egallasa veto ishlamaydi.

    Returns: (spoof: bool, screen: dict | None)
    """
    if not screens:
        return False, None

    fx1, fy1, fx2, fy2 = [float(v) for v in face_bbox]
    face_area = max(1.0, (fx2 - fx1) * (fy2 - fy1))

    if frame_shape is not None:
        frame_area = float(max(1, int(frame_shape[0]) * int(frame_shape[1])))
        if face_area / frame_area > _FACE_FRAC_VETO_OFF:
            return False, None

    for s in screens:
        if s["conf"] < _TRIGGER_CONF:
            continue
        # Plausibility: kadrning >50% ini qoplagan "telefon" — yolg'on-pozitiv
        # (model o'rta masofadagi qo'ldagi telefonga o'qitilgan; kadr to'ldirgan
        # telefonni baribir ko'rmaydi — hujjatga qarang). Sinf/ofis sahnasini
        # butunlay qoplab yuborgan boxlar shu filtr bilan tashlanadi.
        if s.get("area_frac", 0.0) > 0.5:
            continue
        sx1, sy1, sx2, sy2 = s["bbox"]
        ix = max(0.0, min(fx2, sx2) - max(fx1, sx1))
        iy = max(0.0, min(fy2, sy2) - max(fy1, sy1))
        if (ix * iy) / face_area >= min_overlap:
            return True, s
    return False, None


def face_on_screen(img_bgr: np.ndarray, face_bbox, min_overlap: float = _TRIGGER_OVERLAP) -> tuple[bool, dict | None]:
    """detect_screens + face_in_screens qulaylik wrapper'i."""
    return face_in_screens(detect_screens(img_bgr), face_bbox, img_bgr.shape, min_overlap)
