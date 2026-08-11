# NDT Face Platform

Yuz tanish va liveness tekshiruv tizimi. Multi-tenant arxitektura, real-time WebSocket stream, 1:1 va 1:N solishtirish.

## Tezkor ishga tushirish

### Talablar
- Docker + Docker Compose v2
- OpenSSL (SSL sertifikat uchun)

### 1. Klonlash
```bash
git clone https://github.com/YOUR_USERNAME/ndt-face.git
cd ndt-face
```

### 2. Setup (birinchi marta)
```bash
bash setup.sh
```
Script avtomatik:
- Parol va JWT secret so'raydi
- Barcha servis `.env` fayllarini yaratadi
- Self-signed SSL sertifikat yaratadi

### 3. Ishga tushirish

**Production (faqat nginx tashqariga ochiq):**
```bash
make prod-up
```
→ `https://YOUR_DOMAIN:8443` — asosiy manzil  
→ `http://YOUR_DOMAIN:6080` — HTTP (HTTPS'ga redirect)

> Serverda esa `make prod-up` o'rniga `bash scripts/deploy.sh` ishlating —
> u `.env` va sertifikatni tekshirib, health check va rollback bilan qo'yadi
> (pastdagi "Serverga qo'yish" bo'limiga qarang).
>
> Nega standart 80/443 emas: serverda host nginx/panel bu portlarni egallagan.
> Kamera (`getUserMedia`) faqat secure context'da ishlaydi, shuning uchun
> HTTPS majburiy — port raqami esa muhim emas. Self-signed sertifikatda brauzer
> ogohlantiradi: **Advanced → Proceed**.
>
> Portlar band bo'lsa `docker-compose.prod.yml` dagi `nginx.ports` ni
> o'zgartiring (**6000 ni ishlatmang** — Chrome/Firefox uni bloklaydi,
> `ERR_UNSAFE_PORT`). O'zgartirsangiz `scripts/deploy.sh` dagi `HEALTH_URL` ni
> ham moslang.
>
> Sertifikatni qo'lda qayta yaratish (domen/IP o'zgarsa): `make certs`, yoki
> `cd nginx && EXTRA_SANS="IP:<server-ip>" bash generate-certs.sh` — script
> nisbiy yo'lga yozgani uchun `nginx/` ichidan chaqirilishi shart.

**Dev mode (har bir servis porti to'g'ridan-to'g'ri ochiq):**
```bash
make up
```
→ `https://localhost:6001` — nginx (to'liq sayt, prod'ga o'xshash)  
→ `http://localhost:6009` — nginx HTTP  
→ `http://localhost:6002` — Frontend  
→ `http://localhost:6003` — Gateway API  
→ `6004` auth · `6005` organization · `6006` face-core · `6007` postgres · `6008` redis

### 4. Admin

Admin **avtomatik yaratiladi**: auth servisi ishga tushganda bazada birorta admin
bo'lmasa, `.env` dagi `ADMIN_USERNAME` / `ADMIN_PASSWORD` bilan yaratadi.
Login ma'lumotlarini ko'rish:
```bash
make show-admin
```

---

---

## Serverga qo'yish (VPS)

`.env` va SSL sertifikat git'da **yo'q** — ular serverda yaratiladi. Ikkalasini
`scripts/deploy.sh` o'zi tekshiradi: `.env` bo'lmasa aniq xato beradi,
sertifikat bo'lmasa server IP'lari bilan self-signed yaratadi.

### Birinchi marta

```bash
# 1. Docker + repo + interaktiv setup (secret'lar, sertifikat) — root'da
sudo bash scripts/server-setup.sh

# 2. Birinchi deploy
cd /var/www/face-ndt && bash scripts/deploy.sh
```

`.env`ni o'zingiz tayyorlagan bo'lsangiz `setup.sh`ni **ishlatmang** — u `.env`ni
qayta yozadi. Bunda shunchaki:

```bash
git clone https://github.com/Bahrombekk/face_id.git /var/www/face-ndt
cd /var/www/face-ndt
cp .env.example .env && nano .env    # DB_PASSWORD, JWT_SECRET, ADMIN_PASSWORD, DOMAIN
bash scripts/deploy.sh               # sertifikatni o'zi yaratadi
```

`.env` da to'ldirilishi shart bo'lgan kalitlar: `DB_PASSWORD`, `JWT_SECRET`
(≥32 belgi — `openssl rand -hex 32`), `ADMIN_PASSWORD`. `COOKIE_DOMAIN`ni
**bo'sh** qoldiring — IP orqali kirishda ham login ishlashi uchun shu kerak.

Prod'da faqat **root `.env`** o'qiladi (`docker-compose.prod.yml` env'ni inline
beradi). `services/*/.env` fayllari faqat dev mode uchun.

### CI/CD (GitHub Actions)

`main`ga push → test → SSH orqali serverda `scripts/deploy.sh`. Boshqa
branch'ni deploy qilish: **Actions → CI/CD Pipeline → Run workflow**.

Kerakli secret'lar (Settings → Secrets and variables → Actions):
`HOST`, `USERNAME`, `PASSWORD`, `PORT`.

Health check yiqilsa deploy oxirgi loglarni chiqarib, oldingi commit'ga
rollback qiladi.

### Birinchi build haqida

face-core image'i og'ir (TensorFlow/deepface + ONNX modellari, FLIP encoder
Google Drive'dan). ~10 GB bo'sh disk va 6 GB+ RAM kerak, build 20–40 daqiqa.
Drive kvotasi tugagan bo'lsa build FLIP modelida to'xtaydi — bu yagona tashqi
bog'liqlik.

`6080` va `8443` portlari bo'sh bo'lishi kerak (host nginx/panel egallamagan).

---

## Arxitektura

```
nginx (HTTP → HTTPS)
    ├── /api/*   → gateway:8000
    │               ├── auth:8001
    │               ├── organization:8002
    │               └── face-core:8003
    └── /*       → frontend:3000

postgres (pgvector)   redis
```

## Asosiy API

| Endpoint | Tavsif |
|----------|--------|
| `WS /api/liveness/ws?api_key=...&person_id=...` | Real-time liveness + identifikatsiya |
| `POST /api/compare` | 1:1 yuz solishtirish |
| `POST /api/identify` | 1:N yuz identifikatsiya |
| `GET /api/docs` | Swagger UI |

## Buyruqlar

```bash
make setup        # Qayta sozlash
make prod-up      # Production ishga tushirish
make prod-down    # To'xtatish
make prod-logs    # Loglar
make prod-status  # Konteyner holati
make up           # Dev mode
make down         # Dev to'xtatish
make logs         # Dev loglar
make status       # Dev konteyner holati
make db           # Postgres psql konsoli
make show-admin   # Admin login ma'lumotlari
make deploy       # Serverda: preflight + pull + build + health + rollback
make certs        # Self-signed sertifikatni qayta yaratish
```
