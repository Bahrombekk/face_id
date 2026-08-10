"""
FLIP (CLIP ViT-B/16) anti-spoof — ONNX, torch'siz.

koushiksrivats/FLIP (ICCV 2023) MCL checkpoint'idan eksport qilingan CLIP image
encoder + oldindan hisoblangan "real"/"spoof" matn embeddinglari. Ball = rasm
xususiyati bilan matn embeddinglari orasidagi kosinus o'xshashlik softmax'i.

Nega kerak: facenox/minivision (CelebA-Spoof) ekran-replay' да ba'zan aldanadi;
FLIP boshqa paradigmа (til-yo'naltirilган, cross-domain) — o'sha replay'larни
tutadi. Belgilangan to'plamда FAR bizникidan past. Sekinroq (~90ms CPU), shuning
uchun sozlamada tanlanadi (ensemble = tez, flip = kuchli, both = ikkalasi).

Kirish: to'liq kadr (BGR) + yuz bbox. Yuz 0.4x margin bilan kesiladi, CLIP
preprocessing (RGB, shorter-side 224 bicubic, center-crop, CLIP mean/std).
"""
import os
import numpy as np
import cv2
import onnxruntime as ort

_MODELS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "models"))
_ONNX_PATH = os.path.join(_MODELS_DIR, "flip_image_encoder.onnx")
_TEXT_PATH = os.path.join(_MODELS_DIR, "flip_text.npz")

# CLIP normalizatsiya konstantalari (RGB, 0-1)
_CLIP_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
_CLIP_STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)
_CROP_MARGIN = 0.4

_session: ort.InferenceSession | None = None
_input_name: str | None = None
_text_features: np.ndarray | None = None  # (2, 512): [spoof, real]
_logit_scale: float = 100.0
_load_failed = False


def _load() -> bool:
    global _session, _input_name, _text_features, _logit_scale, _load_failed
    if _session is not None:
        return True
    if _load_failed:
        return False
    if not (os.path.isfile(_ONNX_PATH) and os.path.isfile(_TEXT_PATH)):
        print(f"[flip] model fayllari topilmadi: {_ONNX_PATH}")
        _load_failed = True
        return False
    try:
        _session = ort.InferenceSession(_ONNX_PATH, providers=["CPUExecutionProvider"])
        _input_name = _session.get_inputs()[0].name
        d = np.load(_TEXT_PATH)
        _text_features = d["text_features"].astype(np.float32)  # (2,512), normalizatsiyalangan
        _logit_scale = float(d["logit_scale"])
    except Exception as e:
        print(f"[flip] yuklanmadi: {e}")
        _load_failed = True
        return False
    return True


def _clip_preprocess(face_bgr: np.ndarray) -> np.ndarray:
    """CLIP preprocessing: RGB, qisqa tomon 224 (bicubic), markazdan 224 crop, mean/std."""
    rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    scale = 224.0 / min(h, w)
    nw, nh = round(w * scale), round(h * scale)
    rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_CUBIC)
    y0 = (nh - 224) // 2
    x0 = (nw - 224) // 2
    rgb = rgb[y0:y0 + 224, x0:x0 + 224]
    x = rgb.astype(np.float32) / 255.0
    x = (x - _CLIP_MEAN) / _CLIP_STD
    return np.expand_dims(x.transpose(2, 0, 1), 0).astype(np.float32)


def flip_score(img_bgr: np.ndarray, bbox) -> float | None:
    """FLIP real-face ehtimoli [0..1] (1→real). Model yo'q bo'lsa None."""
    if not _load():
        return None
    h, w = img_bgr.shape[:2]
    x1, y1, x2, y2 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
    bw, bh = x2 - x1, y2 - y1
    cx1 = max(0, int(x1 - bw * _CROP_MARGIN)); cy1 = max(0, int(y1 - bh * _CROP_MARGIN))
    cx2 = min(w, int(x2 + bw * _CROP_MARGIN)); cy2 = min(h, int(y2 + bh * _CROP_MARGIN))
    crop = img_bgr[cy1:cy2, cx1:cx2]
    if crop.size == 0:
        return None
    inp = _clip_preprocess(crop)
    feat = _session.run(None, {_input_name: inp})[0][0]  # (512,)
    feat = feat / (np.linalg.norm(feat) + 1e-8)
    logits = _logit_scale * (_text_features @ feat)  # (2,): [spoof, real]
    e = np.exp(logits - logits.max())
    prob = e / e.sum()
    return float(prob[1])  # real


def check_spoof_flip(img_bgr: np.ndarray, bbox) -> tuple[bool, float]:
    """check_spoof bilan bir xil interfeys: (is_real, score)."""
    s = flip_score(img_bgr, bbox)
    if s is None:
        return True, 1.0  # model yo'q — pass through
    return s >= 0.5, round(s, 4)
