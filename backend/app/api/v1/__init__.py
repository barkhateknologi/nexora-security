"""
NEXORA — API v1 Router
"""
from fastapi import APIRouter
from app.api.v1.endpoints import (
    agents, workflows, memory, plugins,
    monitoring, auth, cloud, telemetry,
)

router = APIRouter()

router.include_router(auth.router,       prefix="/auth",       tags=["Auth"])
router.include_router(agents.router,     prefix="/agents",     tags=["Agents"])
router.include_router(workflows.router,  prefix="/workflows",  tags=["Workflows"])
router.include_router(memory.router,     prefix="/memory",     tags=["Memory"])
router.include_router(plugins.router,    prefix="/plugins",    tags=["Plugins"])
router.include_router(monitoring.router, prefix="/monitoring", tags=["Monitoring"])
router.include_router(cloud.router,      prefix="/cloud",      tags=["Cloud"])
router.include_router(telemetry.router,  prefix="/telemetry",  tags=["Telemetry"])
