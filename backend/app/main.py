"""
NEXORA Backend — FastAPI Main Application
Created by: Iwa Permana | Trustora Digital
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.core.redis import init_redis
from app.core.logging import setup_logging
from app.api.v1 import router as api_v1_router
from app.api.v1.websockets import router as ws_router
from app.services.orchestrator.engine import AgentOrchestrator
from app.services.telemetry.collector import TelemetryCollector

logger = setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup & shutdown."""
    logger.info("🚀 NEXORA starting up...")

    # Init DB
    await init_db()
    logger.info("✓ Database connected")

    # Init Redis
    await init_redis()
    logger.info("✓ Redis connected")

    # Start agent orchestrator
    orchestrator = AgentOrchestrator()
    await orchestrator.start()
    app.state.orchestrator = orchestrator
    logger.info("✓ Agent orchestrator started")

    # Start telemetry (opt-in only)
    if settings.TELEMETRY_ENABLED:
        telemetry = TelemetryCollector()
        await telemetry.start()
        app.state.telemetry = telemetry
        logger.info("✓ Telemetry collector started (opt-in)")

    logger.info("✅ NEXORA is ready!")
    yield

    # Shutdown
    logger.info("🔻 NEXORA shutting down...")
    await orchestrator.stop()
    if settings.TELEMETRY_ENABLED:
        await app.state.telemetry.stop()
    logger.info("✓ Shutdown complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title="NEXORA API",
        description="Autonomous AI Ecosystem — Created by Iwa Permana, Trustora Digital",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ─── Middleware ───────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    if settings.ENVIRONMENT == "production":
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=settings.TRUSTED_HOSTS,
        )

    # ─── Routers ─────────────────────────────
    app.include_router(api_v1_router, prefix="/api/v1")
    app.include_router(ws_router, prefix="/ws")

    return app


app = create_app()


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "nexora-backend",
        "version": "1.0.0",
        "creator": "Iwa Permana",
        "company": "Trustora Digital",
    }


@app.get("/")
async def root():
    return {
        "name": "NEXORA",
        "tagline": "Autonomous AI Ecosystem",
        "version": "1.0.0",
        "docs": "/api/docs",
    }
