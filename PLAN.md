# Face Recognition Platform — Yaxshilash Rejasi

**Holat:** Rejalashtirilgan (kod yozilmagan)
**Yaratilgan:** 2026-03-18
**Yangilangan:** 2026-03-18

---

## 0. FOYDALANUVCHI DASHBORTI (Yangi)

### 0.1 Umumiy g'oya

Admin panel — tizimni boshqaradi.
Foydalanuvchi dashborti — mijozlar uchun, cheklangan imkoniyatlar bilan.

```
┌─────────────────────────────────────────────┐
│  ADMIN PANEL (localhost:3000/admin)          │
│  - Barcha org larni boshqarish              │
│  - Barcha foydalanuvchilarni ko'rish        │
│  - Algoritmlarni sozlash                    │
│  - Limitlarni belgilash                     │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│  USER DASHBOARD (localhost:3000)             │
│  - Faqat o'z org ini ko'radi                │
│  - Cheklangan test so'rovlar                │
│  - API key olish                            │
│  - Quota holati ko'rish                     │
└─────────────────────────────────────────────┘
```

---

### 0.2 Foydalanuvchi Ro'yxatdan O'tish va Kirish

**Ro'yxatdan o'tish:**
```
POST /auth/register
{
  "company_name": "My Company",
  "email": "user@company.com",
  "password": "...",
  "plan": "free"   ← free / pro / enterprise
}
```

**Admindan tasdiqlash:** Admin yangi ro'yxatdan o'tganlarni tasdiqlaydi yoki avtomatik bo'ladi (sozlamaga bog'liq)

**Kirish:**
```
POST /auth/login
→ JWT token qaytaradi
→ Foydalanuvchi o'z dashbortiga kiradi
```

---

### 0.3 Tarif Rejalari (Plans & Quota)

| Plan | Narx | Oylik so'rovlar | Enroll limiti | Model tanlash | Anti-spoof |
|------|------|-----------------|---------------|---------------|------------|
| **Free** | Bepul | 500 | 100 kishi | Faqat ArcFace | Yo'q |
| **Pro** | $29/oy | 10,000 | 1,000 kishi | 3 ta model | Bor |
| **Enterprise** | $99/oy | 100,000 | Cheksiz | Barcha model | Bor |
| **Custom** | Kelishuv | Belgilanadi | Belgilanadi | Barcha model | Bor |

**Quota tekshiruvi qanday ishlaydi:**
```
So'rov keladi
  → Gateway: API key ni tekshiradi
  → Redis da hisoblaydi: rate:{org_id}:{month} → counter
  → Limitdan oshgan: 429 qaytaradi + "Quota tugadi" xabar
  → Limitdan oshmagan: davom etadi
```

**Quota tugaganda:**
- Foydalanuvchiga email yuboriladi
- Dashboard da ogohlantirish chiqadi
- Admindan qo'shimcha so'rov yubora oladi

---

### 0.4 Foydalanuvchi Dashborti Sahifalari

**A. Bosh sahifa (Overview):**
```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Bugungi      │  │ Oylik        │  │ Qolgan       │
│ so'rovlar    │  │ ishlatilgan  │  │ so'rovlar    │
│    124       │  │  4,231/10K   │  │  5,769       │
└──────────────┘  └──────────────┘  └──────────────┘

[Quota grafigi: 42% ishlatilgan ████████░░░░░░░]

Oxirgi faoliyat:
- 10:24 - identify - person001 - topildi (0.97)
- 10:22 - enroll  - person002 - saqlandi
- 10:18 - verify  - person001 - mos keldi (0.94)
```

**B. API Kalitlar:**
- API key ko'rish (yashirin, ko'rsatish tugmasi)
- Yangilash (rotate)
- Ko'chirish
- So'rov statistikasi (qachon ishlatilgan)

**C. Test Konsol:**
- Enroll / Verify / Identify ni to'g'ridan-to'g'ri sinab ko'rish
- Rasm URL yoki fayl yuklash
- Natija ko'rsatish (JSON + vizual)
- **Cheklangan:** Free da kuniga 20 ta test

**D. Shaxslar ro'yxati:**
- O'z org idagi shaxslar
- Qo'shish, o'chirish
- Metadata ko'rish

**E. Hisob sozlamalari:**
- Parol o'zgartirish
- Tarif rejasini ko'rish
- Upgrade so'rovi (admin ga)

**F. API Hujjatlar (embedded):**
- Swagger UI o'z API key bilan
- Kod namunalari (Python, JavaScript, cURL)

---

### 0.5 Muddati Tugash Tizimi

**Token muddati:**
```
Free plan API key → 30 kundan keyin yangilash talab qilinadi
Pro/Enterprise    → 1 yil, avtomatik yangilanadi
```

