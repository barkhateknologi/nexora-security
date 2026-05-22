"""
NEXORA — WebSocket Real-time Communication
Enables live agent output streaming and dashboard updates.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import json
import logging
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()
logger = logging.getLogger("nexora.ws")


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active: Dict[str, Set[WebSocket]] = {}  # room_id → connections

    async def connect(self, ws: WebSocket, room: str = "global"):
        await ws.accept()
        if room not in self.active:
            self.active[room] = set()
        self.active[room].add(ws)
        logger.info(f"WS connected: room={room}, total={len(self.active[room])}")

    def disconnect(self, ws: WebSocket, room: str = "global"):
        if room in self.active:
            self.active[room].discard(ws)
        logger.info(f"WS disconnected: room={room}")

    async def broadcast(self, message: dict, room: str = "global"):
        """Broadcast message to all connections in a room."""
        if room not in self.active:
            return
        dead = set()
        for ws in self.active[room]:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.active[room].discard(ws)

    async def send_personal(self, message: dict, ws: WebSocket):
        """Send message to a specific connection."""
        try:
            await ws.send_json(message)
        except Exception:
            pass


manager = ConnectionManager()


@router.websocket("/dashboard")
async def dashboard_ws(ws: WebSocket):
    """Dashboard real-time updates WebSocket."""
    await manager.connect(ws, "dashboard")
    try:
        # Send initial state
        await ws.send_json({
            "type": "connected",
            "message": "NEXORA dashboard connected",
            "version": "1.0.0",
        })

        # Background task: send periodic system metrics
        async def send_metrics():
            while True:
                metrics = await _collect_metrics()
                await manager.send_personal(
                    {"type": "metrics", "data": metrics}, ws
                )
                await asyncio.sleep(5)

        metrics_task = asyncio.create_task(send_metrics())

        # Handle incoming messages
        while True:
            data = await ws.receive_json()
            msg_type = data.get("type")

            if msg_type == "ping":
                await ws.send_json({"type": "pong"})

            elif msg_type == "subscribe_agent":
                agent = data.get("agent")
                await ws.send_json({
                    "type": "subscribed",
                    "agent": agent,
                    "message": f"Subscribed to {agent} agent events",
                })

            elif msg_type == "run_task":
                asyncio.create_task(
                    _handle_task_ws(data, ws)
                )

    except WebSocketDisconnect:
        manager.disconnect(ws, "dashboard")
        metrics_task.cancel()
    except Exception as e:
        logger.error(f"Dashboard WS error: {e}")
        manager.disconnect(ws, "dashboard")


@router.websocket("/agent/{agent_name}")
async def agent_ws(ws: WebSocket, agent_name: str):
    """Direct WebSocket connection to a specific agent."""
    await manager.connect(ws, f"agent_{agent_name}")

    try:
        await ws.send_json({
            "type": "connected",
            "agent": agent_name,
            "message": f"Connected to {agent_name} agent",
        })

        while True:
            data = await ws.receive_json()
            action = data.get("action", "")
            payload = data.get("payload", {})
            request_id = data.get("request_id", "unknown")

            # Stream response
            await ws.send_json({
                "type": "started",
                "request_id": request_id,
                "agent": agent_name,
                "action": action,
            })

            try:
                import importlib
                module = importlib.import_module(f"agents.{agent_name}.agent")
                agent_obj = module.Agent()
                result = await agent_obj.execute(action, payload)

                await ws.send_json({
                    "type": "result",
                    "request_id": request_id,
                    "agent": agent_name,
                    "result": result,
                })

            except Exception as e:
                await ws.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "error": str(e),
                })

    except WebSocketDisconnect:
        manager.disconnect(ws, f"agent_{agent_name}")
    except Exception as e:
        logger.error(f"Agent WS error ({agent_name}): {e}")


@router.websocket("/notifications")
async def notifications_ws(ws: WebSocket):
    """Global notifications WebSocket."""
    await manager.connect(ws, "notifications")

    try:
        await ws.send_json({"type": "connected", "channel": "notifications"})

        while True:
            # Keep alive ping
            await asyncio.sleep(30)
            await ws.send_json({"type": "ping"})

    except WebSocketDisconnect:
        manager.disconnect(ws, "notifications")


async def _handle_task_ws(data: dict, ws: WebSocket):
    """Handle agent task execution over WebSocket."""
    agent_name = data.get("agent", "commander")
    action = data.get("action", "")
    payload = data.get("payload", {})
    request_id = data.get("request_id", "unknown")

    await manager.send_personal({
        "type": "task_started",
        "request_id": request_id,
        "agent": agent_name,
        "action": action,
    }, ws)

    try:
        import importlib
        module = importlib.import_module(f"agents.{agent_name}.agent")
        agent_obj = module.Agent()
        result = await agent_obj.execute(action, payload)

        await manager.send_personal({
            "type": "task_completed",
            "request_id": request_id,
            "result": result,
        }, ws)

    except Exception as e:
        await manager.send_personal({
            "type": "task_failed",
            "request_id": request_id,
            "error": str(e),
        }, ws)


async def _collect_metrics() -> dict:
    """Collect live system metrics for dashboard."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        return {
            "cpu_percent": cpu,
            "memory_percent": mem.percent,
            "memory_used_gb": round(mem.used / (1024**3), 2),
            "timestamp": asyncio.get_event_loop().time(),
        }
    except ImportError:
        return {"cpu_percent": 0, "memory_percent": 0, "timestamp": 0}


async def broadcast_alert(message: str, level: str = "info"):
    """Broadcast an alert to all dashboard connections."""
    await manager.broadcast({
        "type": "alert",
        "level": level,
        "message": message,
    }, "dashboard")
