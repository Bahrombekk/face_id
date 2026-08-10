#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════
#  NDT-face — Production Setup Script
#  Usage:  bash setup.sh
# ══════════════════════════════════════════════════════════════
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'

info()    { echo -e "${CYAN}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

echo ""
echo -e "${CYAN}╔══════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║         NDT-face  —  Setup Wizard            ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════════╝${NC}"
echo ""

# ── 1. Check dependencies ─────────────────────────────────────
for cmd in docker openssl; do
    command -v "$cmd" >/dev/null 2>&1 || error "'$cmd' topilmadi. O'rnatib qayta ishga tushiring."
done
docker compose version >/dev/null 2>&1 || error "'docker compose' topilmadi (v2 kerak)."
success "Docker va OpenSSL mavjud"

# ── 2. Read configuration ─────────────────────────────────────
echo ""
info "Sozlamalarni kiriting (Enter — default qiymat):"
echo ""

read -rp "  DB parol        [ndt_pass_prod]: " DB_PASSWORD
DB_PASSWORD=${DB_PASSWORD:-ndt_pass_prod}

read -rp "  JWT secret      [auto-generate]: " JWT_SECRET
if [[ -z "$JWT_SECRET" ]]; then
    JWT_SECRET=$(openssl rand -hex 32)
    info "JWT secret avtomatik yaratildi"
fi

read -rp "  Admin parol     [auto-generate]: " ADMIN_PASSWORD
if [[ -z "$ADMIN_PASSWORD" ]]; then
    ADMIN_PASSWORD=$(openssl rand -base64 18)
    info "Admin parol avtomatik yaratildi"
fi

read -rp "  Domen nomi      [localhost]:      " DOMAIN
DOMAIN=${DOMAIN:-localhost}

read -rp "  Face model      [buffalo_l]:      " FACE_MODEL
FACE_MODEL=${FACE_MODEL:-buffalo_l}

read -rp "  Similarity thr. [0.45]:           " SIM_THRESHOLD
SIM_THRESHOLD=${SIM_THRESHOLD:-0.45}

# ── 3. Write root .env ────────────────────────────────────────
echo ""
info "Root .env fayli yozilmoqda..."

cat > .env <<EOF
DB_USER=ndt_user
DB_PASSWORD=${DB_PASSWORD}
DB_NAME=ndt_main

JWT_SECRET=${JWT_SECRET}

ADMIN_USERNAME=ndt
ADMIN_EMAIL=admin@ndt.com
ADMIN_PASSWORD=${ADMIN_PASSWORD}

DOMAIN=${DOMAIN}

FACE_MODEL=${FACE_MODEL}
SIMILARITY_THRESHOLD=${SIM_THRESHOLD}

ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=30
EOF

success ".env yaratildi"

# ── 4. Write per-service .env files ──────────────────────────
info "Servis .env fayllar yozilmoqda..."

cat > services/auth/.env <<EOF
DATABASE_URL=postgresql+asyncpg://ndt_user:${DB_PASSWORD}@postgres:5432/ndt_main
REDIS_URL=redis://redis:6379/0
JWT_SECRET=${JWT_SECRET}
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=30
PORT=8001
ADMIN_USERNAME=ndt
ADMIN_EMAIL=admin@ndt.com
ADMIN_PASSWORD=${ADMIN_PASSWORD}
EOF

# JWT_SECRET organization va face-core uchun ham SHART — ularning
# config.py'sida default yo'q, o'rnatilmasa servis ishga tushmaydi.
cat > services/organization/.env <<EOF
DATABASE_URL=postgresql+asyncpg://ndt_user:${DB_PASSWORD}@postgres:5432/ndt_main
REDIS_URL=redis://redis:6379/1
PORT=8002
JWT_SECRET=${JWT_SECRET}
EOF

cat > services/face-core/.env <<EOF
DATABASE_URL=postgresql+asyncpg://ndt_user:${DB_PASSWORD}@postgres:5432/ndt_main
REDIS_URL=redis://redis:6379/2
PORT=8003
FACE_MODEL=${FACE_MODEL}
SIMILARITY_THRESHOLD=${SIM_THRESHOLD}
LOG_REDIS_CHANNEL=audit_logs
JWT_SECRET=${JWT_SECRET}
# Cloud liveness uchun ixtiyoriy — bo'sh bo'lsa lokal ONNX modellari ishlatiladi
LUXAND_TOKEN=
EOF

cat > services/gateway/.env <<EOF
REDIS_URL=redis://redis:6379/3
AUTH_SERVICE_URL=http://auth:8001
ORG_SERVICE_URL=http://organization:8002
FACE_CORE_URL=http://face-core:8003
PORT=8000
EOF

success "Servis .env fayllar yaratildi"

# ── 5. SSL certificates ───────────────────────────────────────
echo ""
info "SSL sertifikat tekshirilmoqda..."

mkdir -p nginx/certs

if [[ -f nginx/certs/cert.pem && -f nginx/certs/key.pem ]]; then
    warn "SSL sertifikat allaqachon mavjud — o'tkazib yuborildi"
else
    if [[ "$DOMAIN" == "localhost" || "$DOMAIN" == "127.0.0.1" ]]; then
        info "Lokal self-signed sertifikat yaratilmoqda..."
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout nginx/certs/key.pem \
            -out  nginx/certs/cert.pem \
            -subj "/C=UZ/ST=Tashkent/L=Tashkent/O=NDT/CN=localhost" \
            -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
            || error "openssl sertifikat yarata olmadi (yuqoridagi xatoga qarang)"
        success "Self-signed SSL sertifikat yaratildi (365 kun)"
    else
        warn "Haqiqiy domen uchun Let's Encrypt sertifikat tavsiya qilinadi."
        warn "Quyidagi buyruq bilan olishingiz mumkin:"
        echo ""
        echo "    certbot certonly --standalone -d ${DOMAIN}"
        echo "    cp /etc/letsencrypt/live/${DOMAIN}/fullchain.pem nginx/certs/cert.pem"
        echo "    cp /etc/letsencrypt/live/${DOMAIN}/privkey.pem  nginx/certs/key.pem"
        echo ""
        info "Hozircha self-signed yaratilmoqda..."
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout nginx/certs/key.pem \
            -out  nginx/certs/cert.pem \
            -subj "/C=UZ/ST=Tashkent/L=Tashkent/O=NDT/CN=${DOMAIN}" \
            || error "openssl sertifikat yarata olmadi (yuqoridagi xatoga qarang)"
        success "Self-signed SSL sertifikat yaratildi"
    fi
fi

# ── 6. data/ directory ────────────────────────────────────────
mkdir -p data/photos
success "data/photos papkasi tayyor"

# ── 7. Done ───────────────────────────────────────────────────
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           Setup muvaffaqiyatli!              ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  Ishga tushurish uchun:"
echo -e "  ${CYAN}make prod-up${NC}   — production (nginx: 8443 HTTPS / 6080 HTTP)"
echo -e "  ${CYAN}make up${NC}        — dev mode (barcha servis portlari ochiq)"
echo ""
echo -e "  URL (prod): ${CYAN}https://${DOMAIN}:8443${NC}"
echo -e "  URL (dev):  ${CYAN}https://localhost:6001${NC}"
echo -e "  Self-signed sertifikat — brauzerda \"Advanced → Proceed\" bosing."
echo ""
echo -e "${YELLOW}  ┌─ Admin kirish ma'lumotlari — HOZIR saqlab oling ─┐${NC}"
echo -e "    Login:  ${CYAN}ndt${NC}"
echo -e "    Parol:  ${CYAN}${ADMIN_PASSWORD}${NC}"
echo -e "${YELLOW}  └──────────────────────────────────────────────────┘${NC}"
echo -e "  Bu parol boshqa hech qayerda ko'rsatilmaydi (faqat .env ichida)."
echo -e "  Birinchi kirishdan keyin almashtirishni tavsiya qilamiz."
echo ""
