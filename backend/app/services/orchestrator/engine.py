"""
NEXORA — Agent Orchestrator Engine
Manages lifecycle dan komunikasi seluruh 12 agent
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger("nexora.orchestrator")


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"
    STOPPED = "stopped"


class TaskPriority(int, Enum):
    LOW = 1
    NORMAL = 5
    HIGH = 8
    CRITICAL = 10


@dataclass
class AgentTask:
    task_id: str
    agent_name: str
    action: str
    payload: Dict[str, Any]
    priority: TaskPriority = TaskPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.utcnow)
    timeout: int = 300  # seconds
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class AgentInfo:
    name: str
    status: AgentStatus = AgentStatus.IDLE
    current_task: Optional[str] = None
    tasks_completed: int = 0
    tasks_failed: int = 0
    last_active: Optional[datetime] = None


class AgentOrchestrator:
    """
    Central orchestrator untuk semua 12 NEXORA agents.
    Mengelola task routing, load balancing, dan agent lifecycle.
    """

    AGENT_NAMES = [
        "commander", "coding", "devops", "cybersecurity",
        "seo", "browser", "business", "social",
        "memory", "monitoring", "selfrepair", "voice",
    ]

    def __init__(self):
        self.agents: Dict[str, AgentInfo] = {}
        self.task_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.running = False
        self._workers: list[asyncio.Task] = []
        self._agent_modules: Dict[str, Any] = {}

    async def start(self):
        """Start orchestrator dan semua agents."""
        logger.info("Starting Agent Orchestrator...")
        self.running = True

        # Init agent registry
        for name in self.AGENT_NAMES:
            self.agents[name] = AgentInfo(name=name)

        # Start worker tasks
        for i in range(4):  # 4 concurrent workers
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self._workers.append(worker)

        # Start Commander agent as primary orchestrator
        await self._start_agent("commander")

        logger.info(f"✓ Orchestrator ready with {len(self.agents)} agents")

    async def stop(self):
        """Graceful shutdown."""
        logger.info("Stopping orchestrator...")
        self.running = False

        for worker in self._workers:
            worker.cancel()

        await asyncio.gather(*self._workers, return_exceptions=True)
        logger.info("✓ Orchestrator stopped")

    async def submit_task(self, task: AgentTask) -> str:
        """Submit a task to the agent queue."""
        # Priority queue: lower number = higher priority (negate for max-heap)
        priority_key = -task.priority.value
        await self.task_queue.put((priority_key, task))
        logger.info(f"Task submitted: {task.task_id} → {task.agent_name}:{task.action}")
        return task.task_id

    async def route_to_agent(self, intent: str, payload: Dict[str, Any]) -> str:
        """
        Commander-style routing: analyze intent and route to best agent.
        """
        agent = self._select_agent(intent)

        task = AgentTask(
            task_id=f"{agent}_{datetime.utcnow().timestamp()}",
            agent_name=agent,
            action=intent,
            payload=payload,
            priority=TaskPriority.NORMAL,
        )
        return await self.submit_task(task)

    def _select_agent(self, intent: str) -> str:
        """Simple intent-based agent selection."""
        intent_lower = intent.lower()

        routing_map = {
            ("code", "script", "function", "debug", "refactor"): "coding",
            ("deploy", "docker", "kubernetes", "terraform", "ci/cd"): "devops",
            ("security", "vulnerability", "scan", "firewall", "audit"): "cybersecurity",
            ("seo", "keyword", "rank", "crawl", "sitemap"): "seo",
            ("browse", "scrape", "web", "click", "navigate"): "browser",
            ("sales", "crm", "revenue", "analytics", "report"): "business",
            ("post", "instagram", "twitter", "tiktok", "social"): "social",
            ("remember", "memory", "recall", "knowledge", "store"): "memory",
            ("monitor", "alert", "metric", "log", "health"): "monitoring",
            ("repair", "fix", "heal", "restart", "recover"): "selfrepair",
            ("voice", "speak", "listen", "transcribe", "audio"): "voice",
        }

        for keywords, agent in routing_map.items():
            if any(k in intent_lower for k in keywords):
                # Check agent availability
                if self.agents[agent].status != AgentStatus.ERROR:
                    return agent

        return "commander"  # Default fallback

    async def _worker(self, worker_id: str):
        """Background worker that processes tasks from queue."""
        logger.debug(f"Worker {worker_id} started")
        while self.running:
            try:
                priority, task = await asyncio.wait_for(
                    self.task_queue.get(), timeout=1.0
                )
                await self._execute_task(task, worker_id)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {worker_id} error: {e}")

    async def _execute_task(self, task: AgentTask, worker_id: str):
        """Execute a task on the target agent."""
        agent_info = self.agents.get(task.agent_name)
        if not agent_info:
            logger.error(f"Unknown agent: {task.agent_name}")
            return

        agent_info.status = AgentStatus.RUNNING
        agent_info.current_task = task.task_id
        agent_info.last_active = datetime.utcnow()

        logger.info(
            f"[{worker_id}] Executing {task.task_id} on {task.agent_name}"
        )

        try:
            # Get agent module and execute
            agent_module = self._agent_modules.get(task.agent_name)
            if agent_module:
                result = await asyncio.wait_for(
                    agent_module.execute(task.action, task.payload),
                    timeout=task.timeout,
                )
            else:
                # Fallback: log and simulate
                await asyncio.sleep(0.1)
                result = {"status": "simulated", "task": task.task_id}

            agent_info.tasks_completed += 1
            logger.info(f"✓ Task {task.task_id} completed")
            return result

        except asyncio.TimeoutError:
            logger.error(f"Task {task.task_id} timed out after {task.timeout}s")
            agent_info.tasks_failed += 1

            if task.retry_count < task.max_retries:
                task.retry_count += 1
                await self.task_queue.put((-task.priority.value, task))

        except Exception as e:
            logger.error(f"Task {task.task_id} failed: {e}")
            agent_info.tasks_failed += 1
            agent_info.status = AgentStatus.ERROR

        finally:
            if agent_info.status == AgentStatus.RUNNING:
                agent_info.status = AgentStatus.IDLE
            agent_info.current_task = None

    async def _start_agent(self, name: str):
        """Initialize a specific agent module."""
        try:
            module = await self._load_agent_module(name)
            if module:
                self._agent_modules[name] = module
                self.agents[name].status = AgentStatus.IDLE
                logger.info(f"✓ Agent '{name}' initialized")
        except Exception as e:
            logger.warning(f"Agent '{name}' not loaded: {e}")
            self.agents[name].status = AgentStatus.ERROR

    async def _load_agent_module(self, name: str):
        """Dynamically load agent module."""
        try:
            import importlib
            module = importlib.import_module(f"agents.{name}.agent")
            return module.Agent()
        except ModuleNotFoundError:
            return None

    def get_status(self) -> Dict[str, Any]:
        """Return orchestrator and all agent statuses."""
        return {
            "orchestrator": "running" if self.running else "stopped",
            "queue_size": self.task_queue.qsize(),
            "agents": {
                name: {
                    "status": info.status.value,
                    "tasks_completed": info.tasks_completed,
                    "tasks_failed": info.tasks_failed,
                    "last_active": info.last_active.isoformat() if info.last_active else None,
                }
                for name, info in self.agents.items()
            },
        }