**Muddati tugaganda:**
```
1. 7 kun oldin: email ogohlantirish
2. 3 kun oldin: dashboard ogohlantirish (qizil banner)
3. Muddati tugaganda:
   - API key: 401 qaytaradi
   - Dashboard ga kirsa: "Muddati tugadi" sahifasi
   - Admin ga avtomatik xabar
```

**Kuzatish uchun DB fields:**
```sql
organizations jadvali:
  plan          VARCHAR   -- free/pro/enterprise
  quota_monthly INTEGER   -- oylik limit
  quota_used    INTEGER   -- hozir ishlatilgan
  quota_reset   DATE      -- qachon nolga tushadi
  expires_at    TIMESTAMP -- muddati
  is_expired    BOOLEAN
```

---

## 1. FUNKSIONALLIK

### 1.1 Anti-Spoofing (Soxta Yuz Aniqlash)

**Maqsad:** Foto, video, 3D maska bilan aldashni oldini olish

**Texnologiya:**
- `Silent-Face` (MiniFASNet) — eng yengil, CPU da tez ishlaydi
- Org sozlamalarida `anti_spoofing: true/false` — har org uchun alohida

**Qanday ishlaydi:**
```
Rasm keladi
  → Anti-spoof tekshiruvi (agar org da yoqilgan bo'lsa)
      → Haqiqiy yuz: davom etadi
      → Soxta yuz: 403 qaytaradi
  → Face embedding extraction
  → Identify / Verify
```

**Kerak bo'ladigan narsalar:**
- `services/anti-spoof/` — yangi mikroservis yoki face-core ichiga modul
- Model: `MiniFASNet` (2.7MB, tez)
- Org settings ga `anti_spoofing` va `liveness_type` qo'shiladi
- Face Core API ga middleware sifatida ulanadi

**Response o'zgarishi:**
```json
{
  "found": true,
  "liveness": true,
  "liveness_score": 0.94,
  "matches": [...]
}
```

---

### 1.2 Webhook

**Maqsad:** Har bir so'rov natijasini tashqi URL ga avtomatik yuborish

**Org sozlamasida:**
```json
{
  "webhook_url": "https://client-server.com/face-result",
  "webhook_secret": "sha256-imzolash-uchun"
}
```

**Webhook body:**
```json
{
  "event": "face.identified",
  "org_id": "...",
  "timestamp": "2026-03-18T10:00:00Z",
  "data": {
    "found": true,
    "person_id": "12345",
    "confidence": 0.97,
    "liveness": true
  },
  "signature": "sha256=abc..."
}
```

**Retry:** 3 marta (1s, 5s, 30s)

---

### 1.3 Batch Enroll

**Maqsad:** Yuzlab odamlarni bir so'rovda ro'yxatdan o'tkazish

**Endpoint:** `POST /enroll/batch`
**Limit:** 500 ta bir so'rovda
**CSV import:** Admin paneldan fayl yuklash orqali

---

### 1.4 Audit Logs

**Maqsad:** Har bir API so'rovni logga yozish, tahlil qilish

**Saqlanadi:** org_id, action, person_id, result, confidence, latency_ms, ip, timestamp

---

## 2. FACE RECOGNITION ALGORITMLARI (Yangi)

### 2.1 Qo'llaniladigan Modellar

Admin har bir org uchun qaysi modelni ishlatishini tanlay oladi.

| Model | Aniqlik | Vektor o'lchami | Xotira | Tezlik | Kutubxona |
|-------|---------|-----------------|--------|--------|-----------|
| **Facenet512** | 98.4% | 512 | 89MB | O'rta | deepface |
| **Facenet** | 97.4% | 128 | 89MB | Tez | deepface |
| **Dlib** | 96.8% | 128 | 22MB | Tez | dlib |
| **VGG-Face** | 96.7% | 4096 | 554MB | Sekin | deepface |
| **ArcFace** | 96.7% | 512 | 249MB | O'rta | insightface |
| **GhostFaceNet** | 93.3% | 512 | 16MB | Juda tez | deepface |
| **SFace** | 93.0% | 128 | 37MB | Tez | deepface/cv2 |
| **OpenFace** | 78.7% | 128 | 30MB | Tez | deepface |
| **DeepFace** | 69.0% | 4096 | 554MB | Sekin | deepface |
| **DeepID** | 66.5% | 160 | 7MB | Juda tez | deepface |

---

### 2.2 Vektor O'lchamlari (Dimension)

Har bir model o'z vektor o'lchamini ishlab chiqaradi. Ba'zi modellar turli o'lchamda chiqarishi mumkin:

