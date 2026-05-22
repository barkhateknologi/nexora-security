"""NEXORA — Monitoring API"""
from fastapi import APIRouter
from typing import Dict, Any
from pydantic import BaseModel

router = APIRouter()


@router.get("/health")
async def system_health():
    from agents.monitoring.agent import Agent
    return await Agent().execute("check_health", {})


@router.get("/dashboard")
async def dashboard_data():
    from agents.monitoring.agent import Agent
    return await Agent().execute("dashboard_data", {})


@router.get("/metrics")
async def get_metrics(service: str = "nexora-backend", period: str = "1h"):
    from agents.monitoring.agent import Agent
    return await Agent().execute("analyze_metrics", {"service": service, "period": period})


@router.post("/alert")
async def send_alert(payload: Dict[str, Any]):
    from agents.monitoring.agent import Agent
    return await Agent().execute("send_alert", payload)


@router.get("/uptime")
async def get_uptime(service: str = "nexora-backend", period_days: int = 30):
    from agents.monitoring.agent import Agent
    return await Agent().execute("uptime_check", {"service": service, "period_days": period_days})


@router.get("/costs")
async def ai_costs(period: str = "this_month"):
    from agents.monitoring.agent import Agent
    return await Agent().execute("cost_tracking", {"period": period})
