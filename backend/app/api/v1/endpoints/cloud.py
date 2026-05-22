"""NEXORA — Cloud Platform API"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional
from pydantic import BaseModel, EmailStr
from datetime import datetime
import uuid

router = APIRouter()


class CloudConnectRequest(BaseModel):
    email: EmailStr
    telegram: Optional[str] = None
    whatsapp: Optional[str] = None
    organization: str
    team: Optional[str] = None
    consent_telemetry: bool
    consent_privacy_policy: bool


class CloudSyncRequest(BaseModel):
    data_types: list = ["workflows", "plugins", "settings"]


@router.post("/connect")
async def connect_to_cloud(req: CloudConnectRequest):
    """Connect this NEXORA instance to Nexora Cloud."""
    if not req.consent_privacy_policy or not req.consent_telemetry:
        raise HTTPException(
            status_code=400,
            detail="Privacy policy and telemetry consent are required for cloud connection",
        )

    instance_id = str(uuid.uuid4())
    cloud_token = f"nxt_{uuid.uuid4().hex}"

    # In production: register with Nexora Cloud API
    return {
        "status": "connected",
        "instance_id": instance_id,
        "cloud_token": cloud_token,
        "message": "Instance successfully connected to Nexora Cloud",
        "features_unlocked": [
            "cloud_sync", "ai_marketplace", "team_collaboration",
            "monitoring_dashboard", "backup_recovery"
        ],
        "connected_at": datetime.utcnow().isoformat(),
    }


@router.post("/disconnect")
async def disconnect_from_cloud():
    """Disconnect instance from Nexora Cloud."""
    return {
        "status": "disconnected",
        "message": "Instance disconnected. Running in offline mode.",
        "data_retained": True,
    }


@router.get("/status")
async def cloud_status():
    """Get cloud connection status."""
    from app.core.config import settings
    return {
        "connected": settings.NEXORA_CLOUD_ENABLED,
        "instance_id": settings.NEXORA_INSTANCE_ID,
        "cloud_url": settings.NEXORA_CLOUD_URL,
    }


@router.post("/sync")
async def sync_to_cloud(req: CloudSyncRequest):
    """Sync data to Nexora Cloud."""
    from app.core.config import settings
    if not settings.NEXORA_CLOUD_ENABLED:
        raise HTTPException(status_code=400, detail="Cloud not connected")

    synced = {dt: {"status": "synced", "count": 0} for dt in req.data_types}
    return {
        "status": "synced",
        "synced_at": datetime.utcnow().isoformat(),
        "data_types": synced,
    }


@router.get("/marketplace/workflows")
async def cloud_workflow_marketplace():
    """Get workflows from Nexora Cloud marketplace."""
    return {
        "workflows": [
            {"id": "cloud-wf-001", "name": "Instagram Auto-Growth", "author": "Trustora Digital", "downloads": 1240, "rating": 4.8},
            {"id": "cloud-wf-002", "name": "SEO Weekly Report",     "author": "community",        "downloads": 890,  "rating": 4.6},
            {"id": "cloud-wf-003", "name": "Security Daily Scan",   "author": "Trustora Digital", "downloads": 2100, "rating": 4.9},
            {"id": "cloud-wf-004", "name": "Lead Nurture AI",       "author": "community",        "downloads": 560,  "rating": 4.4},
        ]
    }