| Model | Min dim | Max dim | Tavsiya | Izoh |
|-------|---------|---------|---------|------|
| **ArcFace** | 128 | 1024 | **512** | InsightFace model variantlariga qarab |
| **Facenet512** | 512 | 512 | **512** | Faqat 512 |
| **Facenet** | 128 | 128 | **128** | Faqat 128 |
| **GhostFaceNet** | 512 | 512 | **512** | Faqat 512 |
| **Dlib** | 128 | 128 | **128** | Faqat 128 |
| **SFace** | 128 | 128 | **128** | Faqat 128 |
| **VGG-Face** | 512 | 4096 | **512** | Pool layer tanlanadi |
| **DeepFace** | 64 | 256 | **128** | Qatlam o'lchami tanlanadi |
| **OpenFace** | 128 | 128 | **128** | Faqat 128 |
| **DeepID** | 160 | 160 | **160** | Faqat 160 |

**Muhim:** Vektor o'lchami org yaratilganda bir marta tanlanadi.
Keyin o'zgartirilsa — barcha embeddinglar qayta hisoblanishi kerak!

**Nega muhim:**
```
Kichik dim (128): Tez, kam xotira, lekin aniqlik past
O'rta dim (512): Muvozanat
Katta dim (4096): Eng aniq, lekin sekin va ko'p xotira
```

---

### 2.3 Org Sozlamalarida Model Tanlash

```json
{
  "recognition_model": "ArcFace",
  "embedding_dim": 512,
  "detection_model": "RetinaFace",
  "threshold": 0.45,
  "anti_spoofing": false
}
```

