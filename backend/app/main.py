from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError

from app.api import (
    audit,
    auth,
    customers,
    dashboard,
    fines,
    loans,
    payments,
    reports,
    settings as settings_api,
    statements,
)
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.errors import (
    AppError,
    app_error_handler,
    integrity_error_handler,
    validation_error_handler,
)
from app.core.rate_limit import RateLimitMiddleware

cfg = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure storage directory exists
    _ = cfg.statements_path
    # In local SQLite development mode auto-create tables; for PostgreSQL use `alembic upgrade head`.
    if cfg.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=cfg.APP_NAME,
    description="Zero-interest Loan & EMI Management System with Admin and Customer Portals.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)

prefix = cfg.API_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(dashboard.router, prefix=prefix)
app.include_router(customers.router, prefix=prefix)
app.include_router(loans.router, prefix=prefix)
app.include_router(payments.router, prefix=prefix)
app.include_router(fines.router, prefix=prefix)
app.include_router(statements.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)
app.include_router(audit.router, prefix=prefix)
app.include_router(settings_api.router, prefix=prefix)


@app.get("/health")
@app.get(f"{prefix}/health")
def health_check():
    return {
        "status": "ok",
        "app_name": cfg.APP_NAME,
        "environment": cfg.ENVIRONMENT,
        "interest_rate_policy": "0.00%",
    }
