FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    libgomp1 \
    build-essential \
    cmake \
    wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN addgroup --system appuser && adduser --system --ingroup appuser appuser

COPY requirements.txt .
# Sekin xalqaro kanalda katta paketlar (tensorflow ~572MB) timeout bo'lmasin:
# har chunk uchun 300s kutish + 20 marta qayta urinish
RUN pip install --no-cache-dir --timeout 300 --retries 20 -r requirements.txt

# MUHIM TARTIB: model-yuklash qatlamlari `COPY . .` dan OLDIN turadi — kod
# o'zgarganda bu qatlamlar keshdan olinadi, modellar qayta yuklanmaydi.

# Download anti-spoofing ansambl modellari (3 ta):
#  - facenox MiniFASNetV2-SE (128, RGB) — asosiy tekstura modeli
#  - minivision MiniFASNetV2 (2.7x) + V1SE (4.0x) — kontekst juftligi
RUN mkdir -p /app/models && \
    wget -q -O /app/models/AntiSpoofing_facenox_128.onnx \
    "https://raw.githubusercontent.com/facenox/face-antispoof-onnx/main/models/best/98.20/best_model.onnx" && \
    wget -q -O /app/models/MiniFASNetV2.onnx \
    "https://github.com/yakhyo/face-anti-spoofing/releases/download/weights/MiniFASNetV2.onnx" && \
    wget -q -O /app/models/MiniFASNetV1SE.onnx \
    "https://github.com/yakhyo/face-anti-spoofing/releases/download/weights/MiniFASNetV1SE.onnx" && \
    wget -q -O /app/models/phone_detect.onnx \
    "https://github.com/Bahrombekk/Auto-proctoring/raw/main/manitoring/best.onnx"

# FLIP (CLIP ViT-B/16) anti-spoof encoder — 345MB+, git'ga sig'maydi.
# Google Drive'dan gdown bilan olinadi. SKIP_FLIP=1 bo'lsa yuklab olinmaydi —
# serverda model docker-compose'dagi host mount orqali beriladi (sekin kanalda
# 678MB ni har build'da tortmaslik uchun). flip_text.npz git'da.
# FAIL-OPEN: yuklanmasa ham build YIQILMAYDI.
ARG SKIP_FLIP=0
RUN pip install --no-cache-dir gdown && \
    if [ "$SKIP_FLIP" = "1" ]; then \
      echo "FLIP yuklab olish o'tkazildi (SKIP_FLIP=1) — host mount ishlatiladi"; \
    else \
      { gdown -q "1A7NbyEjiYr5OghgvjnfXeQgt9YFci81g" -O /app/models/flip_image_encoder.onnx && \
        [ "$(stat -c%s /app/models/flip_image_encoder.onnx)" -gt 100000000 ]; } || \
      { echo "OGOHLANTIRISH: FLIP model yuklanmadi (Drive kvota/ruxsat?) — host mount kerak bo'ladi" && \
        rm -f /app/models/flip_image_encoder.onnx; }; \
    fi

COPY . .

# Create directories for runtime data. .deepface (emotion), .config/matplotlib
# ham yoziladigan bo'lishi kerak — aks holda face-inspect/emotion 500 beradi.
RUN mkdir -p /app/photos /app/snapshots \
        /home/appuser/.insightface /home/appuser/.deepface /home/appuser/.config/matplotlib && \
    chown -R appuser:appuser /app /home/appuser

ENV HOME=/home/appuser \
    DEEPFACE_HOME=/home/appuser \
    MPLCONFIGDIR=/home/appuser/.config/matplotlib
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