**Admin panelda:**
- Model tanlash (dropdown + aniqlik ko'rsatiladi)
- Dimension tanlash (model ga qarab avtomatik cheklanadi)
- Threshold slider
- "Model sinab ko'rish" tugmasi (test rasm bilan)

---

### 2.4 Database o'zgarishi

Har org uchun `face_embeddings` jadvalida `embedding` kolumnasi
vektor o'lchami org ning modeliga mos bo'lishi kerak:

```sql
-- Org yaratilganda dinamik o'lcham bilan
CREATE TABLE org_{slug}.face_embeddings (
    ...
    embedding vector(512)  ← org.embedding_dim dan olinadi
    ...
);
```

**Muammo:** pgvector da dimension statik. Har xil org — har xil vektor o'lchami.
**Yechim:** Har org o'z schemasi bor (allaqachon shunday), shuning uchun har schema da o'z o'lchamida vektor jadval yaratiladi.

---

### 2.5 Model Arxivlash va Cache

Modellar og'ir (10MB — 554MB). Har so'rovda yuklamaydi:

```
1. Server ishga tushganda: default model yuklandi
2. Org boshqa model so'raganda: yuklanadi va cache ga saqlanadi
3. LRU cache: maksimal 5 ta model bir vaqtda xotirada
4. Disk cache: /app/models/ papkasida
```

---

## 3. YUZNI ANIQLASH (Face Detection) MODELLARI (Yangi)

### 3.1 Nima bu?

**Face Recognition** (yuz tanish) ikki bosqichdan iborat:
```
1. Face Detection  → Rasmda yuz qaerda? (bbox)
2. Face Embedding  → Bu yuz kim? (vektor)
```

Hozirgi tizimda faqat InsightFace detection ishlatiladi.
Yangi rejada admin detection modelini ham tanlay oladi.

---

### 3.2 Detection Modellari

| Model | Tezlik | Aniqlik | Kichik yuzlar | Ko'p yuzlar | Xotira |
|-------|--------|---------|---------------|-------------|--------|
| **RetinaFace** | O'rta | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 109MB |
| **MediaPipe** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ | 2MB |
| **YOLOv8-Face** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 6MB |
| **MTCNN** | O'rta | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | 2MB |
| **OpenCV Haar** | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐ | ⭐⭐ | 1MB |
| **SCRFD** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 85MB |

---

### 3.3 Har bir Detection Modeli haqida

#### RetinaFace
- InsightFace da o'rnatilgan, hozir ham shunday ishlatilmoqda
- Landmark detection bor (ko'z, burun, og'iz joylashuvi)
- Eng ishonchli, lekin og'irroq
- **Tavsiya:** Ishlab chiqarish muhiti uchun

#### MediaPipe (Google)
- Google ning yengil modeli
- Real-time uchun mo'ljallangan (telefon, kamera)
- 6 ta landmark
- **Tavsiya:** Tezlik muhim bo'lganda, ko'p yuz yo'q bo'lganda
```python
import mediapipe as mp
mp_face = mp.solutions.face_detection
```

#### YOLOv8-Face
- YOLO arxitekturasi, yuz uchun o'qitilgan
- Eng tez va aniq tandem
- `ultralytics` kutubxonasi
- Ko'p yuzni bir vaqtda aniqlaydi
- **Tavsiya:** Ko'p kamera, guruh rasmlari uchun
```python
from ultralytics import YOLO
model = YOLO("yolov8n-face.pt")
```

#### MTCNN
- Ko'p bosqichli (3 network)
- Kichik yuzlarni yaxshi aniqlaydi
- `facenet-pytorch` kutubxonasi
- **Tavsiya:** Past sifatli rasmlarda

#### SCRFD (InsightFace)
- InsightFace ning yangi detection modeli
- RetinaFace dan tezroq, shu darajada aniq
- **Tavsiya:** RetinaFace o'rniga zamonaviy variant

---

### 3.4 Detection + Recognition Kombinatsiyalari

Admin eng yaxshi kombinatsiyani tanlay oladi:

| Holat | Detection | Recognition | Izoh |
|-------|-----------|-------------|------|
| Eng aniq | RetinaFace | Facenet512 | Sekin, lekin sifatli |
| Eng tez | MediaPipe | GhostFaceNet | Real-time kamera |
| Muvozanat | YOLOv8-Face | ArcFace | Tavsiya etiladi |
| Yengil server | SCRFD | SFace | Kam resurs |
| Ko'p odam | YOLOv8-Face | Facenet512 | Guruh rasmlari |

---

### 3.5 Face Landmarks (Qo'shimcha)

Detection bilan birga landmark ma'lumotlari saqlanishi mumkin:

```json
{
  "face_detected": true,
  "bbox": [x1, y1, x2, y2],
  "landmarks": {
    "left_eye":  [x, y],
    "right_eye": [x, y],
    "nose":      [x, y],
    "mouth_left":  [x, y],
    "mouth_right": [x, y]
  },
  "det_score": 0.98,
  "face_angle": {
    "yaw": -5.2,
    "pitch": 2.1,
    "roll": 0.8
  }
}
```

**Foydalanish:**
- Yuz burchagi juda katta bo'lsa: `"poor_quality": true`
- Ko'zlar yopiq bo'lsa: ogohlantirish

---

## 4. ADMIN PANEL YANGI IMKONIYATLAR

### 4.1 Model Boshqaruv Sahifasi

**Nima ko'rinadi:**
```
┌─────────────────────────────────────────────────┐
│  Recognition Modellari                           │
├─────────────────────────────────────────────────┤
│  ✅ ArcFace (512)     - Yuklangan  [Test] [O'q] │
│  ✅ Facenet512 (512)  - Yuklangan  [Test] [O'q] │
│  ⬜ GhostFaceNet      - Yuklanmagan      [Yukla]│
│  ⬜ Dlib (128)        - Yuklanmagan      [Yukla]│
├─────────────────────────────────────────────────┤
│  Detection Modellari                             │
├─────────────────────────────────────────────────┤
│  ✅ RetinaFace        - Yuklangan  [Test] [O'q] │
│  ✅ MediaPipe         - Yuklangan  [Test] [O'q] │
│  ⬜ YOLOv8-Face       - Yuklanmagan      [Yukla]│
└─────────────────────────────────────────────────┘
```

**Test tugmasi:** Rasm yuklash → model qanday ishlashini ko'rish

### 4.2 Org ga Model Belgilash

Org yaratish/tahrirlash sahifasida:
```
Recognition model: [ArcFace ▾]     Dimension: [512 ▾]
Detection model:   [RetinaFace ▾]
Threshold:         [━━━━●━━━] 0.45
```

---

## 5. ADMIN PANEL UI

### 5.1 Analytics Sahifasi

- Kunlik/haftalik/oylik so'rovlar grafigi
- Org bo'yicha taqqoslash
- Real-time counter
- Model bo'yicha statistika (qaysi model ko'p ishlatilmoqda)

### 5.2 Settings Sahifasi

- Threshold, anti-spoofing sozlamalari
- Model tanlash
- Webhook URL
- Parol o'zgartirish

### 5.3 Real-time Monitoring

- Containerlar holati
- So'nggi 10 ta so'rov
- Xatoliklar grafigi

---

## 6. ISHONCHLILIK

### 6.1 Rate Limiting

```
Redis da: rate:{org_id}:{minute} → counter
429 → "Quota tugadi"
Header: X-RateLimit-Remaining: 45
```

### 6.2 Retry Mexanizmi

- Gateway → Face Core: 3 marta, 500ms
- Webhook: 3 marta, exponential backoff
- `tenacity` kutubxonasi

### 6.3 Health Monitoring + Alertlar

- `GET /health/detailed` → barcha servislar holati
- Alert kanallari: Telegram / Email
- Alert holatlari: servis 30s ishlamasa, error rate 10%+

---

## 7. DEPLOYMENT

### 7.1 HTTPS — Let's Encrypt yoki self-signed

### 7.2 Nginx Reverse Proxy

```
/ → Frontend
/api/ → Gateway
/minio/ → MinIO
```

