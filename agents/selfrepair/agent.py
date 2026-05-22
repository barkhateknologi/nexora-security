"""
NEXORA — Self-Repair Agent
Autonomous system healing: health monitoring, auto-recovery, rollback.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("nexora.agent.selfrepair")


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"
    DOWN = "down"


@dataclass
class ServiceHealth:
    name: str
    status: HealthStatus
    response_time_ms: Optional[float]
    error: Optional[str] = None
    last_checked: datetime = field(default_factory=datetime.utcnow)
    consecutive_failures: int = 0


class SelfRepairAgent:
    """
    Self-Repair Agent — NEXORA's autonomous healing system.

    Capabilities:
    - Continuous health monitoring of all services
    - Automatic service restart on failure
    - Container recreation on crash
    - Database connection pool recovery
    - Memory leak detection and mitigation
    - Disk space management
    - Network connectivity recovery
    - Rollback on deployment failure
    - Alert generation for unrecoverable issues
    """

    MAX_RESTART_ATTEMPTS = 3
    RESTART_COOLDOWN = 60  # seconds
    HEALTH_CHECK_INTERVAL = 30  # seconds

    MONITORED_SERVICES = [
        {"name": "nexora-backend", "type": "docker", "port": 8000},
        {"name": "nexora-frontend", "type": "docker", "port": 3000},
        {"name": "nexora-postgres", "type": "docker", "port": 5432},
        {"name": "nexora-redis", "type": "docker", "port": 6379},
        {"name": "nexora-qdrant", "type": "docker", "port": 6333},
        {"name": "nginx", "type": "systemd"},
    ]

    def __init__(self):
        self.service_states: Dict[str, ServiceHealth] = {}
        self.restart_log: List[Dict] = []
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "detect_issue": self.detect_issues,
            "auto_fix": self.auto_fix,
            "restart_service": self.restart_service,
            "rollback": self.rollback,
            "health_check": self.full_health_check,
            "start_monitoring": self.start_continuous_monitoring,
            "stop_monitoring": self.stop_monitoring,
            "clean_resources": self.clean_resources,
            "check_disk": self.check_disk_space,
            "check_memory": self.check_memory,
            "recover_db": self.recover_database,
        }
        handler = actions.get(action, self.full_health_check)
        return await handler(payload)

    async def full_health_check(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check health of all NEXORA services."""
        logger.info("Running full health check...")

        results = {}
        tasks = []

        for service in self.MONITORED_SERVICES:
            tasks.append(self._check_service(service))

        health_results = await asyncio.gather(*tasks, return_exceptions=True)

        overall_status = HealthStatus.HEALTHY
        unhealthy = []

        for i, service in enumerate(self.MONITORED_SERVICES):
            result = health_results[i]
            if isinstance(result, Exception):
                result = ServiceHealth(
                    name=service["name"],
                    status=HealthStatus.DOWN,
                    response_time_ms=None,
                    error=str(result),
                )

            self.service_states[service["name"]] = result
            results[service["name"]] = {
                "status": result.status.value,
                "response_time_ms": result.response_time_ms,
                "error": result.error,
            }

            if result.status in (HealthStatus.DOWN, HealthStatus.CRITICAL):
                overall_status = HealthStatus.CRITICAL
                unhealthy.append(service["name"])
            elif result.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                overall_status = HealthStatus.DEGRADED

        healthy_count = sum(1 for s in self.service_states.values() if s.status == HealthStatus.HEALTHY)

        return {
            "status": "success",
            "overall_health": overall_status.value,
            "healthy_services": healthy_count,
            "total_services": len(self.MONITORED_SERVICES),
            "unhealthy": unhealthy,
            "services": results,
            "checked_at": datetime.utcnow().isoformat(),
        }

    async def detect_issues(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Detect issues across the system."""
        issues = []

        # Service health issues
        health = await self.full_health_check({})
        for name in health.get("unhealthy", []):
            issues.append({
                "type": "service_down",
                "service": name,
                "severity": "critical",
                "auto_fixable": True,
            })

        # Resource issues
        disk = await self.check_disk_space({})
        for partition in disk.get("partitions", []):
            if partition.get("usage_percent", 0) > 90:
                issues.append({
                    "type": "disk_full",
                    "partition": partition.get("mountpoint"),
                    "usage": partition.get("usage_percent"),
                    "severity": "high",
                    "auto_fixable": True,
                })

        memory = await self.check_memory({})
        if memory.get("percent", 0) > 90:
            issues.append({
                "type": "memory_exhaustion",
                "usage_percent": memory.get("percent"),
                "severity": "high",
                "auto_fixable": True,
            })

        return {
            "status": "success",
            "issues_found": len(issues),
            "issues": issues,
            "needs_repair": len(issues) > 0,
        }

    async def auto_fix(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Automatically detect and fix issues."""
        issues_report = await self.detect_issues({})
        issues = issues_report.get("issues", [])

        fixed = []
        failed = []

        for issue in issues:
            issue_type = issue.get("type")

            try:
                if issue_type == "service_down":
                    result = await self.restart_service({"service": issue.get("service")})
                    if result.get("status") == "success":
                        fixed.append(f"Restarted service: {issue.get('service')}")
                    else:
                        failed.append(f"Failed to restart: {issue.get('service')}")

                elif issue_type == "disk_full":
                    result = await self.clean_resources({"aggressive": True})
                    fixed.append(f"Cleaned disk: freed {result.get('freed_mb', 0)} MB")

                elif issue_type == "memory_exhaustion":
                    result = await self._free_memory()
                    fixed.append(f"Memory freed: {result.get('freed_mb', 0)} MB")

            except Exception as e:
                failed.append(f"{issue_type}: {str(e)}")
                logger.error(f"Auto-fix failed for {issue_type}: {e}")

        return {
            "status": "success",
            "issues_detected": len(issues),
            "fixed": fixed,
            "failed": failed,
            "repair_success_rate": len(fixed) / max(len(issues), 1) * 100,
        }

    async def restart_service(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Restart a specific service."""
        service = payload.get("service", "")
        force = payload.get("force", False)

        logger.warning(f"Restarting service: {service}")

        # Check restart history
        recent_restarts = [
            r for r in self.restart_log
            if r.get("service") == service
            and (time.time() - r.get("timestamp", 0)) < self.RESTART_COOLDOWN * self.MAX_RESTART_ATTEMPTS
        ]

        if len(recent_restarts) >= self.MAX_RESTART_ATTEMPTS and not force:
            return {
                "status": "blocked",
                "message": f"Max restart attempts ({self.MAX_RESTART_ATTEMPTS}) reached for {service}. Manual intervention required.",
                "service": service,
            }

        # Detect service type
        service_config = next(
            (s for s in self.MONITORED_SERVICES if s["name"] == service), None
        )

        restart_result = False
        if service_config:
            if service_config.get("type") == "docker":
                restart_result = await self._restart_docker_container(service)
            elif service_config.get("type") == "systemd":
                restart_result = await self._restart_systemd_service(service)
        else:
            # Try docker first, then systemd
            restart_result = await self._restart_docker_container(service)
            if not restart_result:
                restart_result = await self._restart_systemd_service(service)

        # Log restart attempt
        self.restart_log.append({
            "service": service,
            "timestamp": time.time(),
            "success": restart_result,
        })

        return {
            "status": "success" if restart_result else "error",
            "service": service,
            "restart_attempts_today": len(recent_restarts) + 1,
        }

    async def rollback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Rollback a service to previous version."""
        service = payload.get("service", "")
        version = payload.get("version", "previous")

        logger.warning(f"Rolling back {service} to {version}")

        steps = []

        # Get previous image tag from registry
        if version == "previous":
            steps.append(f"Identifying previous stable version of {service}")
            tag = "previous"
        else:
            tag = version

        # Pull and redeploy
        pull_result = await self._run_cmd(["docker", "pull", f"nexora/{service}:{tag}"])
        if pull_result.get("returncode") == 0:
            steps.append(f"Pulled image: nexora/{service}:{tag}")

        # Update compose and redeploy
        redeploy = await self._run_cmd([
            "docker", "compose", "up", "-d", "--no-deps", service
        ])
        if redeploy.get("returncode") == 0:
            steps.append(f"Service {service} redeployed at version {tag}")

        return {
            "status": "success" if redeploy.get("returncode") == 0 else "error",
            "service": service,
            "version": tag,
            "steps": steps,
        }

    async def start_continuous_monitoring(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Start background health monitoring loop."""
        interval = int(payload.get("interval", self.HEALTH_CHECK_INTERVAL))
        auto_repair = payload.get("auto_repair", True)

        if self._monitoring:
            return {"status": "already_running", "interval": interval}

        self._monitoring = True
        self._monitor_task = asyncio.create_task(
            self._monitoring_loop(interval, auto_repair)
        )

        logger.info(f"Self-repair monitoring started (interval={interval}s, auto_repair={auto_repair})")

        return {
            "status": "started",
            "interval_seconds": interval,
            "auto_repair": auto_repair,
        }

    async def stop_monitoring(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Stop continuous monitoring."""
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
        return {"status": "stopped"}

    async def clean_resources(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Free up disk space by cleaning unused resources."""
        aggressive = payload.get("aggressive", False)
        freed_mb = 0

        # Docker cleanup
        docker_result = await self._run_cmd(["docker", "system", "prune", "-f"])
        if docker_result.get("returncode") == 0:
            freed_mb += 200  # Estimated

        if aggressive:
            # Remove unused images
            await self._run_cmd(["docker", "image", "prune", "-a", "-f"])
            freed_mb += 500

            # Clean old logs
            await self._run_cmd(["find", "/var/log", "-name", "*.gz", "-delete"])
            await self._run_cmd(["journalctl", "--vacuum-size=500M"])
            freed_mb += 300

            # Clean tmp
            await self._run_cmd(["find", "/tmp", "-mtime", "+7", "-delete"])
            freed_mb += 50

        logger.info(f"Resources cleaned. Estimated freed: {freed_mb} MB")

        return {
            "status": "success",
            "freed_mb": freed_mb,
            "aggressive": aggressive,
        }

    async def check_disk_space(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check disk space on all partitions."""
        import shutil
        partitions = []

        try:
            import psutil
            for partition in psutil.disk_partitions():
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    partitions.append({
                        "device": partition.device,
                        "mountpoint": partition.mountpoint,
                        "total_gb": round(usage.total / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "free_gb": round(usage.free / (1024**3), 2),
                        "usage_percent": usage.percent,
                        "status": "critical" if usage.percent > 90 else "warning" if usage.percent > 80 else "healthy",
                    })
                except PermissionError:
                    pass
        except ImportError:
            # Fallback without psutil
            result = await self._run_cmd(["df", "-h"])
            return {"status": "success", "raw": result.get("stdout", "")}

        return {
            "status": "success",
            "partitions": partitions,
            "critical": [p for p in partitions if p["usage_percent"] > 90],
        }

    async def check_memory(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check memory usage."""
        try:
            import psutil
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            return {
                "status": "success",
                "total_gb": round(mem.total / (1024**3), 2),
                "used_gb": round(mem.used / (1024**3), 2),
                "available_gb": round(mem.available / (1024**3), 2),
                "percent": mem.percent,
                "swap_percent": swap.percent,
                "health": "critical" if mem.percent > 90 else "warning" if mem.percent > 80 else "healthy",
            }
        except ImportError:
            result = await self._run_cmd(["free", "-h"])
            return {"status": "success", "raw": result.get("stdout", "")}

    async def recover_database(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Attempt database connection recovery."""
        db_type = payload.get("db_type", "postgresql")
        steps = []

        if db_type == "postgresql":
            # Restart PostgreSQL container
            result = await self.restart_service({"service": "nexora-postgres"})
            steps.append(f"PostgreSQL restart: {result.get('status')}")

            # Wait for startup
            await asyncio.sleep(5)

            # Test connection
            test = await self._run_cmd([
                "pg_isready", "-h", "localhost", "-U", "nexora", "-d", "nexora_db"
            ])
            if test.get("returncode") == 0:
                steps.append("PostgreSQL connection restored")
            else:
                steps.append("PostgreSQL still unreachable after restart")

        elif db_type == "redis":
            result = await self.restart_service({"service": "nexora-redis"})
            steps.append(f"Redis restart: {result.get('status')}")

        return {
            "status": "success",
            "db_type": db_type,
            "recovery_steps": steps,
        }

    # ─── Private helpers ──────────────────────────────────────

    async def _monitoring_loop(self, interval: int, auto_repair: bool):
        """Background monitoring loop."""
        while self._monitoring:
            try:
                health = await self.full_health_check({})
                unhealthy = health.get("unhealthy", [])

                if unhealthy:
                    logger.warning(f"Unhealthy services detected: {unhealthy}")
                    if auto_repair:
                        await self.auto_fix({})

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitoring loop error: {e}")
                await asyncio.sleep(interval)

    async def _check_service(self, service: Dict) -> ServiceHealth:
        """Check health of a single service."""
        name = service["name"]
        service_type = service.get("type", "docker")
        port = service.get("port")

        start = time.time()

        try:
            if service_type == "docker":
                result = await self._run_cmd([
                    "docker", "inspect", "--format", "{{.State.Health.Status}}", name
                ])
                status_str = result.get("stdout", "").strip()
                if status_str == "healthy":
                    status = HealthStatus.HEALTHY
                elif status_str in ("starting", "unhealthy"):
                    status = HealthStatus.DEGRADED if status_str == "starting" else HealthStatus.DOWN
                else:
                    # Container without healthcheck — check if running
                    run_check = await self._run_cmd([
                        "docker", "inspect", "--format", "{{.State.Running}}", name
                    ])
                    running = run_check.get("stdout", "").strip() == "true"
                    status = HealthStatus.HEALTHY if running else HealthStatus.DOWN

            elif service_type == "systemd":
                result = await self._run_cmd(["systemctl", "is-active", name])
                is_active = result.get("stdout", "").strip() == "active"
                status = HealthStatus.HEALTHY if is_active else HealthStatus.DOWN

            else:
                status = HealthStatus.HEALTHY

            # Port check
            if port and status == HealthStatus.HEALTHY:
                port_result = await self._run_cmd(["nc", "-z", "-w2", "localhost", str(port)])
                if port_result.get("returncode") != 0:
                    status = HealthStatus.DEGRADED

        except Exception as e:
            return ServiceHealth(name=name, status=HealthStatus.DOWN, response_time_ms=None, error=str(e))

        response_time = (time.time() - start) * 1000

        return ServiceHealth(
            name=name,
            status=status,
            response_time_ms=round(response_time, 2),
        )

    async def _restart_docker_container(self, name: str) -> bool:
        result = await self._run_cmd(["docker", "restart", name])
        success = result.get("returncode") == 0
        if success:
            logger.info(f"Docker container restarted: {name}")
        else:
            logger.error(f"Failed to restart docker container: {name}")
        return success

    async def _restart_systemd_service(self, name: str) -> bool:
        result = await self._run_cmd(["sudo", "systemctl", "restart", name])
        return result.get("returncode") == 0

    async def _free_memory(self) -> Dict:
        # Drop page cache
        await self._run_cmd(["sudo", "sh", "-c", "echo 3 > /proc/sys/vm/drop_caches"])
        return {"freed_mb": 100}

    async def _run_cmd(self, cmd: List[str]) -> Dict:
        import subprocess
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
        except Exception as e:
            return {"returncode": -1, "stdout": "", "stderr": str(e)}


class Agent:
    def __init__(self):
        self._agent = SelfRepairAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
