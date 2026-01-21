# Swagger Hujjatlari - Tezkor Boshlash Qo'llanmasi

## Swagger UI ga Kirish

Yuz Tanish API ishga tushgandan so'ng, interaktiv Swagger hujjatlariga kirishingiz mumkin:

**URL:** `http://localhost:8000/api/docs`

## Swagger UI Nima?

Swagger UI interaktiv interfeys taqdim etadi, bu yerda siz:
- ✅ Barcha mavjud API endpointlarini ko'rishingiz mumkin
- ✅ Batafsil so'rov/javob sxemalarini ko'ring
- ✅ Endpointlarni to'g'ridan-to'g'ri brauzeringizdan sinab ko'ring
- ✅ Misol so'rovlar va javoblarni ko'ring
- ✅ Xato kodlari va javoblarni tushunasiz

## Tezkor Navigatsiya

### Swagger UI Bo'limlari

Hujjatlar 6 asosiy toifaga bo'lingan:

1. **Salomatlik va Holat** - Tizim salomatligi tekshiruvlari va rejim boshqaruvi
2. **Yuzni Ro'yxatdan O'tkazish** - Ma'lumotlar bazasiga yangi yuzlarni ro'yxatdan o'tkazish
3. **Yuzni Tanish** - Yuzlarni aniqlash va tekshirish
4. **Yuzni Tahlil Qilish** - Emotsiyalarni aniqlash va yuzlarni solishtirish
5. **Foydalanuvchilarni Boshqarish** - Ro'yxatdan o'tgan foydalanuvchilarni boshqarish
6. **Ma'lumotlar Bazasi Operatsiyalari** - Ma'lumotlar bazasini tozalash va boshqarish

### Endpointlarni Qanday Sinash

1. **Endpointga bosing** uni kengaytirish uchun
2. **"Try it out" tugmasini bosing**
3. **Parametrlarni to'ldiring** (so'rov tanasi, yo'l parametrlari va boshqalar)
4. **"Execute" ni bosing** so'rovni yuborish uchun
5. **Javobni ko'ring** quyida

### Misol: Yuzni Ro'yxatdan O'tkazishni Sinash

1. `http://localhost:8000/api/docs` ga o'ting
2. **Yuzni Ro'yxatdan O'tkazish** bo'limini toping
3. **POST /api/enroll/single** ga bosing
4. **"Try it out"** ni bosing
5. JSON so'rov tanasini kiriting:
```json
{
  "user_id": "test_user",
  "image": "data:image/jpeg;base64,BU_YERDA_BASE64_RASM"
}
```
6. **"Execute"** ni bosing
7. Javobni ko'ring

## Integratsiya Qilingan Hujjatlarning Xususiyatlari

### 📋 To'liq Endpoint Qamrovi

Barcha 16 endpoint to'liq hujjatlashtirilgan:
- `/api/health` - Salomatlikni tekshirish
- `/api/mode` - Ish rejimini olish/o'rnatish
- `/api/enroll/single` - Bitta yuzni ro'yxatdan o'tkazish
- `/api/enroll/from-json` - JSON dan ommaviy ro'yxatga olish
- `/api/enroll/from-folder` - Papkadan ommaviy ro'yxatga olish
- `/api/recognize` - Yuzni tanish
- `/api/check-face` - Yuz mavjudligini tekshirish
- `/api/analyze-emotion` - Emotsiyalarni tahlil qilish
- `/api/compare-faces` - Yuzlarni solishtirish
- `/api/users` - Foydalanuvchilarni ko'rish
- `/api/users/<user_id>` - Foydalanuvchini o'chirish
- `/api/stats` - Ma'lumotlar bazasi statistikasi
- `/api/clear-datasets` - Ma'lumotlar to'plamlarini tozalash
- `/api/clear-database` - Ma'lumotlar bazasini tozalash

### 📝 Batafsil Tavsiflar

