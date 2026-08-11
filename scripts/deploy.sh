#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════
#  Server-side deploy: preflight → pull → build → health → rollback
#
#  Serverda repo ichidan:
#      bash scripts/deploy.sh
#
#  Ixtiyoriy env:
#      DEPLOY_DIR  — repo yo'li (default: shu script'ning repo root'i)
#      BRANCH      — deploy qilinadigan branch (default: hozirgi branch)
#      EXTRA_SANS  — sertifikat SAN'lari (default: domen + server IP'lari)
# ══════════════════════════════════════════════════════════════
set -euo pipefail

DEPLOY_DIR="${DEPLOY_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
COMPOSE_FILE="docker-compose.prod.yml"
HEALTH_URL="http://localhost:6080"   # docker-compose.prod.yml dagi nginx HTTP porti
HEALTH_RETRIES=5
HEALTH_INTERVAL=10

cd "$DEPLOY_DIR"

fail() { echo "[FAIL] $*" >&2; exit 1; }
info() { echo "[INFO] $*"; }

# .env dan bitta kalitning qiymatini o'qish.
# Windows'da tahrirlangan .env CRLF bilan kelishi mumkin — \r olib tashlanadi,
# aks holda parol/secret oxirida ko'rinmas belgi qoladi.
env_value() {
    local raw
    raw=$(grep -E "^${1}=" .env 2>/dev/null | tail -1 | cut -d= -f2-) || true
    raw="${raw%$'\r'}"
    raw="$(printf '%s' "$raw" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')"
    raw="${raw#\"}"; raw="${raw%\"}"
    raw="${raw#\'}"; raw="${raw%\'}"
    printf '%s' "$raw"
}

# Detached HEAD'da (avvalgi rollback qoldirgan bo'lishi mumkin) branch nomini
# aniqlab bo'lmaydi — bunda main'ga qaytamiz.
CURRENT_REF=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "")
if [[ -z "${BRANCH:-}" ]]; then
    if [[ -n "$CURRENT_REF" && "$CURRENT_REF" != "HEAD" ]]; then
        BRANCH="$CURRENT_REF"
    else
        BRANCH="main"
    fi
fi

# ── [1/5] Preflight: .env ─────────────────────────────────────
# .env git'da yo'q (gitignore) — serverda qo'lda joylanadi. Bo'lmasa postgres
# bo'sh parol bilan ko'tariladi va servislar JWT_SECRET'siz yiqiladi, shuning
# uchun build'dan OLDIN tekshiramiz.
[[ -f .env ]] || fail ".env topilmadi (${DEPLOY_DIR}/.env).
       Namunadan nusxa olib to'ldiring:
           cp .env.example .env && nano .env"

MISSING=()
for key in DB_USER DB_PASSWORD DB_NAME JWT_SECRET ADMIN_PASSWORD; do
    [[ -n "$(env_value "$key")" ]] || MISSING+=("$key")
