# Loan Management System

A secure, zero-interest **Loan & EMI Management System** featuring independent **Admin Dashboard** and **Customer Portal** interfaces.

## Key Capabilities

- **Strictly 0.00% Interest Policy**: Enforced at database (`CHECK (interest_rate = 0)`), API validation, and financial calculation layers.
- **Exact Financial Arithmetic**: Uses Python `Decimal` and PostgreSQL `NUMERIC(14,2)` throughout—never floating point.
- **Weekly & Monthly EMI Schedules**: Auto-generated with final-installment rounding adjustment so scheduled principal always equals the original loan amount.
- **Missed EMI & Carry-Forward Logic**: Overdue/missed installments are never deleted or auto-marked paid. Unpaid dues carry forward separately while continuing the original schedule.
- **FIFO Payment Allocation**: Oldest unpaid installment principal first, then outstanding fixed fines. Supports partial payments, idempotency keys, and immutable reversal counter-entries.
- **Fixed Fine Management**: Applied once per missed installment (`UNIQUE(installment_id)`), never compounds daily, waiver requires a mandatory reason, full audit history maintained.
- **Individual PDF Statements & WhatsApp Sharing**: Unique statement references (`STM-...`), optional WhatsApp Business Cloud API integration, or honest manual download + `wa.me` share tracking.
- **Security & Data Isolation**: bcrypt password hashing, JWT access/refresh tokens, role-based access control, strict backend ownership verification, rate limiting, security headers, and immutable audit logging.

## Project Structure

```
backend/       FastAPI REST API, SQLAlchemy ORM, Alembic migrations, ReportLab PDF, pytest suite
frontend/      React 18 + TypeScript + Tailwind CSS + Recharts SPA
scripts/       PostgreSQL backup scripts (bash & PowerShell)
docker-compose.yml  Full stack (PostgreSQL 16 + FastAPI + Nginx/React)
```

## Quick Start (Docker Compose — Recommended)

```bash
cp .env.example .env
# Edit .env to set strong SECRET_KEY, POSTGRES_PASSWORD, and INITIAL_ADMIN_PASSWORD
docker compose up --build -d
```

- **Web App**: http://localhost:8080
- **API Docs (Swagger)**: http://localhost:8000/docs

## Quick Start (Local Development)

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# For PostgreSQL: run migrations first
alembic upgrade head
# Seed initial admin account and sample demo records
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

> **Note**: If `DATABASE_URL` points to SQLite for quick local testing (`sqlite:///./loan_management_dev.db`), tables are created automatically on startup. Always use PostgreSQL in production.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (Vite proxies `/api` to `http://127.0.0.1:8000`).

## Default Seeded Accounts (Development Only)

Change these passwords immediately after first login:

- **Admin**: username `admin` / password `Admin@ChangeMe123!` (from `INITIAL_ADMIN_PASSWORD`)
- **Sample Customers**: `aarav`, `priya`, `karthik` / password `Customer@123!`

## Running Automated Tests

```bash
cd backend
pytest -v
```

Tests cover:
- 0% interest enforcement & schedule rounding
- Monthly & weekly installment generation
- Missed EMI carry-forward (including the ₹10,000 / ₹2,100 March example)
- Partial payments & FIFO allocation
- Fixed fines, duplicate fine prevention, and waivers
- Idempotent payment prevention & immutable reversal counter-entries
- Strict Customer A vs Customer B data isolation & RBAC
- PDF statement generation, WhatsApp share tracking, CSV/PDF reports

See [USER_GUIDE.md](USER_GUIDE.md) for the complete Admin & Customer usage guide, and [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment and backup guidance.