Har bir endpoint quyidagilarni o'z ichiga oladi:
- **Qisqacha** - Bir qatorli tavsif
- **Tavsif** - Foydalanish holatlari bilan batafsil tushuntirish
- **Parametrlar** - Majburiy va ixtiyoriy parametrlar
- **So'rov Sxemasi** - Kutilayotgan so'rov formati
- **Javob Kodlari** - Barcha mumkin bo'lgan HTTP holat kodlari
- **Javob Sxemasi** - Kutilayotgan javob formati
- **Misollar** - Namunali so'rovlar va javoblar

### 🏷️ Toifa Bo'yicha Tashkil Etilgan

Endpointlar mantiqiy toifalarga guruhlangan:
- Salomatlik va Holat
- Yuzni Ro'yxatdan O'tkazish
- Yuzni Tanish
- Yuzni Tahlil Qilish
- Foydalanuvchilarni Boshqarish
- Ma'lumotlar Bazasi Operatsiyalari

### 🔍 Interaktiv Sinov

Kod yozmasdan endpointlarni sinab ko'ring:
- O'rnatilgan so'rov quruvchisi
- Avtomatik JSON formatlash
- Real vaqtda javob ko'rinishi
- HTTP holat kodi ko'rsatkichlari

## API Ma'lumotlari

Swagger hujjatlari quyidagilarni ko'rsatadi:
- **API Nomi:** Yuz Tanish API
- **Versiya:** 1.0.0
- **Asosiy URL:** http://localhost:8000
- **Protokol:** HTTP (ishlab chiqarishda HTTPS dan foydalaning)

## Swagger UI dan Foydalanish Bo'yicha Maslahatlar

### 1. Autentifikatsiya (qo'shilgan bo'lsa)
Agar API ga autentifikatsiya qo'shsangiz, **Authorize** tugmasini bosish orqali Swagger da sozlashingiz mumkin.

### 2. Base64 Rasm Kodlash
Rasm talab qiladigan endpointlar uchun:
- Onlayn base64 kodlovchilardan foydalaning yoki
- Buyruq qatori: `base64 -i image.jpg` (Mac/Linux)
- Data URI prefiksini qo'shing: `data:image/jpeg;base64,` (ixtiyoriy)

### 3. Turli Stsenariylarni Sinash

**Muvaffaqiyat Holati:**
```json
{
  "user_id": "john_doe",
  "image": "data:image/jpeg;base64,/9j/..."
}
```

**Xato Holati (parametr etishmayapti):**
```json
{
  "user_id": "john_doe"
}
```
Javob: `{"error": "user_id_and_image_required"}`

### 4. Javob Kodlarini Tushunish

- **200** ✅ Muvaffaqiyat
- **400** ⚠️ Noto'g'ri So'rov (parametrlaringizni tekshiring)
- **409** ⚠️ Konflikt (masalan, yuz allaqachon mavjud)
- **500** ❌ Server Xatosi (jurnallarni tekshiring)

## Swagger UI da Umumiy Ish Jarayonlari

### Ish Jarayoni 1: Salomatlikni Tekshirish
1. **GET /api/health** ni kengaytiring
2. **"Try it out"** ni bosing
3. **"Execute"** ni bosing
4. Tizim holatini ko'ring

### Ish Jarayoni 2: Ro'yxatdan O'tkazish va Tanish
1. **Ro'yxatdan o'tkazish:** **POST /api/enroll/single** dan foydalaning
2. **Tekshirish:** Ro'yxatdan o'tgan foydalanuvchilarni ko'rish uchun **GET /api/users** dan foydalaning
3. **Tanish:** Xuddi shu/boshqa rasm bilan **POST /api/recognize** dan foydalaning

### Ish Jarayoni 3: Emotsiyalarni Tahlil Qilish
1. **POST /api/analyze-emotion** ni kengaytiring
2. Yuz bilan base64 kodlangan rasmni taqdim eting
3. Emotsiya ballarini va asosiy emotsiyani ko'ring

