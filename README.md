# Aapka Gym — Gym Management PWA

Mobile-first, Hinglish dark-theme gym management web app for an independent gym in India.

## Features
- **Member:** Online Joining (mock payment gateway with HMAC-SHA256 webhook verification), Gate QR Attendance (camera scanner + GPS geofence + streak), daily Workout Plan checklist, Home & Profile (diet plan + payment history).
- **Reception:** Live *Aaj ki Attendance* (auto-refresh, Morning/Evening totals, Trainer pill filter, manual check-in, expired-scan alerts), *Fees Entry* (search, part payments, Cash/UPI, idempotent double-tap protection, reversals with reason, WhatsApp click-to-chat receipt), *Renewal List* (upcoming/lapsed, 1/day reminder limit), walk-in registration.
- **Trainer:** *Apne Members* (assigned members only, **no money data**), weekly attendance strip, weight progress log, Workout Builder, and *Diet Plan* (macro bars, 4 meals, computed kcal vs. trainer target).
- **Owner (`Malik`):** *Roz ki Report* (reconciled Cash + UPI = total, pending dues, Naye member, Renewals, M–S bar chart with calculated trend), *Gayab Members* (7+ days absent, editable WhatsApp outreach queue), CSV import with validation preview, full JSON data export, and Settings (branding, timings, GPS geofence, printable Gate QR, plans/prices, staff, trainer assignment).

## Tech Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, PWA (`vite-plugin-pwa`), `jsqr`
- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, PyJWT, Pydantic Settings
- **Database:** PostgreSQL (`psycopg`)
- **External Integrations (behind interfaces with local mocks):** OTP SMS, Online Payment Gateway, WhatsApp click-to-chat (`wa.me`)

## Local Quick Start
1. **Backend:**
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   alembic upgrade head
   uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev -- --host 127.0.0.1 --port 5173
   ```
3. Open `http://127.0.0.1:5173/`.

## Demo Accounts (`DEMO_MODE=true`)
| Role | Mobile (`+91`) |
|---|---|
| Malik (Owner) | `9800000001` |
| Reception | `9800000002` |
| Trainer | `9800000003` |
| Member | `9800000004` |
| Multi-role (Reception + Trainer) | `9800000005` |

## Tests & Build
```bash
# Backend (32 tests)
backend\.venv\Scripts\python -m pytest backend\tests -v

# Frontend (4 tests + TypeScript/PWA production build)
npm --prefix frontend test
npm --prefix frontend run build
```

## Backup, Restore & Docs
- **Deployment Guide:** [docs/deployment.md](docs/deployment.md)
- **Staff Guide (1-page Hinglish):** [docs/staff-guide-hinglish.md](docs/staff-guide-hinglish.md)
- **Portable Backup / Restore:** `scripts/backup_db.py` & `scripts/restore_db.py`
- **PostgreSQL Backup / Restore (PowerShell):** `scripts/backup_restore_pg.ps1`
