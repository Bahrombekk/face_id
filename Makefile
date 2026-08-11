# ── Dev ──────────────────────────────────────────────────────
up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

restart:
	docker compose restart

status:
	docker compose ps

db:
	docker compose exec postgres psql -U ndt_user -d ndt_main

# Admin qo'lda yaratilmaydi: auth servisi ishga tushganda bazada admin bo'lmasa,
# .env dagi ADMIN_USERNAME/ADMIN_PASSWORD dan avtomatik yaratadi
# (services/auth/app/main.py — bootstrap). Login ma'lumotlarini ko'rish uchun:
show-admin:
	@grep -E '^ADMIN_(USERNAME|PASSWORD)=' .env

# ── Production ───────────────────────────────────────────────
setup:
	bash setup.sh

prod-up:
	docker compose -f docker-compose.prod.yml up -d --build

prod-down:
	docker compose -f docker-compose.prod.yml down

prod-logs:
	docker compose -f docker-compose.prod.yml logs -f

prod-status:
	docker compose -f docker-compose.prod.yml ps

prod-restart:
	docker compose -f docker-compose.prod.yml restart

# ── Deploy (serverda) ────────────────────────────────────────
# .env va SSL sertifikatni tekshiradi, kodni pull qiladi, build → health check,
# yiqilsa oldingi commit'ga rollback qiladi.
deploy:
	bash scripts/deploy.sh

# Self-signed sertifikatni qayta yaratish (domen/IP o'zgarsa)
certs:
	cd nginx && bash generate-certs.sh