### 7.3 CI/CD — GitHub Actions

```
git push → test → build → push image → deploy
```

---

## LOG TIZIMI — To'liq Kuzatuv

### LOG.1 Fayl Strukturasi

Har bir tashkilot uchun alohida papka, har bir harakat uchun alohida fayl:

```
logs/
├── orgs/
│   ├── test-bank/
│   │   ├── enroll-2026-03-18.log
│   │   ├── identify-2026-03-18.log
│   │   ├── verify-2026-03-18.log
│   │   ├── delete-2026-03-18.log
│   │   ├── auth-2026-03-18.log
│   │   ├── error-2026-03-18.log
│   │   └── audit-2026-03-18.log    ← barchasi bitta joyda
│   └── uzbank/
│       └── ...
├── system/
│   ├── gateway-2026-03-18.log
│   ├── face-core-2026-03-18.log
│   └── error-2026-03-18.log
└── security/
    ├── suspicious-2026-03-18.log   ← shubhali harakatlar
    ├── blocked-2026-03-18.log      ← bloklangan so'rovlar
    └── spoof-2026-03-18.log        ← soxta yuz urinishlari
```

**Rotation:** Har kuni yangi fayl. 30 kun → zip. 90 kun → o'chiriladi.

---

### LOG.2 Log Formati (JSON Lines)

Har qator — bitta JSON. Hammasida bir xil asosiy maydonlar:

```json
{
  "timestamp": "2026-03-18T10:24:33.412Z",
  "org_slug": "test-bank",
  "action": "identify",
  "request_id": "uuid",
  "ip": "192.168.1.5",
  "api_key_prefix": "sk-org-869d...",
  "result": "found",
  "person_id": "person001",
  "confidence": 0.9734,
  "face_detected": true,
  "liveness_score": 0.94,
  "model": "ArcFace",
  "latency_ms": 187,
  "error": null
}
```

---

### LOG.3 Har Log Turi

| Fayl | Nima yoziladi |
|------|---------------|
| `enroll.log` | person_id, quality_score, model, result (success/updated/no_face) |
| `identify.log` | top_match, confidence, db_persons_count, liveness, latency |
| `verify.log` | person_id, match/no_match, confidence, threshold |
| `delete.log` | person_id, kim o'chirdi, embeddings_removed |
| `auth.log` | API key valid/invalid/expired/quota_exceeded |
| `error.log` | error_type, message, traceback, request_id |
| `audit.log` | barcha yuqoridagilar bitta faylda (qidirish uchun qulay) |
| `suspicious.log` | rapid_requests, wrong_key_repeat, high_failure_rate |
| `spoof.log` | liveness_score, spoof_type (photo/screen/mask) |

---

### LOG.4 "Kim Oxirgi Foydalangan" Tizimi

Redis da har org uchun oxirgi faoliyat saqlanadi (real-time):

```
Redis keys:
  last_activity:{org_slug}          → oxirgi so'rov vaqti va kim
  last_user:{org_slug}:identify     → identify qilgan oxirgi person
  last_user:{org_slug}:enroll       → oxirgi enroll
  recent_activity:{org_slug}        → oxirgi 20 ta harakat (list)
```

**Redis da saqlanadigan ma'lumot:**
```json
{
  "action": "identify",
  "person_id": "person001",
  "confidence": 0.97,
  "ip": "192.168.1.5",
  "timestamp": "2026-03-18T10:24:33Z",
  "result": "found"
}
```

TTL: 24 soat (eskirgan ma'lumot avtomatik o'chadi)

---

### LOG.5 Admin Panelda Log Bo'limi

**Sidebar ga yangi bo'lim qo'shiladi: "Loglar"**

#### A. Live Feed (Real-time)

```
┌─────────────────────────────────────────────────────────┐
│  🟢 LIVE  Oxirgi Faoliyat                    [Pauza]    │
├──────────┬──────────┬──────────┬────────┬───────────────┤
│  Vaqt    │  Org     │  Harakat │ Natija │  Kim          │
├──────────┼──────────┼──────────┼────────┼───────────────┤
│ 10:24:33 │ test-bank│ identify │ ✅found│ person001     │
│ 10:24:21 │ uzbank   │ verify   │ ✅match│ emp-00234     │
│ 10:23:55 │ test-bank│ enroll   │ ✅ok   │ person003     │
│ 10:23:12 │ uzbank   │ identify │ ❌none │ -             │
│ 10:22:48 │ test-bank│ identify │ 🔴spoof│ -             │
└──────────┴──────────┴──────────┴────────┴───────────────┘
```

Yangilanish: WebSocket orqali — yangi log kelganda darhol qo'shiladi.
Filter: Org tanlash, faqat xatolar, faqat spoof.

#### B. Org bo'yicha oxirgi faoliyat

