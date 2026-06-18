from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.logging import setup_logging
from app.api.v1.router import api_router
import time


setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.core.database import engine
    from app.models import (  # noqa - import all models for SQLAlchemy registration
        User, Role, UserRole, CloudCredential, Server, ServerTag, ServerMetric,
        Schedule, ScheduleServer, ScheduleOverride, CostRecord, BudgetAlert,
        CostAnomaly, RightsizingRecommendation, AuditLog, BackgroundJob,
        NotificationChannel, NotificationEvent,
    )
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Multi-cloud server operations and cost optimization dashboard",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    response.headers["X-Process-Time"] = str(time.time() - start)
    return response


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


app.include_router(api_router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.APP_VERSION}
