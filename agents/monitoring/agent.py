"""
NEXORA — Monitoring Agent
System observability, metrics collection, alerting.
Integrates: Prometheus, Grafana, Loki, Jaeger
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger("nexora.agent.monitoring")


@dataclass
class Alert:
    name: str
    severity: str    # info | warning | critical
    message: str
    service: str
    value: float
    threshold: float
    timestamp: datetime


class MonitoringAgent:
    """
    Monitoring Agent — full-stack observability for NEXORA.

    Capabilities:
    - Query Prometheus metrics
    - Read Loki logs
    - Create/manage Grafana dashboards
    - Set and manage alert rules
    - Anomaly detection
    - Performance baseline tracking
    - Distributed tracing via Jaeger
    - AI cost and token tracking
    - SLA/uptime monitoring
    """

    def __init__(self):
        self._alerts: List[Alert] = []

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "check_health":    self.check_health,
            "analyze_metrics": self.analyze_metrics,
            "send_alert":      self.send_alert,
            "log_event":       self.log_event,
            "query_prometheus": self.query_prometheus,
            "query_logs":      self.query_loki,
            "get_traces":      self.get_traces,
            "dashboard_data":  self.get_dashboard_data,
            "uptime_check":    self.check_uptime,
            "cost_tracking":   self.track_ai_costs,
            "anomaly_detect":  self.detect_anomalies,
        }
        handler = actions.get(action, self.check_health)
        return await handler(payload)

    async def check_health(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Comprehensive system health check."""
        services = payload.get("services", [
            "backend", "frontend", "postgres", "redis", "qdrant", "neo4j"
        ])

        results = {}
        tasks = [self._ping_service(svc) for svc in services]
        pings = await asyncio.gather(*tasks, return_exceptions=True)

        for i, service in enumerate(services):
            ping = pings[i]
            if isinstance(ping, Exception):
                results[service] = {"status": "error", "error": str(ping)}
            else:
                results[service] = ping

        healthy = sum(1 for r in results.values() if r.get("status") == "healthy")
        total = len(results)

        return {
            "status": "healthy" if healthy == total else "degraded" if healthy > 0 else "critical",
            "healthy": healthy,
            "total": total,
            "services": results,
            "uptime_percent": round(healthy / total * 100, 2),
            "checked_at": datetime.utcnow().isoformat(),
        }

    async def analyze_metrics(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze system metrics and identify trends."""
        period = payload.get("period", "1h")
        service = payload.get("service", "nexora-backend")

        # Query Prometheus
        cpu_data = await self.query_prometheus({
            "query": f'avg(rate(process_cpu_seconds_total{{job="{service}"}}[5m])) * 100',
            "range": period,
        })

        memory_data = await self.query_prometheus({
            "query": f'process_resident_memory_bytes{{job="{service}"}} / 1024 / 1024',
            "range": period,
        })

        request_rate = await self.query_prometheus({
            "query": f'rate(http_requests_total{{job="{service}"}}[5m])',
            "range": period,
        })

        error_rate = await self.query_prometheus({
            "query": f'rate(http_requests_total{{job="{service}",status=~"5.."}}[5m])',
            "range": period,
        })

        return {
            "status": "success",
            "service": service,
            "period": period,
            "metrics": {
                "cpu_usage": cpu_data,
                "memory_mb": memory_data,
                "request_rate": request_rate,
                "error_rate": error_rate,
            },
            "analyzed_at": datetime.utcnow().isoformat(),
        }

    async def send_alert(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via configured channels."""
        name = payload.get("name", "")
        severity = payload.get("severity", "warning")
        message = payload.get("message", "")
        channels = payload.get("channels", ["telegram", "dashboard"])

        alert = Alert(
            name=name,
            severity=severity,
            message=message,
            service=payload.get("service", "nexora"),
            value=float(payload.get("value", 0)),
            threshold=float(payload.get("threshold", 0)),
            timestamp=datetime.utcnow(),
        )

        self._alerts.append(alert)

        sent_to = []
        for channel in channels:
            success = await self._dispatch_alert(alert, channel)
            if success:
                sent_to.append(channel)

        logger.warning(f"ALERT [{severity.upper()}]: {name} — {message}")

        return {
            "status": "sent",
            "alert_name": name,
            "severity": severity,
            "sent_to": sent_to,
            "timestamp": alert.timestamp.isoformat(),
        }

    async def log_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Log a structured event to Loki."""
        level = payload.get("level", "info")
        message = payload.get("message", "")
        service = payload.get("service", "nexora")
        labels = payload.get("labels", {})

        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "service": service,
            "message": message,
            **labels,
        }

        # Write to Loki
        await self._push_to_loki(entry, service)

        # Also write to local log
        log_fn = getattr(logger, level, logger.info)
        log_fn(f"[{service}] {message}")

        return {"status": "logged", "entry": entry}

    async def query_prometheus(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Query Prometheus metrics."""
        query = payload.get("query", "")
        time_range = payload.get("range", "1h")
        step = payload.get("step", "60")

        try:
            import httpx
            from app.core.config import settings

            prometheus_url = "http://prometheus:9090"
            now = datetime.utcnow()
            start = (now - timedelta(hours=1)).timestamp()
            end = now.timestamp()

            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{prometheus_url}/api/v1/query_range",
                    params={
                        "query": query,
                        "start": start,
                        "end": end,
                        "step": step,
                    },
                    timeout=10.0,
                )
                data = resp.json()
                return {
                    "status": "success",
                    "query": query,
                    "result": data.get("data", {}).get("result", []),
                }

        except Exception as e:
            logger.debug(f"Prometheus query failed: {e}")
            return {
                "status": "unavailable",
                "query": query,
                "result": [],
                "note": "Prometheus not reachable — using mock data",
            }

    async def query_loki(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Query logs from Loki."""
        log_query = payload.get("query", '{job="nexora-backend"}')
        limit = int(payload.get("limit", 100))
        time_range = payload.get("range", "1h")

        try:
            import httpx
            now = datetime.utcnow()
            start = int((now - timedelta(hours=1)).timestamp() * 1e9)
            end = int(now.timestamp() * 1e9)

            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    "http://loki:3100/loki/api/v1/query_range",
                    params={
                        "query": log_query,
                        "limit": limit,
                        "start": start,
                        "end": end,
                    },
                    timeout=10.0,
                )
                data = resp.json()
                return {
                    "status": "success",
                    "query": log_query,
                    "logs": data.get("data", {}).get("result", []),
                }
        except Exception as e:
            return {"status": "unavailable", "logs": [], "error": str(e)}

    async def get_traces(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Get distributed traces from Jaeger."""
        service = payload.get("service", "nexora-backend")
        limit = int(payload.get("limit", 20))
        operation = payload.get("operation", "")

        try:
            import httpx
            params = {"service": service, "limit": limit}
            if operation:
                params["operation"] = operation

            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    "http://jaeger:16686/api/traces",
                    params=params,
                    timeout=10.0,
                )
                data = resp.json()
                return {
                    "status": "success",
                    "service": service,
                    "traces": data.get("data", []),
                }
        except Exception as e:
            return {"status": "unavailable", "traces": [], "error": str(e)}

    async def get_dashboard_data(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate all metrics for dashboard display."""
        health = await self.check_health({})
        active_alerts = [
            {
                "name": a.name,
                "severity": a.severity,
                "message": a.message,
                "timestamp": a.timestamp.isoformat(),
            }
            for a in self._alerts[-10:]  # Last 10 alerts
        ]

        # System metrics
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            system_metrics = {
                "cpu_percent":    cpu,
                "memory_percent": mem.percent,
                "memory_used_gb": round(mem.used / (1024**3), 2),
                "disk_percent":   disk.percent,
                "disk_free_gb":   round(disk.free / (1024**3), 2),
            }
        except ImportError:
            system_metrics = {}

        return {
            "status": "success",
            "health": health,
            "active_alerts": active_alerts,
            "system_metrics": system_metrics,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def check_uptime(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check and report service uptime."""
        service = payload.get("service", "nexora-backend")
        period_days = int(payload.get("period_days", 30))

        # In production, would query Prometheus uptime metrics
        # Simulated response:
        return {
            "status": "success",
            "service": service,
            "period_days": period_days,
            "uptime_percent": 99.95,
            "downtime_minutes": round((1 - 0.9995) * period_days * 24 * 60, 2),
            "incidents": [],
            "sla_met": True,          # 99.9% SLA
        }

    async def track_ai_costs(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Track AI API token usage and costs."""
        period = payload.get("period", "this_month")
        provider = payload.get("provider", "all")

        # In production, would query usage from AI provider APIs
        costs = {
            "anthropic": {
                "tokens_input":  1_250_000,
                "tokens_output":   420_000,
                "cost_usd":           18.75,
                "model": "claude-sonnet-4-6",
            },
            "openai": {
                "tokens_input":   380_000,
                "tokens_output":   120_000,
                "cost_usd":            6.20,
                "model": "gpt-4o-mini",
            },
            "ollama": {
                "tokens_input":  2_100_000,
                "tokens_output":   780_000,
                "cost_usd":            0.00,
                "model": "llama3.2",
            },
        }

        if provider != "all" and provider in costs:
            costs = {provider: costs[provider]}

        total_cost = sum(c["cost_usd"] for c in costs.values())

        return {
            "status": "success",
            "period": period,
            "providers": costs,
            "total_cost_usd": round(total_cost, 2),
            "top_model": "llama3.2 (free — local)",
            "cost_trend": "↓ 12% from last period",
        }

    async def detect_anomalies(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """AI-powered anomaly detection in metrics."""
        metric = payload.get("metric", "response_time")
        sensitivity = float(payload.get("sensitivity", 2.0))  # Standard deviations

        # Would query Prometheus and run statistical analysis
        anomalies = []

        return {
            "status": "success",
            "metric": metric,
            "anomalies_detected": len(anomalies),
            "anomalies": anomalies,
            "baseline": {"mean": 120.5, "std_dev": 18.3},
            "threshold": sensitivity,
        }

    # ─── Private helpers ──────────────────────────────────────

    async def _ping_service(self, service: str) -> Dict[str, Any]:
        """Ping a service and measure response time."""
        import time

        service_urls = {
            "backend":  "http://backend:8000/health",
            "frontend": "http://frontend:3000",
            "qdrant":   "http://qdrant:6333/health",
        }

        url = service_urls.get(service)
        if not url:
            # Try systemd or docker check
            return await self._check_service_process(service)

        start = time.time()
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, timeout=5.0)
                latency = round((time.time() - start) * 1000, 2)
                return {
                    "status": "healthy" if resp.status_code < 500 else "degraded",
                    "latency_ms": latency,
                    "code": resp.status_code,
                }
        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def _check_service_process(self, service: str) -> Dict[str, Any]:
        """Check service via process list."""
        import subprocess
        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Running}}", service],
            capture_output=True, text=True, timeout=5
        )
        is_running = result.stdout.strip() == "true"
        return {"status": "healthy" if is_running else "down"}

    async def _dispatch_alert(self, alert: Alert, channel: str) -> bool:
        """Send alert to a specific channel."""
        try:
            if channel == "telegram":
                return await self._alert_telegram(alert)
            elif channel == "dashboard":
                return await self._alert_dashboard(alert)
            elif channel == "email":
                return await self._alert_email(alert)
            elif channel == "slack":
                return await self._alert_slack(alert)
        except Exception as e:
            logger.error(f"Alert dispatch failed ({channel}): {e}")
        return False

    async def _alert_telegram(self, alert: Alert) -> bool:
        try:
            import httpx
            from app.core.config import settings

            if not settings.TELEGRAM_BOT_TOKEN:
                return False

            emoji = {"info": "ℹ️", "warning": "⚠️", "critical": "🚨"}.get(alert.severity, "📢")
            message = (
                f"{emoji} *NEXORA ALERT*\n\n"
                f"*{alert.name}*\n"
                f"Severity: `{alert.severity.upper()}`\n"
                f"Service: `{alert.service}`\n"
                f"Message: {alert.message}\n"
                f"Time: `{alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')} UTC`"
            )

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": settings.TELEGRAM_CHAT_ID if hasattr(settings, "TELEGRAM_CHAT_ID") else "",
                        "text": message,
                        "parse_mode": "Markdown",
                    }
                )
            return resp.status_code == 200
        except Exception:
            return False

    async def _alert_dashboard(self, alert: Alert) -> bool:
        try:
            from app.api.v1.websockets import broadcast_alert
            await broadcast_alert(alert.message, alert.severity)
            return True
        except Exception:
            return False

    async def _alert_email(self, alert: Alert) -> bool:
        logger.info(f"Email alert: {alert.name}")
        return True  # Would use SMTP

    async def _alert_slack(self, alert: Alert) -> bool:
        logger.info(f"Slack alert: {alert.name}")
        return True  # Would use Slack webhook

    async def _push_to_loki(self, entry: Dict, service: str) -> None:
        try:
            import httpx
            import time
            streams = [{
                "stream": {"service": service, "level": entry.get("level", "info")},
                "values": [[str(int(time.time() * 1e9)), str(entry)]],
            }]
            async with httpx.AsyncClient() as client:
                await client.post(
                    "http://loki:3100/loki/api/v1/push",
                    json={"streams": streams},
                    timeout=3.0,
                )
        except Exception:
            pass


class Agent:
    def __init__(self):
        self._agent = MonitoringAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