```
┌─────────────────────────────────────────┐
│  test-bank — Oxirgi faoliyat            │
├─────────────────────────────────────────┤
│  So'nggi so'rov:  10:24:33 (2 daqiqa)  │
│  So'nggi foydalanuvchi: person001       │
│  Bugun:  124 so'rov  |  3 xato         │
│  Oyda:   4,231 so'rov                   │
├─────────────────────────────────────────┤
│  Oxirgi 5 ta harakat:                   │
│  ✅ 10:24 identify person001  0.97      │
│  ✅ 10:22 enroll   person003  -         │
│  ❌ 10:18 identify -          no_face   │
│  ✅ 10:15 verify   person001  0.94      │
│  🔴 10:12 identify -          spoof     │
└─────────────────────────────────────────┘
```

#### C. Log Qidirish sahifasi

```
Org: [test-bank ▾]  Tur: [identify ▾]  Natija: [Hammasi ▾]
Sana: [2026-03-18]  IP: [_______]  Person: [_______]
[Qidirish]  [CSV]  [JSON]

Natijalar: 124 ta topildi
──────────────────────────────────────────────
10:24:33  identify  person001  found  0.97  187ms  192.168.1.5
10:18:45  identify  -          no_face  -    45ms  192.168.1.5
10:12:01  identify  -          spoof    0.12  92ms  10.0.0.1  ⚠
```

#### D. Xavfsizlik loglari

```
┌──────────────────────────────────────────────┐
│  🔴 Xavfsizlik Ogohlantirishlari             │
├──────────────────────────────────────────────┤
│  ⚠ 10:12 - test-bank - Soxta yuz (score:0.12)│
│  ⚠ 09:45 - uzbank - Noto'g'ri API key (5x)  │
│  ⚠ 09:30 - test-bank - Rate limit (500/min) │
└──────────────────────────────────────────────┘
```

---

### LOG.6 Texnologiya

| Komponent | Texnologiya |
|-----------|-------------|
| Log yozish | Python `structlog` (JSON format) |
| Fayl boshqaruv | `TimedRotatingFileHandler` (kunlik) |
| Real-time uzatish | WebSocket (FastAPI + Redis Pub/Sub) |
| Oxirgi faoliyat cache | Redis (TTL 24 soat) |
| Qidirish | Fayl ichida `grep` yoki ElasticSearch (katta hajm uchun) |
| Docker volume | `volumes/logs/` — konteyner o'chsa ham loglar saqlanadi |

**Oqim:**
```
So'rov keladi
  → Face Core: natijani qaytaradi
  → Logger: JSON ga yozadi (fayl + Redis pub)
  → Redis Pub/Sub: admin panel WebSocket ga uzatadi
  → Admin panelda: darhol Live Feed da ko'rinadi
```

---

### LOG.7 Avtomatik Ogohlantirish (Log asosida)

| Holat | Shart | Harakat |
|-------|-------|---------|
| Spoof hujumi | 10 daqiqada 5+ spoof | Admin ga alert + IP block |
| Aniqlik pasaydi | Confidence o'rtacha < 0.6 | Admin ga alert |
| Xatolar ko'paydi | Error rate > 5% | Admin ga alert |
| Quota tugayapti | 80% ishlatilgan | Foydalanuvchiga email |
| Noto'g'ri key | Bir IP dan 10+ marta | IP ga warning |

---

## Bajarish Tartibi (Priority)

| # | Vazifa | Murakkablik | Vaqt |
|---|--------|-------------|------|
| 1 | Foydalanuvchi ro'yxatdan o'tish (Auth) | O'rta | 1 kun |
| 2 | Quota / Plan tizimi | O'rta | 1 kun |
| 3 | User Dashboard (UI) | O'rta | 2 kun |
| 4 | **Log tizimi** (fayl + Redis) | O'rta | 1 kun |
| 5 | **Admin Live Feed** (WebSocket) | O'rta | 1 kun |
| 6 | **Log qidirish sahifasi** | Oddiy | 1 kun |
| 7 | Rate Limiting | O'rta | 1 kun |
| 8 | Analytics UI | O'rta | 2 kun |
| 9 | Settings UI | Oddiy | 1 kun |
| 10 | Model tanlash (ArcFace + Facenet512) | Murakkab | 2 kun |
| 11 | Detection modellari (MediaPipe, YOLO) | Murakkab | 2 kun |
| 12 | Admin model boshqaruv sahifasi | O'rta | 1 kun |
| 13 | Webhook | Murakkab | 2 kun |
| 14 | Batch Enroll | Murakkab | 2 kun |
| 15 | Anti-Spoofing | Murakkab | 3 kun |
| 16 | Health Monitoring + Alert | O'rta | 1 kun |
| 17 | Nginx + HTTPS | Oddiy | 0.5 kun |
| 18 | Retry mexanizmi | Oddiy | 0.5 kun |
| 19 | Real-time Monitoring UI | O'rta | 2 kun |
| 20 | CI/CD | O'rta | 1 kun |

