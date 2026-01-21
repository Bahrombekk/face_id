# Yuz Tanish API Hujjatlari

InsightFace chuqur o'rganish modellari yordamida yuz tanish, ro'yxatdan o'tkazish, emotsiyalarni tahlil qilish va yuzlarni solishtirish uchun to'liq REST API.

## Mundarija

- [Boshlash](#boshlash)
- [Interaktiv API Hujjatlari](#interaktiv-api-hujjatlari)
- [API Endpointlar Ko'rinishi](#api-endpointlar-korinishi)
- [Batafsil Endpoint Hujjatlari](#batafsil-endpoint-hujjatlari)
- [WebSocketReal-vaqt Tanish](#websocket-real-vaqt-tanish)
- [Xatolarni Boshqarish](#xatolarni-boshqarish)
- [Eng Yaxshi Amaliyotlar](#eng-yaxshi-amaliyotlar)

---

## Boshlash

### O'rnatish

1. Bog'liqliklarni o'rnating:

```bash
pip install -r requirements.server.txt
```

2. Serverni ishga tushiring:

```bash
python3 run_api1.py
```

API `http://localhost:8000` manzilida mavjud bo'ladi

### Asosiy URL

```
http://localhost:8000
```

---

## Interaktiv API Hujjatlari

**Swagger UI integratsiya qilingan!** Interaktiv hujjatlarga quyidagi manzildan kiring:

```
http://localhost:8000/api/docs
```

Swagger UI quyidagilarni taqdim etadi:

- So'rov/javob namunalari bilan to'liq API ma'lumotnomasi
- Interaktiv test interfeysi - brauzeringizdan to'g'ridan-to'g'ri endpointlarni sinab ko'ring
- Batafsil schema ta'riflari
- Javob kodlari tushuntirishlari

---

## API Endpointlar Ko'rinishi

### Salomatlik va Holat

| Endpoint      | Metod | Tavsif                                  |
| ------------- | ----- | --------------------------------------- |
| `/api/health` | GET   | API salomatligini tekshirish            |
| `/api/mode`   | GET   | Joriy ish rejimini olish                |
| `/api/mode`   | POST  | Ish rejimini o'rnatish (HTTP/WebSocket) |

### Yuzni Ro'yxatdan O'tkazish

| Endpoint                  | Metod | Tavsif                                     |
| ------------------------- | ----- | ------------------------------------------ |
| `/api/enroll/single`      | POST  | Bitta yuzni ro'yxatdan o'tkazish           |
| `/api/enroll/from-json`   | POST  | JSON URLlar orqali ommaviy ro'yxatga olish |
| `/api/enroll/from-folder` | POST  | Mahalliy papkadan ommaviy ro'yxatga olish  |

### Yuzni Tanish

| Endpoint          | Metod | Tavsif                             |
| ----------------- | ----- | ---------------------------------- |
| `/api/recognize`  | POST  | Yuz orqali shaxsni aniqlash        |
| `/api/check-face` | POST  | Yuz bazada mavjudligini tekshirish |

### Yuzni Tahlil Qilish

| Endpoint               | Metod | Tavsif                        |
| ---------------------- | ----- | ----------------------------- |
| `/api/analyze-emotion` | POST  | Yuzdan emotsiyalarni aniqlash |
| `/api/compare-faces`   | POST  | Ikki yuzni solishtirish       |

### Foydalanuvchilarni Boshqarish

| Endpoint               | Metod  | Tavsif                                              |
| ---------------------- | ------ | --------------------------------------------------- |
| `/api/users`           | GET    | Barcha ro'yxatdan o'tgan foydalanuvchilarni ko'rish |
| `/api/users/<user_id>` | DELETE | Foydalanuvchini o'chirish                           |
| `/api/stats`           | GET    | Ma'lumotlar bazasi statistikasi                     |

### Ma'lumotlar Bazasi Operatsiyalari

| Endpoint              | Metod | Tavsif                                            |
| --------------------- | ----- | ------------------------------------------------- |
| `/api/clear-datasets` | POST  | Ma'lumotlar to'plamlarini tozalash                |
| `/api/clear-database` | POST  | Barcha yuz kodlarini o'chirish (tasdiqlash kerak) |

---

## Batafsil Endpoint Hujjatlari

### 1. Salomatlikni Tekshirish

**GET** `/api/health`

API ishlab turganligini tekshirish va tizim ma'lumotlarini olish.

**Javob:**

```json
{
  "status": "OK",
  "model": "buffalo_l",
  "realtime_mode": false
}
```

---

### 2. Bitta Yuzni Ro'yxatdan O'tkazish

**POST** `/api/enroll/single`

Yangi yuzni ma'lumotlar bazasiga ro'yxatdan o'tkazish.

**So'rov Tanasi:**

```json
{
  "user_id": "john_doe_123",
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "success": true,
  "user_id": "john_doe_123"
}
```

**Xato Javobi (409) - Yuz Allaqachon Mavjud:**

```json
{
  "error": "FACE_ALREADY_EXISTS",
  "matched_user_id": "existing_user_456",
  "confidence": 0.92
}
```

**Xato Javobi (400) - Yuz Topilmadi:**

```json
{
  "error": "FACE_NOT_FOUND"
}
```

**Xususiyatlar:**

- Rasmdagi eng katta yuzni avtomatik aniqlaydi
- Takroriy ro'yxatdan o'tishlarni oldini oladi
- Data URI prefiksi bilan yoki o'rta base64 rasmlarni qabul qiladi
- Agar yuz allaqachon mavjud bo'lsa, mos foydalanuvchi ID-sini qaytaradi

---

### 3. Yuzni Tanish

**POST** `/api/recognize`

Yuz rasmi orqali shaxsni aniqlash.

**So'rov Tanasi:**

```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Muvaffaqiyatli Javob (200) - Yuz Tanildi:**

```json
{
  "recognized": true,
  "user_id": "john_doe_123",
  "confidence": 0.876,
  "bbox": [120, 80, 320, 280]
}
```

**Javob (200) - Yuz Tanilmadi:**

```json
{
  "recognized": false,
  "bbox": [120, 80, 320, 280]
}
```

**Eslatmalar:**

- Faqat `realtime_mode` `false` bo'lganda ishlaydi
- Chegaraviy quti koordinatalarini `[x1, y1, x2, y2]` formatida qaytaradi
- Ishonch darajasi 0.5 dan 1.0 gacha
- Bir nechta yuzlar mavjud bo'lsa, eng kattasini qayta ishlaydi

---

### 4. Emotsiyalarni Tahlil Qilish

**POST** `/api/analyze-emotion`

Yuz ifodalaridan emotsiyalarni aniqlash.

**So'rov Tanasi:**

```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "status": "OK",
  "dominant_emotion": "happy",
  "emotion": {
    "angry": 0.05,
    "disgust": 0.01,
    "fear": 0.02,
    "happy": 0.85,
    "sad": 0.03,
    "surprise": 0.02,
    "neutral": 0.02
  }
}
```

**Aniqlangan Emotsiyalar:**

- Xursand (Happy)
- G'amgin (Sad)
- G'azablangan (Angry)
- Qo'rqqan (Fearful)
- Hayron (Surprised)
- Jirkanch (Disgusted)
- Neytral (Neutral)

---

### 5. Ikki Yuzni Solishtirish

**POST** `/api/compare-faces`

Ikki yuz rasmi o'rtasidagi o'xshashlikni hisoblash.

**So'rov Tanasi:**

```json
{
  "image1": "data:image/jpeg;base64,/9j/4AAQSkZJRg...",
  "image2": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "similarity_score": 0.8234,
  "probability_percent": 91.17,
  "same_person": true
}
```

**Ko'rsatkichlar:**

- `similarity_score`: Kosinus o'xshashligi (-1 dan 1 gacha, yuqori = ko'proq o'xshash)
- `probability_percent`: Foiz sifatida o'xshashlik (0-100%)
- `same_person`: Konfiguratsiya qilingan chegaraga asoslangan mantiqiy qiymat

**Foydalanish Holatlari:**

- Shaxsni tasdiqlash (1:1 solishtirish)
- Dublikatlarni aniqlash
- Ma'lumotlar bazasiga ro'yxatdan o'tkazmasdan yuzlarni solishtirish

---

### 6. JSON dan Ommaviy Ro'yxatga Olish

**POST** `/api/enroll/from-json`

Foto URLlari bilan JSON massividan bir nechta foydalanuvchilarni ro'yxatdan o'tkazish.

**So'rov Tanasi:**

```json
[
  {
    "full_name": "John Doe",
    "photo": "https://example.com/photos/john_doe.jpg"
  },
  {
    "full_name": "Jane Smith",
    "photo": "https://example.com/photos/jane_smith.jpg"
  }
]
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "total": 10,
  "added": ["John Doe", "Jane Smith"],
  "failed": ["Bob Johnson"],
  "details": [
    {
      "user_id": "Bob Johnson",
      "reason": "FACE_NOT_FOUND"
    }
  ]
}
```

**Xususiyatlar:**

- Rasmlarni URLlardan avtomatik yuklab oladi
- Ba'zi ro'yxatga olishlar muvaffaqiyatsiz bo'lsa ham, jarayonni davom ettiradi
- Har bir foydalanuvchi uchun batafsil natijalarni qaytaradi
- Takroriy ro'yxatdan o'tishlarni oldini oladi

---

### 7. Papkadan Ommaviy Ro'yxatga Olish

**POST** `/api/enroll/from-folder`

Mahalliy papkadan bir nechta foydalanuvchilarni ro'yxatdan o'tkazish.

**So'rov Tanasi:**

```json
{
  "folder_path": "/path/to/faces/folder"
}
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "folder": "/path/to/faces/folder",
  "total_files": 25,
  "added_count": 20,
  "failed_count": 5,
  "added_users": ["user1", "user2", "user3"],
  "failed_users": ["user4", "user5"],
  "details": [
    {
      "user_id": "user4",
      "reason": "FACE_NOT_FOUND"
    }
  ]
}
```

**Talablar:**

- Papka serverda mavjud bo'lishi kerak
- Qo'llab-quvvatlanadigan formatlar: `.jpg`, `.jpeg`, `.png`
- Fayl nomi (kengaytmasiz) `user_id` bo'ladi
  - Misol: `john_doe.jpg` → `user_id: "john_doe"`

---

### 8. Barcha Foydalanuvchilarni Ko'rish

**GET** `/api/users`

Ro'yxatdan o'tgan barcha foydalanuvchilar ro'yxatini olish.

**Muvaffaqiyatli Javob (200):**

```json
[
  {
    "user_id": "john_doe_123",
    "faces": 1
  },
  {
    "user_id": "jane_smith_456",
    "faces": 1
  }
]
```

---

### 9. Foydalanuvchini O'chirish

**DELETE** `/api/users/<user_id>`

Foydalanuvchini ma'lumotlar bazasidan olib tashlash.

**Misol:**

```
DELETE /api/users/john_doe_123
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "deleted": true
}
```

**Ogohlantirish:** Bu operatsiyani bekor qilib bo'lmaydi. Foydalanuvchi qayta tanilishi uchun qayta ro'yxatdan o'tishi kerak bo'ladi.

---

### 10. Statistikani Olish

**GET** `/api/stats`

Ma'lumotlar bazasi statistikasini olish.

**Muvaffaqiyatli Javob (200):**

```json
{
  "users": 150,
  "faces": 150
}
```

---

### 11. Ma'lumotlar Bazasini Tozalash

**POST** `/api/clear-database`

Ma'lumotlar bazasidan barcha ro'yxatdan o'tgan yuzlarni o'chirish.

**So'rov Tanasi:**

```json
{
  "confirm": true
}
```

**Muvaffaqiyatli Javob (200):**

```json
{
  "status": "OK",
  "message": "Face embeddings database cleared",
  "users_removed": 150,
  "faces_removed": 150
}
```

**Xavfsizlik Javobi (200) - Tasdiqsiz:**

```json
{
  "status": "SKIPPED",
  "message": "Database not cleared. Set confirm=true to proceed."
}
```

**⚠️ MUHIM OGOHLANTIRISH:**

- BARCHA ro'yxatdan o'tgan foydalanuvchilarni o'chiradi
- Operatsiyani BEKOR QILIB BO'LMAYDI
- `confirm: true` parametri talab qilinadi

---

## WebSocket Real-vaqt Tanish

API WebSocket orqali real-vaqt yuz tanishni qo'llab-quvvatlaydi.

### Real-vaqt Rejimini Yoqish

**POST** `/api/mode`

```json
{
  "realtime_mode": true
}
```

### WebSocket ga Ulanish

```javascript
const socket = io('http://localhost:8000');

// Tanish uchun kadr yuborish
socket.emit('frame', {
  image: 'base64_encoded_image_data',
});

// Natijalarga eshitish
socket.on('result', (data) => {
  console.log(data);
  // {
  //   "recognized": true,
  //   "user_id": "john_doe_123",
  //   "confidence": 0.876,
  //   "bbox": [120, 80, 320, 280]
  // }
});

// Xatolarga eshitish
socket.on('error', (data) => {
  console.error(data.message);
});
```

**Eslatmalar:**

- Real-vaqt rejimi HTTP `/api/recognize` endpointini o'chiradi
- Jonli video oqimi tanish uchun foydalanish
- HTTP polling dan pastroq kechikish

---

## Xatolarni Boshqarish

### Umumiy Xato Kodlari

| HTTP Kod | Tavsif                                                                 |
| -------- | ---------------------------------------------------------------------- |
| 200      | Muvaffaqiyat                                                           |
| 400      | Noto'g'ri So'rov - Parametrlar etishmayapti yoki noto'g'ri ma'lumotlar |
| 409      | Konflikt - Yuz allaqachon mavjud yoki rejim konflikti                  |
| 500      | Ichki Server Xatosi                                                    |

### Umumiy Xato Xabarlari

| Xato                         | Ma'nosi                                                |
| ---------------------------- | ------------------------------------------------------ |
| `user_id_and_image_required` | Kerakli parametrlar etishmayapti                       |
| `image_required`             | Rasm parametri etishmayapti                            |
| `FACE_NOT_FOUND`             | Rasmda yuz topilmadi                                   |
| `FACE_ALREADY_EXISTS`        | Yuz allaqachon ro'yxatdan o'tgan                       |
| `REALTIME_MODE_ENABLED`      | WebSocket rejimida HTTP tanishdan foydalanib bo'lmaydi |
| `folder_path_required`       | Papka yo'li etishmayapti                               |
| `folder_not_found`           | Papka mavjud emas                                      |

---

## Eng Yaxshi Amaliyotlar

### Rasm Sifati

- **Ruxsat:** 640x480 yoki undan yuqori tavsiya etiladi
- **Yuz Hajmi:** Yuz kamida 100x100 piksel bo'lishi kerak
- **Yoritish:** Yaxshi yoritilgan, old tomondan fotolar eng yaxshi ishlaydi
- **Format:** JPEG yoki PNG, base64 kodlangan

### Ro'yxatdan O'tkazish

- Yuqori sifatli, aniq yuz rasmlari bilan ro'yxatdan o'ting
- Yaxshi yoritishli old tomondan fotolardan foydalaning
- Eng yaxshi natijalar uchun rasmda bitta yuz
- Ko'zoynak, niqob yoki to'siqlardan saqlaning

### Tanish

- Ro'yxatdan o'tkazish bilan bir xil yoritish sharoitlari aniqlikni oshiradi
- Ramkada bir nechta yuzlar: eng katta yuz qayta ishlanadi
- Ishonch > 0.75 kuchli moslikni ko'rsatadi
- Agar ishonch doimiy ravishda past bo'lsa, qayta ro'yxatdan o'tishni o'ylab ko'ring

### Ishlash

- Real-vaqt ilovalar uchun WebSocket rejimidan foydalaning
- Samaradorlik uchun `/api/enroll/from-folder` orqali ommaviy ro'yxatga oling
- Ma'lumotlar bazasi hajmini kuzatish uchun `/api/stats` ni monitoring qiling
- Ishlashni saqlash uchun foydalanilmagan foydalanuvchilarni tozalang

### Xavfsizlik

- Autentifikatsiya/avtorizatsiyani amalga oshiring (asosiy API ga kiritilmagan)
- Ishlab chiqarishda HTTPS dan foydalaning
- Fayl yuklashlarni tekshiring
- Ro'yxatdan o'tkazish endpointlarini tezlik bilan cheklang
- Halokatli operatsiyalar uchun tasdiqni talab qiling

---

## Texnik Tafsilotlar

### Yuzni Aniqlash Modeli

- **Dvigatel:** InsightFace
- **Model:** buffalo_l (konfiguratsiya qilinadigan)
- **Aniqlash Chegarasi:** Konfiguratsiyada sozlanadi
- **Embedding Hajmi:** 512 o'lchovli vektorlar

### O'xshashlikni Hisoblash

- **Usul:** Kosinus o'xshashligi
- **Diapazon:** -1 dan 1 gacha (yuqori = ko'proq o'xshash)
- **Chegara:** Moslashtirish uchun sozlanishi mumkin bo'lgan tolerantlik

### Ma'lumotlar Bazasi

- **Tur:** LMDB (Lightning Memory-Mapped Database)
- **Saqlash:** Yuz embeddingleri (xom rasmlar emas)
- **Ishlash:** O(n) qidiruv murakkabligi

---

## Misol Ish Jarayonlari

### Ish Jarayoni 1: Bitta Foydalanuvchini Ro'yxatga Olish va Tanish

1. **Foydalanuvchini ro'yxatdan o'tkazing:**

```bash
curl -X POST http://localhost:8000/api/enroll/single \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "alice",
    "image": "data:image/jpeg;base64,..."
  }'
```

2. **Foydalanuvchini tanish:**

```bash
curl -X POST http://localhost:8000/api/recognize \
  -H "Content-Type: application/json" \
  -d '{
    "image": "data:image/jpeg;base64,..."
  }'
```

### Ish Jarayoni 2: Ommaviy Ro'yxatdan O'tkazish

1. **Rasmlar bilan papkani tayyorlang:**

```
/photos/
  ├── alice.jpg
  ├── bob.jpg
  └── charlie.jpg
```

2. **Ommaviy ro'yxatdan o'tkazing:**

```bash
curl -X POST http://localhost:8000/api/enroll/from-folder \
  -H "Content-Type: application/json" \
  -d '{
    "folder_path": "/photos"
  }'
```

3. **Ro'yxatdan o'tishni tekshiring:**

```bash
curl http://localhost:8000/api/users
```

---

## Qo'llab-quvvatlash

Muammolar yoki savollar uchun:

1. Interaktiv hujjatlar uchun [Swagger UI](http://localhost:8000/api/docs) ni tekshiring
2. API javoblaridagi xato xabarlarini ko'rib chiqing
3. Batafsil xato ma'lumotlari uchun jurnallarni tekshiring

---

**Oxirgi Yangilanish:** 2025-12-26
**API Versiyasi:** 1.0.0
