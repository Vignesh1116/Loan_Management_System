# Production Deployment Guide

## 1. Environment Hardening

1. Generate a strong secret key:
   ```bash
   openssl rand -hex 32
   ```
2. Set `ENVIRONMENT=production`, `DEBUG=false`, and strong credentials in `.env`.
3. Configure `CORS_ORIGINS` strictly to your HTTPS domain(s).
4. Change the default admin password immediately after first login via **Settings**.

## 2. Database Setup & Migrations

Use PostgreSQL 15/16+ with SSL enabled for remote connections:

```bash
cd backend
alembic upgrade head
python -m app.seed
```

To create future migrations after model changes:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## 3. Reverse Proxy & TLS

Terminate HTTPS in front of Nginx/Docker (e.g., Caddy, Nginx + Certbot, or a cloud load balancer) and enforce HSTS.

## 4. WhatsApp Business Cloud API (Optional)

Set both variables to switch from manual `wa.me` sharing to automated Cloud API dispatch:

```env
WHATSAPP_CLOUD_API_TOKEN=your_meta_permanent_token
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
```

When unconfigured, the app transparently uses the manual PDF download + `wa.me` sharing workflow and does **not** claim delivery confirmation until explicitly confirmed.

## 5. Backups

Run scheduled daily backups:

- Linux/cron: `0 2 * * * /path/to/scripts/backup_db.sh`
- Windows Task Scheduler: `powershell -File scripts/backup_db.ps1`

Also back up the `statements_data` volume (generated PDF statements) if long-term retention is required.

## 6. Monitoring

- Health endpoint: `GET /health` and `GET /api/health`
- Review `/admin/audit-logs` regularly for financial adjustments, fine waivers, and payment reversals.
