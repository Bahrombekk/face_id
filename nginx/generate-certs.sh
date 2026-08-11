#!/bin/bash
# Generate self-signed SSL certificate for development/testing
# Nisbiy yo'lga yozadi — nginx/ papkasi ICHIDAN chaqiring:
#     cd nginx && bash generate-certs.sh
set -euo pipefail

mkdir -p certs

# SAN'ga o'zingizning LAN/VPN IP'laringizni qo'shish uchun EXTRA_SANS
# o'zgaruvchisidan foydalaning — brauzer sertifikatni shu manzillar uchun
# ham qabul qiladi (self-signed ogohlantirish baribir bir marta chiqadi).
#
#   EXTRA_SANS="IP:192.168.1.50,IP:10.8.0.3" bash generate-certs.sh
#
SANS="DNS:localhost,IP:127.0.0.1${EXTRA_SANS:+,${EXTRA_SANS}}"

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout certs/key.pem \
  -out certs/cert.pem \
  -subj "/C=UZ/ST=Tashkent/L=Tashkent/O=NDT/CN=${DOMAIN:-localhost}" \
  -addext "subjectAltName=${SANS}"

echo "Sertifikat yaratildi: nginx/certs/cert.pem va nginx/certs/key.pem"
echo "SAN: ${SANS}"
