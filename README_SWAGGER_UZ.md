# Yuz Tanish API - Swagger Integratsiyasi Tugallandi! ✅

## 🎉 Yangi Nima

Yuz Tanish API sizda endi **to'liq Swagger/OpenAPI hujjatlari** bor!

## 🚀 Tezkor Boshlash

### 1. API Serverni Ishga Tushirish

```bash
python3 run_api1.py
```

Yoki muqobil ravishda:
```bash
source venv/bin/activate
python3 faceid/faceid_api.py
```

### 2. Swagger Hujjatlariga Kirish

Brauzeringizni oching va quyidagi manzilga o'ting:

```
http://localhost:8000/api/docs
```

## 📚 Hujjatlar Ko'rinishi

### Nima Kiritilgan

✅ **Interaktiv Swagger UI** `/api/docs` da
- Barcha endpointlarni to'g'ridan-to'g'ri brauzeringizdan sinab ko'ring
- So'rov/javob sxemalarini ko'ring
- Misol ma'lumotlarni ko'ring
- Toifalar bo'yicha tashkil etilgan

✅ **OpenAPI Spetsifikatsiyasi** `/apispec.json` da
- Mashinada o'qiladigan API ta'rifi
- Kod yaratish uchun foydalaning
- Postman, Insomnia va boshqalarga import qiling

✅ **16 ta To'liq Hujjatlashtirilgan Endpoint**
- Salomatlik va Holat (3 ta endpoint)
- Yuzni Ro'yxatdan O'tkazish (3 ta endpoint)
- Yuzni Tanish (2 ta endpoint)
- Yuzni Tahlil Qilish (2 ta endpoint)
- Foydalanuvchilarni Boshqarish (3 ta endpoint)
- Ma'lumotlar Bazasi Operatsiyalari (2 ta endpoint)

## 📖 Hujjatlar Fayllari

| Fayl | Tavsif |
|------|--------|
| [API_HUJJATLARI_UZ.md](API_HUJJATLARI_UZ.md) | Misollar bilan to'liq API ma'lumotnomasi |
| [SWAGGER_TEZKOR_BOSHLASH_UZ.md](SWAGGER_TEZKOR_BOSHLASH_UZ.md) | Swagger UI dan foydalanish uchun tezkor qo'llanma |
| Ushbu fayl | Tezkor boshlash qo'llanmasi |

## 🎯 Asosiy Xususiyatlar

### 1. Tashkil Etilgan Toifalar

Endpointlar 6 ta mantiqiy toifaga guruhlangan:
- **Salomatlik va Holat** - Tizim monitoringi
- **Yuzni Ro'yxatdan O'tkazish** - Ma'lumotlar bazasiga yuzlar qo'shish
- **Yuzni Tanish** - Yuzlarni aniqlash
- **Yuzni Tahlil Qilish** - Emotsiyalar va solishtirishlar
- **Foydalanuvchilarni Boshqarish** - Foydalanuvchilarni boshqarish
- **Ma'lumotlar Bazasi Operatsiyalari** - Ma'lumotlarni boshqarish

### 2. Boy Hujjatlar

Har bir endpoint quyidagilarni o'z ichiga oladi:
- Qisqacha va batafsil tavsif
- Foydalanish holatlari
- Turlar va misollar bilan parametrlar
- So'rov sxemalari
- Barcha javob kodlari (200, 400, 409, 500)
- Javob sxemalari
- Real dunyo misollari

### 3. Interaktiv Sinov

Kod yozmasdan endpointlarni sinang:
- Istalgan endpointga bosing
- "Try it out" ni bosing
- Parametrlarni to'ldiring
- "Execute" ni bosing
- Natijalarni ko'ring

## 🔧 Umumiy Vazifalar

### Salomatlik Endpointini Sinash

1. `http://localhost:8000/api/docs` ga o'ting
2. **GET /api/health** ni kengaytiring
3. **"Try it out"** ni bosing
4. **"Execute"** ni bosing
5. Javobni ko'ring

### Yuzni Ro'yxatdan O'tkazish

1. **POST /api/enroll/single** ni kengaytiring
2. **"Try it out"** ni bosing
3. JSON kiriting:
```json
{
  "user_id": "test_user",
  "image": "data:image/jpeg;base64,SIZNING_BASE64_RASMINGIZ"
}
```
4. **"Execute"** ni bosing

### Yuzni Tanish

1. **POST /api/recognize** ni kengaytiring
2. **"Try it out"** ni bosing
3. JSON kiriting:
```json
{
  "image": "data:image/jpeg;base64,SIZNING_BASE64_RASMINGIZ"
}
```
4. **"Execute"** ni bosing

## 🛠️ Integratsiya

### OpenAPI Spetsifikatsiyasini Eksport Qilish

```bash
curl http://localhost:8000/apispec.json > openapi.json
```

### Postman ga Import Qilish

1. Postman ni oching
2. **Import** ni bosing
3. URL kiriting: `http://localhost:8000/apispec.json`
4. **Import** ni bosing

### Mijoz Kodini Yaratish

```bash
# OpenAPI Generator ni o'rnating
npm install @openapitools/openapi-generator-cli -g

# Python mijozini yarating
openapi-generator-cli generate \
  -i http://localhost:8000/apispec.json \
  -g python \
  -o ./python-client

# JavaScript mijozini yarating
openapi-generator-cli generate \
  -i http://localhost:8000/apispec.json \
  -g javascript \
  -o ./js-client
```

