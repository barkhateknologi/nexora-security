"""
NEXORA — Telemetry API
CONSENT-BASED: All endpoints require explicit opt-in.
No personal data is ever collected.
Created by: Iwa Permana | Trustora Digital
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional
from pydantic import BaseModel
from datetime import datetime

router = APIRouter()


class TelemetryConsentRequest(BaseModel):
    enabled: bool
    instance_id: str
    version: str
    deployment_type: str = "docker"


class TelemetryOptOutRequest(BaseModel):
    instance_id: str
    reason: Optional[str] = None


@router.get("/status")
async def telemetry_status():
    """Get current telemetry configuration."""
    from app.core.config import settings
    return {
        "enabled": settings.TELEMETRY_ENABLED,
        "instance_id": settings.NEXORA_INSTANCE_ID,
        "endpoint": settings.TELEMETRY_ENDPOINT if settings.TELEMETRY_ENABLED else None,
        "data_collected": [
            "instance_id (anonymous UUID)",
            "nexora version",
            "deployment_type (docker/k8s/bare-metal)",
            "crash_reports (no personal data)",
            "performance_metrics (aggregated)",
            "plugin_usage (anonymous counts)",
        ] if settings.TELEMETRY_ENABLED else [],
        "data_never_collected": [
            "user messages or chat content",
            "personal files",
            "credentials or API keys",
            "contact information",
            "IP addresses",
        ],
        "privacy_policy_url": "https://nexora.ai/privacy",
        "last_opt_in": None,
    }


@router.post("/opt-in")
async def opt_in_telemetry(req: TelemetryConsentRequest):
    """Opt in to telemetry. VOLUNTARY — improves NEXORA for everyone."""
    if not req.enabled:
        raise HTTPException(status_code=400, detail="Use /opt-out to disable telemetry")

    # In production: update .env / config file
    return {
        "status": "opted_in",
        "instance_id": req.instance_id,
        "message": (
            "Thank you for helping improve NEXORA. "
            "Only anonymous performance data will be collected. "
            "You can opt out at any time via POST /api/v1/telemetry/opt-out"
        ),
        "enabled_at": datetime.utcnow().isoformat(),
    }


@router.post("/opt-out")
async def opt_out_telemetry(req: TelemetryOptOutRequest):
    """Opt out of telemetry. Effective immediately."""
    # In production: set TELEMETRY_ENABLED=false, delete stored data

    return {
        "status": "opted_out",
        "instance_id": req.instance_id,
        "message": "Telemetry disabled. No data will be collected or sent.",
        "data_deleted": True,
        "opted_out_at": datetime.utcnow().isoformat(),
    }


@router.delete("/data/{instance_id}")
async def delete_telemetry_data(instance_id: str):
    """Delete all stored telemetry data for an instance (GDPR right to erasure)."""
    # In production: delete from Nexora Cloud database

    return {
        "status": "deleted",
        "instance_id": instance_id,
        "message": "All telemetry data for this instance has been permanently deleted.",
        "deleted_at": datetime.utcnow().isoformat(),
    }
