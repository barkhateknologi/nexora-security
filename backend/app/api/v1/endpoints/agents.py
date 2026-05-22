"""
NEXORA — Agents API Endpoints
"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
from datetime import datetime

router = APIRouter()


class TaskRequest(BaseModel):
    agent: str
    action: str
    payload: Dict[str, Any] = {}
    priority: int = 5
    async_mode: bool = False


class TaskResponse(BaseModel):
    task_id: str
    agent: str
    action: str
    status: str
    result: Optional[Dict[str, Any]] = None
    created_at: datetime = datetime.utcnow()


@router.get("/")
async def list_agents():
    """List all available agents and their status."""
    from app.services.orchestrator.engine import AgentOrchestrator
    # In real app, would get from app.state.orchestrator
    return {
        "agents": [
            {"name": "commander",     "status": "idle", "description": "Orchestration & planning"},
            {"name": "coding",        "status": "idle", "description": "Autonomous code generation"},
            {"name": "devops",        "status": "idle", "description": "Infrastructure automation"},
            {"name": "cybersecurity", "status": "idle", "description": "Security monitoring"},
            {"name": "seo",           "status": "idle", "description": "SEO & growth optimization"},
            {"name": "browser",       "status": "idle", "description": "Web automation & RPA"},
            {"name": "business",      "status": "idle", "description": "Analytics & CRM"},
            {"name": "social",        "status": "idle", "description": "Social media automation"},
            {"name": "memory",        "status": "idle", "description": "Knowledge management"},
            {"name": "monitoring",    "status": "idle", "description": "System observability"},
            {"name": "selfrepair",    "status": "idle", "description": "Auto-healing"},
            {"name": "voice",         "status": "idle", "description": "Speech interface"},
        ]
    }


@router.post("/task", response_model=TaskResponse)
async def submit_task(request: TaskRequest, background_tasks: BackgroundTasks):
    """Submit a task to a specific agent."""
    import uuid
    task_id = str(uuid.uuid4())

    if request.async_mode:
        background_tasks.add_task(
            _execute_agent_task,
            task_id, request.agent, request.action, request.payload
        )
        return TaskResponse(
            task_id=task_id,
            agent=request.agent,
            action=request.action,
            status="queued",
        )

    # Synchronous execution
    result = await _execute_agent_task(
        task_id, request.agent, request.action, request.payload
    )

    return TaskResponse(
        task_id=task_id,
        agent=request.agent,
        action=request.action,
        status="completed",
        result=result,
    )


@router.get("/{agent_name}/status")
async def get_agent_status(agent_name: str):
    """Get status of a specific agent."""
    valid_agents = [
        "commander", "coding", "devops", "cybersecurity",
        "seo", "browser", "business", "social",
        "memory", "monitoring", "selfrepair", "voice",
    ]

    if agent_name not in valid_agents:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")

    return {
        "name": agent_name,
        "status": "idle",
        "tasks_completed": 0,
        "tasks_failed": 0,
        "last_active": None,
    }


@router.post("/commander/route")
async def route_to_commander(payload: Dict[str, Any]):
    """Send a natural language intent to Commander for intelligent routing."""
    intent = payload.get("intent", "")
    context = payload.get("context", {})

    if not intent:
        raise HTTPException(status_code=400, detail="Intent is required")

    try:
        import importlib
        module = importlib.import_module("agents.commander.agent")
        agent = module.Agent()
        result = await agent.execute(intent, context)
        return {"status": "success", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def _execute_agent_task(
    task_id: str, agent_name: str, action: str, payload: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute task on agent module."""
    try:
        import importlib
        module = importlib.import_module(f"agents.{agent_name}.agent")
        agent = module.Agent()
        return await agent.execute(action, payload)
    except ModuleNotFoundError:
        return {"status": "error", "error": f"Agent '{agent_name}' module not found"}
    except Exception as e:
        return {"status": "error", "error": str(e)}
