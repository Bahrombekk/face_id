"""
Bitta jarayondagi BARCHA native inference (insightface / onnxruntime / cv2.dnn)
uchun umumiy qulf.

Sabab: bir xil model sessiyasiga parallel thread'lardan kirilganda (masalan
liveness WS kadri + /verify pre-check yoki /compare-faces bir vaqtda) native
kod gohida TRACEBACKSIZ segfault beradi — konteyner o'lib qayta ko'tariladi
va klientга bu "osilib qolish" bo'lib ko'rinadi.

RLock (oddiy Lock emas): score_spoof qulf ostida turib flip/ensemble
funksiyalarini chaqiradi — ular ham qulfni olsa deadlock bo'lmasligi kerak.
"""
import threading

INFER_LOCK = threading.RLock()
