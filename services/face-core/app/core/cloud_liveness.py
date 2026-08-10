"""
Luxand Cloud liveness — tashqi "ikkinchi fikr" qatlami.

Bepul kvota ~100 so'rov/oy, shuning uchun liveness WS sessiyasiga FAQAT BIR
MARTA (texture+harakat o'tgach, yakuniy tasdiqdan oldin) chaqiriladi.

Fail-open: token yo'q / kvota tugagan / tarmoq xatosi → None qaytadi va
mahalliy qatlamlar qarori kuchda qoladi — tashqi xizmat autentifikatsiyani
hech qachon blokirovka qilmasligi kerak.

Javob formati akkauntga qarab farq qilishi mumkin — parser bag'rikeng
yozilgan va xom javob har doim log qilinadi (kalibrlash uchun).
"""
import cv2
import requests

from app.config import settings

_URL = "https://api.luxand.cloud/photo/liveness/v2"

# Token yaroqsiz / kvota tugagan javob kelsa qatlam jarayon qayta ishga
# tushguncha o'chiriladi — har sessiyada behuda HTTP so'rov (va 8s timeout
# riski) bo'lmasin. Tarmoq xatolari BUNGA KIRMAYDI (vaqtinchalik bo'lishi mumkin).
_disabled_reason: str | None = None


def luxand_check(img_bgr) -> tuple[bool | None, str]:
    """Kadrni Luxand'ga yuboradi.

    Returns (is_real, raw): is_real None bo'lsa xizmat javob bermadi/xato —
    chaqiruvchi buni "tekshirilmadi" deb qabul qilishi kerak (fail-open).
    """
    global _disabled_reason
    if _disabled_reason:
        return None, f"o'chirilgan: {_disabled_reason}"
    token = settings.LUXAND_TOKEN.strip()
    if not token:
        return None, "token sozlanmagan"
    try:
        ok, buf = cv2.imencode(".jpg", img_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            return None, "jpg encode xato"
        r = requests.post(
            _URL,
            headers={"token": token},
            files={"photo": ("frame.jpg", buf.tobytes(), "image/jpeg")},
            timeout=8,
        )
        d = r.json()
    except Exception as e:
        return None, f"xato: {e}"

    raw = str(d)[:300]
    if not isinstance(d, dict):
        return None, raw

    # Kvota/xato javoblari: {"message": "Trial is ended..."} — bu holat
    # kadr-mustaqil (token/kvota muammosi), keyingi chaqiruvlar ham shu
    # javobni oladi → qatlamni shu jarayon uchun o'chiramiz.
    if "message" in d and "result" not in d and "score" not in d:
        _disabled_reason = raw
        print(f"[cloud_liveness] qatlam o'chirildi (token/kvota): {raw}")
        return None, raw

    res = d.get("result", d.get("liveness", d.get("live")))
    score = d.get("score", d.get("probability"))
    if isinstance(res, str):
        return res.lower() in ("real", "live", "genuine", "true"), raw
    if isinstance(res, bool):
        return res, raw
    if score is not None:
        try:
            return float(score) >= 0.5, raw
        except (TypeError, ValueError):
            pass
    return None, raw