**Jami taxminiy vaqt: ~30 ish kuni**

---

## MAXFIYLIK — Rasm Hech Qachon Saqlanmaydi

### PRIVACY.1 Asosiy Qoida

> **Tizim faqat matematik vektor saqlaydi. Rasm hech qachon diskka yozilmaydi.**

```
Rasm keladi (URL yoki base64)
     ↓
Xotirada (RAM) yuklanadi
     ↓
Yuz aniqlanadi → embedding (512 ta son) chiqariladi
     ↓
Embedding DB ga saqlanadi
     ↓
Rasm xotiradan o'chiriladi (garbage collected)
     ↓
Diskda hech narsa qolmaydi
```

Saqlanadigan: `[-0.201, 1.054, 0.380, ...]` — 512 ta son
Saqlanmaydigan: rasming o'zi

---

### PRIVACY.2 Nimalarga tegishli

| Narsa | Saqlanadimi? |
|-------|-------------|
| Yuklangan rasm (URL/base64) | ❌ Hech qachon |
| Crop qilingan yuz | ❌ Hech qachon |
| Thumbnail | ❌ Hech qachon |
| MinIO / S3 ga yuklash | ❌ O'chiriladi (MinIO ishlatilmaydi) |
| Log faylida rasm | ❌ Faqat URL yoziladi, rasm emas |
| Embedding (vektor) | ✅ Saqlanadi |
| Metadata (ism, ID) | ✅ Saqlanadi |
| Audit log (kim, qachon) | ✅ Saqlanadi |

---

### PRIVACY.3 Texnik amalga oshirish

**Face Core da:**
```python
# Rasm xotirada yuklanadi
img = load_image(source)        # RAM da

# Embedding chiqariladi
embedding = extract(img)        # RAM da

# Rasm o'chiriladi
del img                         # RAM dan tozalanadi

# Faqat embedding saqlanadi
save_to_db(embedding)
```

**Logda faqat URL yoziladi:**
```json
{
  "image_source": "url",
  "image_url_domain": "hrm-api.railway.uz",  ← to'liq URL emas
  "image_stored": false
}
```

**MinIO:** O'chiriladi, ishlatilmaydi.
**docker-compose.yml:** `minio` service olib tashlanadi.

---

### PRIVACY.4 Foydalanuvchiga ko'rinadigan kafolat

User Dashboard da:
```
🔒 Maxfiylik kafolati
   Bu tizim sizning rasmlaringizni HECH QACHON
   saqlamaydi. Faqat matematik vektor (embedding)
   saqlanadi. Vektordan asl rasmni tiklash
   texnik jihatdan MUMKIN EMAS.
```

Admin panelda ham:
```
⚙ Tizim sozlamasi:  Rasm saqlash: O'CHIRILGAN (o'zgartirib bo'lmaydi)
```

---

## BO'LIMLAR TIZIMI (Departments) — Tezlashtirish

### DEPT.1 G'oya

Katta org (10,000 kishi) → Bo'limlarga bo'linadi → Har bo'limda qidiruv tezroq.

**Muhim:** Vektor nusxa olinmaydi. Faqat `person_id` havolasi yaratiladi.

```
org_uzbank (10,000 kishi, vektorlar bilan)
     │
     ├── Bo'lim: toshkent-filiali   → 500 kishi havola
     ├── Bo'lim: samarqand-filiali  → 300 kishi havola
     ├── Bo'lim: bosh-ofis          → 150 kishi havola
     └── Bo'lim: xavfsizlik         → 50 kishi havola

Identify "toshkent-filiali" da → faqat 500 vektor ichida qidiradi
Identify "org_uzbank" da       → barcha 10,000 vektor ichida qidiradi
```

---

### DEPT.2 Database Strukturasi

```sql
-- Bo'limlar jadvali (org schemasi ichida)
CREATE TABLE org_uzbank.departments (
    id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name       VARCHAR(100) NOT NULL,
    slug       VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Bo'lim ↔ Person havola jadvali (vektor nusxa yo'q!)
CREATE TABLE org_uzbank.department_persons (
    department_id UUID REFERENCES org_uzbank.departments(id) ON DELETE CASCADE,
    person_id     UUID REFERENCES org_uzbank.persons(id) ON DELETE CASCADE,
    added_at      TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (department_id, person_id)
);

CREATE INDEX idx_dept_persons ON org_uzbank.department_persons(department_id);
```

