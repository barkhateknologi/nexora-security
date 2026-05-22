"""NEXORA — Memory API"""
from fastapi import APIRouter
from typing import Dict, Any, Optional, List
from pydantic import BaseModel

router = APIRouter()


class StoreRequest(BaseModel):
    content: str
    type: str = "semantic"
    tags: List[str] = []
    importance: float = 0.5
    metadata: Dict[str, Any] = {}


class SearchRequest(BaseModel):
    query: str
    limit: int = 5
    min_score: float = 0.7
    type: Optional[str] = None


@router.post("/store")
async def store_memory(req: StoreRequest):
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("store", req.dict())


@router.post("/search")
async def search_memory(req: SearchRequest):
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("search_knowledge", req.dict())


@router.post("/context")
async def update_context(payload: Dict[str, Any]):
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("update_context", payload)


@router.get("/context/{session_id}")
async def get_context(session_id: str):
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("get_context", {"session_id": session_id})


@router.delete("/{memory_id}")
async def forget_memory(memory_id: str):
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("forget", {"memory_id": memory_id})


@router.get("/stats")
async def memory_stats():
    from agents.memory.agent import Agent
    agent = Agent()
    return await agent.execute("stats", {})