## 📋 Barcha Endpointlar

### Salomatlik va Holat
- `GET /api/health` - API salomatligini tekshirish
- `GET /api/mode` - Ish rejimini olish
- `POST /api/mode` - Ish rejimini o'rnatish

### Yuzni Ro'yxatdan O'tkazish
- `POST /api/enroll/single` - Bitta yuzni ro'yxatdan o'tkazish
- `POST /api/enroll/from-json` - JSON/URLlardan ommaviy ro'yxatga olish
- `POST /api/enroll/from-folder` - Papkadan ommaviy ro'yxatga olish

### Yuzni Tanish
- `POST /api/recognize` - Yuzni tanish (HTTP rejimi)
- `POST /api/check-face` - Yuz mavjudligini tekshirish

### Yuzni Tahlil Qilish
- `POST /api/analyze-emotion` - Emotsiyalarni aniqlash
- `POST /api/compare-faces` - Ikki yuzni solishtirish

### Foydalanuvchilarni Boshqarish
- `GET /api/users` - Barcha foydalanuvchilarni ko'rsatish
- `DELETE /api/users/<user_id>` - Foydalanuvchini o'chirish
- `GET /api/stats` - Ma'lumotlar bazasi statistikasi

### Ma'lumotlar Bazasi Operatsiyalari
- `POST /api/clear-datasets` - Ma'lumotlar to'plamlarini tozalash
- `POST /api/clear-database` - Yuz kodlarini tozalash (tasdiqlash kerak)

## 🔑 Asosiy Yaxshilanishlar

### Oldin
- API hujjatlari yo'q edi
- Qo'lda sinov talab qilingan
- Noaniq so'rov/javob formatlari
- Interaktiv interfeys yo'q

### Hozir
✅ To'liq OpenAPI/Swagger hujjatlari
✅ Interaktiv sinov interfeysi
✅ Aniq so'rov/javob misollari
✅ Toifa bo'yicha tashkil etilgan
✅ Professional API tajribasi

## 📝 Misol So'rovlar

### Salomatlikni Tekshirish
```bash
curl http://localhost:8000/api/health
```

### Foydalanuvchini Ro'yxatdan O'tkazish
```bash
curl -X POST http://localhost:8000/api/enroll/single \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "john_doe",
    "image": "data:image/jpeg;base64,..."
  }'
```

### Yuzni Tanish
```bash
curl -X POST http://localhost:8000/api/recognize \
  -H "Content-Type: application/json" \
  -d '{
    "image": "data:image/jpeg;base64,..."
  }'
```

### Statistikani Olish
```bash
curl http://localhost:8000/api/stats
```

## 🎨 Swagger UI Xususiyatlari

- **Qidiruv** - Endpointlarni nom bo'yicha filtrlash
- **Hammasini Kengaytirish** - Barcha endpointlarni bir vaqtning o'zida ko'rish
- **Modellar** - Ma'lumotlar sxemalarini ko'rish
- **Avtorizatsiya** - Autentifikatsiyani sozlash (qo'shilgan bo'lsa)
- **Try it out** - Interaktiv sinov
- **Yuklab olish** - OpenAPI spetsifikatsiyasini eksport qilish

## 🔗 Foydali Havolalar

- **Swagger UI:** http://localhost:8000/api/docs
- **OpenAPI Spetsifikatsiyasi:** http://localhost:8000/apispec.json
- **To'liq Hujjatlar:** [API_HUJJATLARI_UZ.md](API_HUJJATLARI_UZ.md)
- **Tezkor Boshlash Qo'llanmasi:** [SWAGGER_TEZKOR_BOSHLASH_UZ.md](SWAGGER_TEZKOR_BOSHLASH_UZ.md)

## 💡 Maslahatlar

1. **`/api/health` dan boshlang** - API ishlab turganini tekshiring
2. **"Try it out" dan foydalaning** - Sinashning eng tez yo'li
3. **Misollarni tekshiring** - Har bir endpointda namunali ma'lumotlar bor
4. **Tavsiflarni o'qing** - Har bir endpoint nima qilishini tushunib oling
5. **Javob kodlarini tekshiring** - Nimani kutishni bilib oling

## 🚨 Muammolarni Bartaraf Etish

### Swagger UI Yuklanmayapti
```bash
# Server ishlab turganini tekshiring
curl http://localhost:8000/api/health

# Serverni qayta ishga tushiring
python3 run_api1.py
```

### Import Xatolari
```bash
# Bog'liqliklarni o'rnating
pip install -r requirements.txt
```

### Port Allaqachon Band
```bash
# Mavjud jarayonni to'xtatish
lsof -ti:8000 | xargs kill -9

# Qayta ishga tushiring
python3 run_api1.py
```

## 📦 Qo'shilgan Bog'liqliklar

- `flasgger>=0.9.5` - Swagger/OpenAPI integratsiyasi
- `flask>=2.0.0` - Web framework
- `flask-cors>=3.0.0` - CORS qo'llab-quvvatlash
- `flask-socketio>=5.0.0` - WebSocket qo'llab-quvvatlash

## 🎓 Ko'proq O'rganish

- [Swagger Hujjatlari](https://swagger.io/docs/)
- [OpenAPI Spetsifikatsiyasi](https://spec.openapis.org/oas/v3.0.0)
- [Flasgger GitHub](https://github.com/flasgger/flasgger)

---

**❤️ bilan Flasgger va Flask yordamida yaratilgan**

**Oxirgi Yangilanish:** 2025-12-26
