# Deployment Guide — Aapka Gym

> Do **not** deploy or enable any paid third-party service without confirming provider choices and pricing first.

## 1. Pre-Deployment Decisions (Confirm Before Going Live)
1. **Online Payment Gateway:** Razorpay / Cashfree / PhonePe PG (requires business KYC + webhook signing secret).
2. **SMS OTP Provider (India):** MSG91 / 2Factor / Kaleyra (requires **TRAI DLT registration**: Entity ID, Sender ID/Header, and approved OTP Template ID).
3. **WhatsApp:** Version 1 uses free `wa.me` click-to-chat tap-through queues. Automated/bulk sending later requires the official **WhatsApp Business Platform** (Meta Cloud API or approved BSP + template approval + member opt-in).
4. **Hosting & Managed PostgreSQL:** Single India-region VPS (Docker + Caddy/Nginx HTTPS) or managed PaaS (Render / Railway / Fly.io).

## 2. Production Environment Variables (`backend/.env`)
```env
APP_ENV=production
DEMO_MODE=false
SECRET_KEY=<generate 32+ random bytes, e.g. openssl rand -hex 32>
PAYMENT_PROVIDER=<razorpay|cashfree|phonepe once integrated>
PAYMENT_WEBHOOK_SECRET=<provider webhook secret>
DATABASE_URL=postgresql+psycopg://<user>:<pass>@<host>:5432/aapka_gym
ALLOWED_ORIGINS=https://app.yourgym.in
COOKIE_SECURE=true
OTP_EXPIRY_MINUTES=5
OTP_MAX_ATTEMPTS=5
OTP_RESEND_COOLDOWN_SECONDS=30
```
The backend refuses to start in `APP_ENV=production` if `SECRET_KEY`, `PAYMENT_WEBHOOK_SECRET`, or `COOKIE_SECURE=true` are missing or left at dev defaults.

## 3. HTTPS Is Required
Mobile camera QR scanning (`getUserMedia`), GPS geofencing (`navigator.geolocation`), and PWA **"Add to Home Screen"** require **HTTPS** in production. Terminate TLS at Nginx, Caddy, Cloudflare, or your platform load balancer.

## 4. Database Setup & Migrations
```bash
cd backend
alembic upgrade head
```
Do **not** run `seed_demo_data` in production (`DEMO_MODE=false`). On first startup, `ensure_base_gym_and_roles` creates the base Gym record, 4 roles, default plans, and exercise catalog. Update Gym Name, GPS coordinates, and initial Owner phone via DB/admin seed before opening to members.

## 5. Build & Serve Frontend PWA
```bash
cd frontend
npm ci
npm run build
```
Serve `frontend/dist/` over HTTPS with SPA fallback (`try_files $uri /index.html;`) and proxy `/api/*` + `/health` to the FastAPI backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2`).

## 6. Daily Backups & Restore Drill
- **Native PostgreSQL (recommended):**
  - Backup: `.\scripts\backup_restore_pg.ps1 -Mode backup -DatabaseUri $env:DATABASE_URI`
  - Restore: `.\scripts\backup_restore_pg.ps1 -Mode restore -DatabaseUri $env:DATABASE_URI -BackupFile backups\aapka_gym_YYYYMMDD_HHMMSS.dump`
- **Portable checksummed archive (Python):**
  - Backup: `python scripts/backup_db.py --database-url <url> --out-dir backups`
  - Restore: `python scripts/restore_db.py --backup backups/<file>.json.gz --database-url <target_url>`
- Copy encrypted backups off-server daily (object storage / Drive) and run a test restore monthly on a staging DB.

## 7. Security Checklist Before Opening Trial
- [ ] `DEMO_MODE=false` and `APP_ENV=production` confirmed (`demo_otp_hint` absent, `/api/v1/mock-gateway/simulate` returns `404`).
- [ ] Owner rotates the Gate QR in **Settings → Gate QR** and prints/laminates the fresh poster.
- [ ] Gym GPS coordinates + radius (`checkin_radius_m`) tested at the actual gym gate on both Android and iPhone.
- [ ] Daily backup scheduled and one restore verified.
- [ ] All backend security tests green (`pytest backend/tests -v`).