done
if (( ${#MISSING[@]} > 0 )); then
    fail ".env da quyidagi kalitlar bo'sh yoki yo'q: ${MISSING[*]}"
fi

if grep -q "CHANGE_ME" .env; then
    fail ".env da hali CHANGE_ME qiymatlari qolgan — ularni to'ldiring."
fi

JWT_SECRET_VALUE=$(env_value JWT_SECRET)
if (( ${#JWT_SECRET_VALUE} < 32 )); then
    fail "JWT_SECRET kamida 32 belgi bo'lishi kerak (hozir ${#JWT_SECRET_VALUE}).
       Yangi secret: openssl rand -hex 32"
fi

DOMAIN_VALUE=$(env_value DOMAIN)
info "Preflight OK (.env to'liq)"

# ── [2/5] Preflight: SSL sertifikat ──────────────────────────
# nginx.conf sertifikatni majburiy talab qiladi, fayllar esa git'da yo'q —
# bo'lmasa nginx crash-loop'ga tushadi va health check yiqiladi.
if [[ -f nginx/certs/cert.pem && -f nginx/certs/key.pem ]]; then
    info "SSL sertifikat mavjud"
else
    info "SSL sertifikat topilmadi — self-signed yaratilmoqda..."
    if [[ -z "${EXTRA_SANS:-}" ]]; then
        SANS=""
        if [[ -n "$DOMAIN_VALUE" && "$DOMAIN_VALUE" != "localhost" ]]; then
            SANS="DNS:${DOMAIN_VALUE}"
        fi
        # Kamera (getUserMedia) faqat HTTPS'da ishlaydi, shuning uchun IP orqali
        # kirishda ham sertifikat o'sha IP'ni qamrashi kerak.
        for ip in $(curl -s --max-time 5 ifconfig.me 2>/dev/null || true) \
                  $(hostname -I 2>/dev/null || true); do
            [[ "$ip" =~ ^[0-9]+(\.[0-9]+){3}$ ]] || continue
            [[ ",${SANS}," == *",IP:${ip},"* ]] && continue
            SANS="${SANS:+${SANS},}IP:${ip}"
        done
        EXTRA_SANS="$SANS"
    fi
    # generate-certs.sh nisbiy yo'lga yozadi — nginx/ ichidan chaqirilishi shart.
    ( cd nginx && DOMAIN="${DOMAIN_VALUE:-localhost}" EXTRA_SANS="$EXTRA_SANS" \
        bash generate-certs.sh ) \
        || fail "Sertifikat yaratilmadi — yuqoridagi openssl xatosiga qarang."
    # openssl "muvaffaqiyatli" tugab, fayl yozilmagan holat ham bo'ladi —
    # bunda nginx crash-loop'ga tushardi, shuning uchun aniq tekshiramiz.
    [[ -f nginx/certs/cert.pem && -f nginx/certs/key.pem ]] \
        || fail "Sertifikat fayllari topilmadi: nginx/certs/{cert,key}.pem"
fi

# ── [3/5] Kodni yangilash ────────────────────────────────────
# PREVIOUS_SHA pull'dan OLDIN olinadi — rollback aynan shunga tayanadi.
PREVIOUS_SHA=$(git rev-parse HEAD)
info "Hozirgi commit: ${PREVIOUS_SHA} — origin/${BRANCH} dan yangilanmoqda..."

git fetch origin "$BRANCH"

if [[ "$CURRENT_REF" != "$BRANCH" ]]; then
    # Boshqa branch yoki detached HEAD (avvalgi rollback qoldirgan) — kerakli
    # branch'ga o'tamiz va uni origin holatiga tenglashtiramiz.
    info "Branch almashtirilmoqda: ${CURRENT_REF:-detached} → ${BRANCH}"
    git checkout -B "$BRANCH" "origin/${BRANCH}"
else
    git merge --ff-only "origin/${BRANCH}" \
        || fail "fast-forward bo'lmadi — serverdagi repo origin/${BRANCH} dan ajralgan.
       Qo'lda hal qiling: git -C ${DEPLOY_DIR} status"
fi

NEW_SHA=$(git rev-parse HEAD)
if [[ "$NEW_SHA" == "$PREVIOUS_SHA" ]]; then
    info "Kod o'zgarmadi — mavjud commit qayta build qilinadi"
else
    info "Yangi commit: ${NEW_SHA}"
fi

# ── [4/5] Build va restart ───────────────────────────────────
docker compose -f "$COMPOSE_FILE" build
docker compose -f "$COMPOSE_FILE" up -d --remove-orphans

# ── [5/5] Health check ───────────────────────────────────────
# 2xx yoki 3xx = muvaffaqiyat (nginx HTTP→HTTPS uchun 301 qaytaradi).
HEALTHY=false
for i in $(seq 1 "$HEALTH_RETRIES"); do
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$HEALTH_URL" 2>/dev/null || echo "000")
    if [[ "$HTTP_CODE" =~ ^[23] ]]; then
        echo "[OK] Health check o'tdi (HTTP ${HTTP_CODE}), urinish ${i}"
        HEALTHY=true
        break
    fi
    echo "[WARN] Urinish ${i}/${HEALTH_RETRIES}: HTTP ${HTTP_CODE} — ${HEALTH_INTERVAL}s kutilmoqda..."
    sleep "$HEALTH_INTERVAL"
done

if [[ "$HEALTHY" != "true" ]]; then
    echo "───────── Konteyner holati ─────────"
    docker compose -f "$COMPOSE_FILE" ps || true
    echo "───────── Oxirgi loglar ────────────"
    docker compose -f "$COMPOSE_FILE" logs --tail 40 nginx gateway auth face-core || true
    echo "────────────────────────────────────"

    if [[ "$NEW_SHA" == "$PREVIOUS_SHA" ]]; then
        fail "Health check yiqildi. Kod o'zgarmagani uchun rollback qilinmaydi —
       yuqoridagi loglarga qarang."
    fi

    echo "[FAIL] Health check yiqildi. ${PREVIOUS_SHA} ga qaytarilmoqda..."
    git reset --hard "$PREVIOUS_SHA"
    docker compose -f "$COMPOSE_FILE" build
    docker compose -f "$COMPOSE_FILE" up -d --remove-orphans
    fail "Rollback bajarildi (${PREVIOUS_SHA}). Deploy MUVAFFAQIYATSIZ."
fi

docker image prune -f --filter "until=24h" 2>/dev/null || true

echo ""
echo "[OK] Deploy tugadi — https://${DOMAIN_VALUE:-localhost}:8443"
echo "     Admin login: $(env_value ADMIN_USERNAME) (parol .env dagi ADMIN_PASSWORD)"
