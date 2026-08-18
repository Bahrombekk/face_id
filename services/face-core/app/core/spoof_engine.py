"""
Anti-spoof engine dispatcher — sozlamada tanlanadigan.

Engine tanlovi (settings.spoof_engine):
  "ensemble" — facenox+minivision min-fusion + facenox_lowctx (tez, ~5ms).
               Ekran-replay'da ba'zan aldanadi.
  "flip"     — FLIP CLIP-ViT ONNX (~90-400ms). Cross-domain, ekran-replay'ni
               yaxshiroq tutadi, false-reject kamroq. Sekinroq.
  "both"     — ikkalasidan MIN (istalgan biri spoof desa spoof). Eng qattiq
               (FAR eng past), lekin false-reject ikkovининг yig'indisi.

Barcha holatda letterbox/telefon detektorlari va harakat-liveness alohida
qatlam sifatida ustidan ishlaydi (bu modul faqat TEXTURE ballini beradi).
"""
from app.core.anti_spoof_onnx import check_spoof_detailed
from app.core.flip_onnx import flip_score
from app.core.infer_lock import INFER_LOCK

VALID_ENGINES = ("ensemble", "flip", "both")


def score_spoof(img_bgr, bbox, engine: str = "ensemble") -> dict:
    """Tanlangan engine bo'yicha texture spoof ballini qaytaradi.

    Returns dict: score, is_real, engine, facenox, minivision, flip, mode,
                  context_scale, lowctx — WS/log kodlari shu maydonlarni kutadi.
    """
    if engine not in VALID_ENGINES:
        engine = "ensemble"

    with INFER_LOCK:
        return _score_spoof_locked(img_bgr, bbox, engine)


def _score_spoof_locked(img_bgr, bbox, engine: str) -> dict:
    if engine == "flip":
        s = flip_score(img_bgr, bbox)
        if s is None:  # FLIP modeli yo'q — ensemble'ga qaytamiz
            d = check_spoof_detailed(img_bgr, bbox)
            d.update(engine="ensemble(fallback)", flip=None)
            return d
        return {
            "score": round(s, 4), "is_real": s >= 0.5, "engine": "flip",
            "facenox": None, "minivision": None, "flip": round(s, 4),
            "mode": "flip", "context_scale": None, "lowctx": False,
        }

    if engine == "both":
        d = check_spoof_detailed(img_bgr, bbox)
        s = flip_score(img_bgr, bbox)
        if s is None:
            d.update(engine="ensemble", flip=None)
            return d
        score = min(d["score"], s)
        d.update(score=round(score, 4), is_real=score >= 0.5, engine="both", flip=round(s, 4))
        return d

    # ensemble (default)
    d = check_spoof_detailed(img_bgr, bbox)
    d.update(engine="ensemble", flip=None)
    return d
