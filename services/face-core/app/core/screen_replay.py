"""
Ekran-replay struktura detektori (model kerak emas, ~1ms).

Ko'p telefon/monitor replay hujumida ekran portret kontentni ko'rsatadi va
kamera kadrida yuz yorug' markazda, chap-o'ng (yoki yuqori-past) katta BIR XIL
QORA zolaklar bilan o'ralgan bo'ladi (letterbox). Tirik sahnada kamera kadri
chetdan-chetga to'ladi — bunday simmetrik sof-qora zolaklar bo'lmaydi.

Bu texture ansambl va telefon-detektor aldangan holatlar uchun mustaqil signal:
ikkala MiniFAS modeli sifatli monitorda 0.9+ "real" bergan holat kuzatilgan,
lekin qora-zolak tuzilishi ochiq qoladi.

CHEKLOV: faqat SIMMETRIK letterbox'ni tutadi. Ekran butun kadrni to'ldirsa yoki
qora zolak assimetrik bo'lsa (bir chekkada UI ko'rinsa) ishlamaydi — u holat
uchun harakat-gate va (kelajakda) flash-challenge kerak.
"""
import numpy as np
import cv2

_DARK = 35.0        # zolak "qora" hisoblanishi uchun maksimal o'rtacha yorqinlik
_CENTER_RATIO = 3.0  # markaz zolakdan shuncha marta yorug' bo'lishi kerak
_EDGE_FRAC = 0.15    # chekka zolak kengligi (kadr o'lchamiga nisbatan)


def letterbox_screen(img_bgr: np.ndarray) -> tuple[bool, dict]:
    """Simmetrik qora-zolak (ekran letterbox) bor-yo'qligini aniqlaydi.

    Returns (is_screen, metrics). is_screen=True → yuz ekranda ko'rsatilayapti
    (replay), tirik sahna emas.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    ew, eh = int(w * _EDGE_FRAC), int(h * _EDGE_FRAC)

    left, right = gray[:, :ew].mean(), gray[:, -ew:].mean()
    center_h = gray[:, ew:-ew].mean()
    top, bottom = gray[:eh, :].mean(), gray[-eh:, :].mean()
    center_v = gray[eh:-eh, :].mean()

    # Vertikal letterbox: chap+o'ng qora, markaz yorug' (portret kontent)
    vert = (left < _DARK and right < _DARK
            and center_h > _CENTER_RATIO * max(left, right, 1.0))
    # Gorizontal letterbox: yuqori+past qora, markaz yorug'
    horiz = (top < _DARK and bottom < _DARK
             and center_v > _CENTER_RATIO * max(top, bottom, 1.0))

    metrics = {
        "left": round(float(left)), "right": round(float(right)),
        "top": round(float(top)), "bottom": round(float(bottom)),
        "center_h": round(float(center_h)), "center_v": round(float(center_v)),
    }
    return bool(vert or horiz), metrics
