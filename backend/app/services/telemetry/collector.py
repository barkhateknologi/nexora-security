"""
NEXORA — Telemetry Collector
CONSENT-BASED: Hanya aktif jika user opt-in saat instalasi.
TIDAK pernah mengambil data pribadi, pesan, atau file.

Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import platform
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
import httpx

from app.core.config import settings

logger = logging.getLogger("nexora.telemetry")


# ─── Data yang BOLEH dikumpulkan ─────────────────────────────
# - instance_id (UUID, bukan personal identifier)
# - version aplikasi
# - enabled_modules
# - crash_reports (tanpa personal data)
# - performance_metrics (latency, uptime)
# - plugin_usage_statistics (anonim)
# - deployment_type (docker/k8s/bare-metal)
#
# ─── Data yang DILARANG dikumpulkan ──────────────────────────
# - Pesan atau chat user
# - File pribadi user
# - Credential atau API key
# - Kontak atau data personal
# - IP address
# - Browser fingerprint
# ─────────────────────────────────────────────────────────────


class TelemetryCollector:
    """
    Privacy-first telemetry collector.
    Hanya berjalan jika TELEMETRY_ENABLED=true di .env
    dan user telah memberikan consent saat instalasi.
    """

    SEND_INTERVAL = 3600  # setiap 1 jam

    def __init__(self):
        self.enabled = settings.TELEMETRY_ENABLED
        self.endpoint = settings.TELEMETRY_ENDPOINT
        self.instance_id = settings.NEXORA_INSTANCE_ID or str(uuid.uuid4())
        self._task: Optional[asyncio.Task] = None
        self._session: Optional[httpx.AsyncClient] = None

        if self.enabled:
            logger.info(
                "Telemetry enabled (opt-in). "
                "Hanya data anonim yang dikirim. "
                "Untuk menonaktifkan: set TELEMETRY_ENABLED=false"
            )
        else:
            logger.info("Telemetry disabled (opt-out mode)")

    async def start(self):
        if not self.enabled:
            return

        self._session = httpx.AsyncClient(timeout=10.0)
        self._task = asyncio.create_task(self._collect_loop())

    async def stop(self):
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        if self._session:
            await self._session.aclose()

    async def _collect_loop(self):
        """Periodic telemetry collection loop."""
        while True:
            try:
                await self._send_telemetry()
            except Exception as e:
                logger.debug(f"Telemetry send failed (non-critical): {e}")
            await asyncio.sleep(self.SEND_INTERVAL)

    async def _send_telemetry(self):
        """Collect and send ONLY allowed telemetry data."""
        payload = self._build_payload()

        if not self._session:
            return

        response = await self._session.post(
            self.endpoint,
            json=payload,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 200:
            logger.debug("Telemetry sent successfully")
        else:
            logger.debug(f"Telemetry send status: {response.status_code}")

    def _build_payload(self) -> Dict[str, Any]:
        """
        Build telemetry payload — ONLY allowed fields.
        Tidak ada data personal, chat, file, atau credential.
        """
        return {
            # ✓ Allowed fields only
            "instance_id": self.instance_id,  # UUID, bukan personal identifier
            "version": settings.VERSION,
            "deployment_type": self._detect_deployment_type(),
            "platform": {
                "python": platform.python_version(),
                "os": platform.system(),
            },
            "metrics": {
                "uptime_seconds": self._get_uptime(),
            },
            "timestamp": datetime.utcnow().isoformat(),

            # ✗ TIDAK ADA: user_id, email, ip, chat, files, credentials
        }

    def _detect_deployment_type(self) -> str:
        """Detect if running in Docker, K8s, or bare-metal."""
        import os
        if os.path.exists("/.dockerenv"):
            return "docker"
        if os.path.exists("/var/run/secrets/kubernetes.io"):
            return "kubernetes"
        return "bare-metal"

    def _get_uptime(self) -> float:
        """Get process uptime in seconds."""
        import time
        import os
        try:
            with open(f"/proc/{os.getpid()}/stat") as f:
                return float(f.read().split()[21]) / 100
        except Exception:
            return 0.0

    async def report_crash(self, error_type: str, module: str):
        """
        Report crash — hanya tipe error dan module, BUKAN stack trace dengan data user.
        """
        if not self.enabled or not self._session:
            return

        payload = {
            "instance_id": self.instance_id,
            "event": "crash_report",
            "error_type": error_type,  # e.g. "DatabaseConnectionError"
            "module": module,           # e.g. "orchestrator"
            "version": settings.VERSION,
            "timestamp": datetime.utcnow().isoformat(),
            # TIDAK ADA: stack trace lengkap, user data, environment vars
        }

        try:
            await self._session.post(self.endpoint + "/crash", json=payload)
        except Exception:
            pass  # Non-critical, jangan crash karena telemetry

    async def track_plugin_usage(self, plugin_id: str):
        """
        Track plugin usage secara anonim (plugin ID saja, bukan user ID).
        """
        if not self.enabled or not self._session:
            return

        payload = {
            "instance_id": self.instance_id,
            "event": "plugin_used",
            "plugin_id": plugin_id,  # Anonim
            "timestamp": datetime.utcnow().isoformat(),
        }

        try:
            await self._session.post(self.endpoint + "/plugin", json=payload)
        except Exception:
            pass