### Ish Jarayoni 4: Yuzlarni Solishtirish
1. **POST /api/compare-faces** ni kengaytiring
2. Ikkita base64 kodlangan yuz rasmini taqdim eting
3. O'xshashlik ball va moslik natijasini ko'ring

## Ilg'or Xususiyatlar

### API Spetsifikatsiyasini Yuklab Olish

OpenAPI spetsifikatsiyasini oling:
- **JSON Format:** `http://localhost:8000/apispec.json`
- Buni mijoz SDK larini yaratish yoki boshqa vositalarga import qilish uchun foydalaning

### Sxema Ta'riflari

Sxema modellarini ko'rish uchun bosing:
- Xususiyat nomlari
- Ma'lumotlar turlari
- Majburiy maydonlar
- Misol qiymatlari
- Tavsiflar

### Javob Namunalari

Har bir endpoint quyidagilar uchun namunali javoblarni ko'rsatadi:
- Muvaffaqiyat holatlari (200)
- Xato holatlari (400, 409, 500)
- Turli stsenariylar

## Muammolarni Bartaraf Etish

### Swagger UI Yuklanmayapti
1. Server ishlab turganligiga ishonch hosil qiling: `python3 run_api.py`
2. URL ni tekshiring: `http://localhost:8000/api/docs`
3. Konsolda xatolar borligini tekshiring
4. Flasgger o'rnatilganligini tekshiring: `pip list | grep flasgger`

### Endpointlar Ko'rinmayapti
1. Serverni qayta ishga tushiring
2. Brauzer keshini tozalang
3. Terminalda ishga tushirish xatolarini tekshiring

### Sinov So'rovlari Muvaffaqiyatsiz
1. So'rov formati sxemaga mos kelishini tekshiring
2. Base64 kodlash to'g'riligini tekshiring
3. Batafsil xatolar uchun server jurnallarini tekshiring
4. Majburiy maydonlar taqdim etilganligiga ishonch hosil qiling

## Boshqa Vositalar Bilan Integratsiya

### Postman
1. Spetsifikatsiyani yuklab oling: `http://localhost:8000/apispec.json`
2. Postman ga import qiling: **Import** → **Link** → URL ni joylashtiring
3. Avtomatlashtirilgan sinov uchun Postman to'plamlaridan foydalaning

### Kod Generatsiyasi
Mijoz kutubxonalarini yaratish uchun OpenAPI generatorlaridan foydalaning:
```bash
# OpenAPI Generator ni o'rnating
npm install @openapitools/openapi-generator-cli -g

# Python mijozini yarating
openapi-generator-cli generate \
  -i http://localhost:8000/apispec.json \
  -g python \
  -o ./python-client
```

### cURL Misollari
So'rovlarni bajarilgandan keyin cURL buyruqlarini to'g'ridan-to'g'ri Swagger UI dan nusxalang.

## Eng Yaxshi Amaliyotlar

1. **Oddiy Boshlang** - Birinchi navbatda `/api/health` ni sinab ko'ring
2. **Tavsiflarni O'qing** - Har bir endpoint nima qilishini tushunib oling
3. **Misollarni Tekshiring** - Taqdim etilgan misollardan shablon sifatida foydalaning
4. **Javoblarni Tasdiqlang** - Haqiqiy javoblarni sxemalar bilan solishtiring
5. **Try It Out dan Foydalaning** - Interaktiv sinov kod yozishdan tezroq

## Qo'shimcha Resurslar

- **To'liq API Hujjatlari:** `API_HUJJATLARI_UZ.md` ga qarang
- **OpenAPI Spetsifikatsiyasi:** `http://localhost:8000/apispec.json`
- **Manba Kodi:** `faceid/faceid_api.py`

---

**Eslatma:** Swagger UI API uchun interaktiv o'yin maydoni hisoblanadi. Barcha mavjud endpointlarni o'rganish, sinash va tushunish uchun undan foydalaning!

**Oxirgi Yangilanish:** 2025-12-26
