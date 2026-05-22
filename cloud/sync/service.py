"""
NEXORA — Cloud Platform Sync Service
Handles cloud connection, data synchronization, and marketplace.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass

logger = logging.getLogger("nexora.cloud.sync")


@dataclass
class SyncState:
    last_sync: Optional[datetime] = None
    sync_count: int = 0
    errors: int = 0
    last_error: Optional[str] = None


class CloudSyncService:
    """
    Nexora Cloud synchronization service.

    Features:
    - Workflow sync (backup + restore)
    - Plugin registry sync
    - Team settings sync
    - Health metrics reporting
    - AI Marketplace access
    - Multi-instance management

    PRIVACY: Only syncs data the user explicitly opts in to sync.
    Never syncs: chat content, credentials, private files.
    """

    SYNC_INTERVAL = 300  # every 5 minutes
    CLOUD_API_VERSION = "v1"

    def __init__(self):
        self.state = SyncState()
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        from app.core.config import settings
        if not settings.NEXORA_CLOUD_ENABLED:
            logger.info("Cloud sync disabled (NEXORA_CLOUD_ENABLED=false)")
            return

        self._running = True
        self._task = asyncio.create_task(self._sync_loop())
        logger.info("Cloud sync service started")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def sync_now(self, data_types: List[str] = None) -> Dict[str, Any]:
        """Manual sync trigger."""
        data_types = data_types or ["workflows", "plugins", "settings", "metrics"]
        results = {}

        for dt in data_types:
            try:
                result = await self._sync_data_type(dt)
                results[dt] = {"status": "synced", **result}
            except Exception as e:
                results[dt] = {"status": "error", "error": str(e)}
                self.state.errors += 1

        self.state.last_sync = datetime.utcnow()
        self.state.sync_count += 1

        return {
            "status": "completed",
            "synced_at": self.state.last_sync.isoformat(),
            "data_types": results,
        }

    async def register_instance(self, registration: Dict[str, Any]) -> Dict[str, Any]:
        """Register this NEXORA instance with Nexora Cloud."""
        from app.core.config import settings

        payload = {
            "instance_id":     settings.NEXORA_INSTANCE_ID,
            "version":         settings.VERSION,
            "organization":    registration.get("organization"),
            "email":           registration.get("email"),
            "deployment_type": self._detect_deployment_type(),
            "telemetry":       settings.TELEMETRY_ENABLED,
            "registered_at":   datetime.utcnow().isoformat(),
        }

        result = await self._cloud_api_call("POST", "/instances/register", payload)
        logger.info(f"Instance registered: {settings.NEXORA_INSTANCE_ID}")
        return result

    async def get_marketplace_plugins(
        self, category: str = None, limit: int = 50
    ) -> Dict[str, Any]:
        """Fetch plugins from Nexora Cloud marketplace."""
        params = {"limit": limit}
        if category:
            params["category"] = category

        return await self._cloud_api_call("GET", "/marketplace/plugins", params=params)

    async def get_marketplace_workflows(self, limit: int = 50) -> Dict[str, Any]:
        """Fetch workflow templates from marketplace."""
        return await self._cloud_api_call("GET", "/marketplace/workflows", params={"limit": limit})

    async def publish_plugin(self, manifest: Dict, code_archive_b64: str) -> Dict[str, Any]:
        """Publish a plugin to the marketplace."""
        return await self._cloud_api_call("POST", "/marketplace/plugins/publish", {
            "manifest": manifest,
            "code_archive": code_archive_b64,
        })

    async def backup_workflows(self, workflows: List[Dict]) -> Dict[str, Any]:
        """Backup workflow definitions to cloud."""
        return await self._cloud_api_call("POST", "/backup/workflows", {"workflows": workflows})

    async def restore_workflows(self) -> Dict[str, Any]:
        """Restore workflow definitions from cloud backup."""
        return await self._cloud_api_call("GET", "/backup/workflows")

    async def heartbeat(self) -> Dict[str, Any]:
        """Send instance heartbeat to cloud."""
        from app.core.config import settings

        payload = {
            "instance_id": settings.NEXORA_INSTANCE_ID,
            "version": settings.VERSION,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "online",
        }
        try:
            return await self._cloud_api_call("POST", "/instances/heartbeat", payload)
        except Exception:
            return {"status": "heartbeat_failed"}

    # ─── Private ──────────────────────────────────────────────

    async def _sync_loop(self) -> None:
        """Periodic sync loop."""
        while self._running:
            try:
                await self.heartbeat()
                await self.sync_now(["metrics"])
            except Exception as e:
                logger.debug(f"Sync loop error (non-critical): {e}")
                self.state.last_error = str(e)

            await asyncio.sleep(self.SYNC_INTERVAL)

    async def _sync_data_type(self, data_type: str) -> Dict[str, Any]:
        """Sync a specific data type to cloud."""
        if data_type == "metrics":
            return await self._sync_metrics()
        elif data_type == "workflows":
            return await self._sync_workflows()
        elif data_type == "plugins":
            return await self._sync_plugins()
        elif data_type == "settings":
            return await self._sync_settings()
        return {"count": 0}

    async def _sync_metrics(self) -> Dict[str, Any]:
        """Sync performance metrics to cloud."""
        try:
            import psutil
            metrics = {
                "cpu_percent":    psutil.cpu_percent(interval=None),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_percent":   psutil.disk_usage("/").percent,
            }
        except ImportError:
            metrics = {}

        from app.core.config import settings
        await self._cloud_api_call("POST", "/instances/metrics", {
            "instance_id": settings.NEXORA_INSTANCE_ID,
            "metrics": metrics,
            "timestamp": datetime.utcnow().isoformat(),
        })
        return {"metrics_sent": len(metrics)}

    async def _sync_workflows(self) -> Dict[str, Any]:
        """Sync workflow definitions to cloud backup."""
        # In production: query DB for user workflows
        return {"synced_count": 0}

    async def _sync_plugins(self) -> Dict[str, Any]:
        """Sync installed plugin list to cloud."""
        from plugins.sdk.base import registry
        plugins = registry.list_plugins()
        return {"synced_count": len(plugins)}

    async def _sync_settings(self) -> Dict[str, Any]:
        """Sync non-sensitive settings to cloud."""
        from app.core.config import settings
        safe_settings = {
            "version": settings.VERSION,
            "environment": settings.ENVIRONMENT,
        }
        return {"settings_count": len(safe_settings)}

    async def _cloud_api_call(
        self,
        method: str,
        path: str,
        body: Dict = None,
        params: Dict = None,
    ) -> Dict[str, Any]:
        """Make an authenticated API call to Nexora Cloud."""
        from app.core.config import settings
        import httpx

        if not settings.NEXORA_CLOUD_API_KEY:
            raise ValueError("NEXORA_CLOUD_API_KEY not configured")

        url = f"{settings.NEXORA_CLOUD_URL}/api/{self.CLOUD_API_VERSION}{path}"
        headers = {
            "Authorization": f"Bearer {settings.NEXORA_CLOUD_API_KEY}",
            "Content-Type": "application/json",
            "X-Nexora-Instance-ID": settings.NEXORA_INSTANCE_ID or "",
            "X-Nexora-Version": settings.VERSION,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            if method == "GET":
                resp = await client.get(url, headers=headers, params=params)
            elif method == "POST":
                resp = await client.post(url, headers=headers, json=body)
            elif method == "PUT":
                resp = await client.put(url, headers=headers, json=body)
            elif method == "DELETE":
                resp = await client.delete(url, headers=headers)
            else:
                raise ValueError(f"Unknown method: {method}")

            if resp.status_code >= 400:
                raise Exception(f"Cloud API error {resp.status_code}: {resp.text[:200]}")

            return resp.json()

    def _detect_deployment_type(self) -> str:
        """Detect current deployment environment."""
        import os
        if os.path.exists("/.dockerenv"):
            return "docker"
        if os.path.exists("/var/run/secrets/kubernetes.io"):
            return "kubernetes"
        return "bare-metal"


# ─── Singleton ────────────────────────────────────────────────
cloud_sync = CloudSyncService()