**Qidiruv so'rovi (bo'lim ichida):**
```sql
SELECT p.external_id, p.metadata,
       1 - (fe.embedding <=> '{vektor}'::vector) AS confidence
FROM org_uzbank.face_embeddings fe
JOIN org_uzbank.persons p ON p.id = fe.person_id
JOIN org_uzbank.department_persons dp ON dp.person_id = p.id
WHERE dp.department_id = 'dept-uuid'
ORDER BY fe.embedding <=> '{vektor}'::vector
LIMIT 5;
```

---

### DEPT.3 API Endpointlar

```
# Bo'lim yaratish
POST   /{org_key}/departments
Body:  { "name": "Toshkent Filiali", "slug": "toshkent" }

# Bo'limlar ro'yxati
GET    /{org_key}/departments

# Bo'limga odamlar qo'shish (person_id lar beriladi)
POST   /{org_key}/departments/{dept_slug}/members
Body:  { "person_ids": ["id1", "id2", "id3", ...] }

# Bo'limdagi odamlar
GET    /{org_key}/departments/{dept_slug}/members

# Bo'limdan odam chiqarish
DELETE /{org_key}/departments/{dept_slug}/members/{person_id}

# Bo'lim ichida identify
POST   /{org_key}/departments/{dept_slug}/identify
Body:  { "image": "url_yoki_base64", "top_k": 3 }

# Bo'lim ichida verify
POST   /{org_key}/departments/{dept_slug}/verify
Body:  { "image": "...", "person_id": "12345" }

# Bo'limni o'chirish (vektorlar saqlanadi, faqat havola o'chadi)
DELETE /{org_key}/departments/{dept_slug}
```

---

### DEPT.4 Foydalanish Senariylari

**Ssenariy 1 — Bank filiallari:**
```
uzbank (50,000 xodim)
├── toshkent-filiali   (2,000 xodim) → kirish nazorati
├── samarqand-filiali  (1,500 xodim) → kirish nazorati
└── bosh-ofis          (500 xodim)   → maxsus xona kirish
```
Har filial faqat o'z xodimlarini taniydi → tezroq, xavfsizroq

**Ssenariy 2 — Universitet:**
```
university (30,000 talaba)
├── informatika-fakulteti  (5,000)
├── tibbiyot-fakulteti     (8,000)
└── kutubxona             (barcha 30,000)
```

**Ssenariy 3 — Bir kishi bir nechta bo'limda:**
```
Ali Valiyev → ham "xavfsizlik" da, ham "bosh-ofis" da
(vektor bir marta saqlangan, ikki joyga havola qilingan)
```

---

### DEPT.5 Tezlik Taqqoslama

| Holat | Qidiruv soni | Taxminiy vaqt |
|-------|-------------|---------------|
| Org: 50,000 kishi | 50,000 vektor | ~850ms |
| Bo'lim: 2,000 kishi | 2,000 vektor | ~35ms |
| Bo'lim: 500 kishi | 500 vektor | ~9ms |

**25x tezlashish** — bo'limda 2000 kishi bo'lsa!

---

### DEPT.6 Admin Panelda Bo'lim Boshqaruvi

Org sahifasida yangi tab: **"Bo'limlar"**

```
┌─────────────────────────────────────────────────────┐
│  uzbank — Bo'limlar                    [+ Yangi]    │
├─────────────────────────────────────────────────────┤
│  toshkent-filiali    2,000 kishi   [Ko'r] [O'chir] │
│  samarqand-filiali   1,500 kishi   [Ko'r] [O'chir] │
│  bosh-ofis             500 kishi   [Ko'r] [O'chir] │
├─────────────────────────────────────────────────────┤
│  [+ Bo'lim yaratish]                                │
│                                                     │
│  Mavjud person_id larni tanlang yoki:               │
│  [CSV yuklash: person_id lar ro'yxati]              │
└─────────────────────────────────────────────────────┘
```

**CSV import formatı:**
```csv
person_id
emp-00234
emp-00567
emp-00891
```

---

## Ochiq Savollar

1. **User dashboard:** Ro'yxatdan o'tish avtomatikmi yoki admin tasdiqlashimi?
2. **Free plan limiti:** 500 so'rov oyiga yetarlimi?
3. **Model yuklash:** Foydalanuvchi o'zi model yuklay oladimi yoki faqat admin?
4. **YOLOv8-Face modeli:** Qaysi versiya — nano (tez) yoki large (aniq)?
5. **Muddati tugash:** API key o'chirilsinmi yoki faqat bloklangan holatga o'tsinmi?
6. **Anti-spoofing:** Alohida mikroservismi yoki face-core ichida?
7. **Alert kanali:** Telegram botmi yoki email?
8. **Log saqlash muddati:** 30 kun yetarlimi yoki ko'proq?
9. **Log qidirish:** Oddiy grep yetarlimi yoki ElasticSearch kerakmi?
