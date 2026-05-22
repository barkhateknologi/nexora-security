"""
NEXORA — Workflow Engine
DAG-based workflow execution with parallel steps, retry, and scheduling.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import uuid
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("nexora.workflow.engine")


class StepStatus(str, Enum):
    PENDING   = "pending"
    RUNNING   = "running"
    COMPLETED = "completed"
    FAILED    = "failed"
    SKIPPED   = "skipped"
    RETRYING  = "retrying"


class WorkflowStatus(str, Enum):
    QUEUED    = "queued"
    RUNNING   = "running"
    COMPLETED = "completed"
    FAILED    = "failed"
    CANCELLED = "cancelled"
    PAUSED    = "paused"


@dataclass
class WorkflowStep:
    id: str
    name: str
    agent: str
    action: str
    payload: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)   # step IDs
    condition: Optional[str] = None                        # Python expression
    timeout: int = 300
    retry: int = 0
    max_retries: int = 3
    on_failure: str = "fail"                               # fail | skip | continue
    status: StepStatus = StepStatus.PENDING
    result: Optional[Dict] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str = ""
    steps: List[WorkflowStep] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    on_success: Optional[Dict] = None   # notification config
    on_failure: Optional[Dict] = None
    timeout: int = 3600                  # global timeout seconds


@dataclass
class WorkflowRun:
    run_id: str
    workflow_id: str
    definition: WorkflowDefinition
    input: Dict[str, Any] = field(default_factory=dict)
    status: WorkflowStatus = WorkflowStatus.QUEUED
    context: Dict[str, Any] = field(default_factory=dict)
    logs: List[str] = field(default_factory=list)
    steps_completed: int = 0
    steps_total: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class WorkflowEngine:
    """
    NEXORA Workflow Engine — DAG-based automation.

    Features:
    - Directed Acyclic Graph (DAG) step execution
    - Parallel step execution where possible
    - Dependency resolution
    - Conditional branching
    - Variable passing between steps
    - Retry with backoff
    - Global timeout
    - On-success / on-failure notifications
    - Live progress via WebSocket
    """

    def __init__(self):
        self._active_runs: Dict[str, WorkflowRun] = {}
        self._run_tasks: Dict[str, asyncio.Task] = {}

    async def execute(self, definition: WorkflowDefinition, input_data: Dict = None) -> WorkflowRun:
        """Start a workflow run."""
        run_id = str(uuid.uuid4())
        run = WorkflowRun(
            run_id=run_id,
            workflow_id=definition.id,
            definition=definition,
            input=input_data or {},
            steps_total=len(definition.steps),
            context={**definition.variables, **(input_data or {})},
        )

        self._active_runs[run_id] = run

        # Start execution in background
        task = asyncio.create_task(self._run_workflow(run))
        self._run_tasks[run_id] = task

        logger.info(f"Workflow started: {definition.name} (run={run_id})")
        return run

    async def cancel(self, run_id: str) -> bool:
        """Cancel a running workflow."""
        task = self._run_tasks.get(run_id)
        if task and not task.done():
            task.cancel()
            run = self._active_runs.get(run_id)
            if run:
                run.status = WorkflowStatus.CANCELLED
                run.completed_at = datetime.utcnow()
            logger.info(f"Workflow cancelled: {run_id}")
            return True
        return False

    def get_run(self, run_id: str) -> Optional[WorkflowRun]:
        return self._active_runs.get(run_id)

    def list_active(self) -> List[WorkflowRun]:
        return [r for r in self._active_runs.values() if r.status == WorkflowStatus.RUNNING]

    # ─── Private execution engine ─────────────────────────────

    async def _run_workflow(self, run: WorkflowRun) -> None:
        """Main workflow execution loop."""
        run.status = WorkflowStatus.RUNNING
        run.started_at = datetime.utcnow()
        self._log(run, f"▶ Workflow started: {run.definition.name}")

        try:
            await asyncio.wait_for(
                self._execute_dag(run),
                timeout=run.definition.timeout,
            )
            run.status = WorkflowStatus.COMPLETED
            run.completed_at = datetime.utcnow()
            self._log(run, f"✓ Workflow completed in {self._duration(run)}s")

            # On-success hook
            if run.definition.on_success:
                await self._notify(run, "success")

        except asyncio.TimeoutError:
            run.status = WorkflowStatus.FAILED
            run.error = f"Global timeout exceeded ({run.definition.timeout}s)"
            run.completed_at = datetime.utcnow()
            self._log(run, f"✗ {run.error}", level="error")
            await self._notify(run, "failure")

        except asyncio.CancelledError:
            run.status = WorkflowStatus.CANCELLED
            run.completed_at = datetime.utcnow()
            self._log(run, "✗ Workflow cancelled")
            raise

        except Exception as e:
            run.status = WorkflowStatus.FAILED
            run.error = str(e)
            run.completed_at = datetime.utcnow()
            self._log(run, f"✗ Workflow failed: {e}", level="error")
            logger.exception(f"Workflow {run.run_id} error")
            await self._notify(run, "failure")

    async def _execute_dag(self, run: WorkflowRun) -> None:
        """Execute steps in DAG order, running independent steps in parallel."""
        steps = {s.id: s for s in run.definition.steps}
        completed: Set[str] = set()
        failed: Set[str] = set()

        while len(completed) + len(failed) < len(steps):
            # Find steps ready to run (all dependencies met)
            ready = [
                s for s in steps.values()
                if s.status == StepStatus.PENDING
                and all(dep in completed for dep in s.depends_on)
                and not any(dep in failed for dep in s.depends_on)
            ]

            # Check for blocked steps (dependencies failed)
            blocked = [
                s for s in steps.values()
                if s.status == StepStatus.PENDING
                and any(dep in failed for dep in s.depends_on)
            ]

            for step in blocked:
                if step.on_failure == "skip":
                    step.status = StepStatus.SKIPPED
                    completed.add(step.id)
                    self._log(run, f"⏭ Step skipped (dependency failed): {step.name}")
                elif step.on_failure == "continue":
                    step.depends_on = [d for d in step.depends_on if d not in failed]
                    # Will be picked up in next iteration
                else:
                    step.status = StepStatus.FAILED
                    failed.add(step.id)
                    self._log(run, f"✗ Step blocked (dependency failed): {step.name}", level="error")

            if not ready:
                if any(s.status == StepStatus.RUNNING for s in steps.values()):
                    await asyncio.sleep(0.5)
                    continue
                # Deadlock check
                pending = [s for s in steps.values() if s.status == StepStatus.PENDING]
                if pending:
                    raise RuntimeError(f"Workflow deadlock: {[s.name for s in pending]}")
                break

            # Check conditions
            executable = []
            for step in ready:
                if step.condition:
                    if not self._eval_condition(step.condition, run.context):
                        step.status = StepStatus.SKIPPED
                        completed.add(step.id)
                        self._log(run, f"⏭ Step condition not met, skipped: {step.name}")
                        continue
                executable.append(step)

            if not executable:
                await asyncio.sleep(0.1)
                continue

            # Execute ready steps in parallel
            tasks = [
                asyncio.create_task(self._execute_step(step, run))
                for step in executable
            ]

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for step, result in zip(executable, results):
                if isinstance(result, Exception):
                    failed.add(step.id)
                elif step.status == StepStatus.COMPLETED:
                    completed.add(step.id)
                    run.steps_completed += 1
                else:
                    failed.add(step.id)

            # Check if any non-recoverable failure
            critical_failures = [
                s for s in steps.values()
                if s.status == StepStatus.FAILED and s.on_failure == "fail"
            ]
            if critical_failures:
                names = [s.name for s in critical_failures]
                raise RuntimeError(f"Critical step(s) failed: {names}")

    async def _execute_step(self, step: WorkflowStep, run: WorkflowRun) -> None:
        """Execute a single workflow step."""
        step.status = StepStatus.RUNNING
        step.started_at = datetime.utcnow()
        self._log(run, f"▶ Step: {step.name} [{step.agent}:{step.action}]")

        # Resolve payload variables
        payload = self._resolve_variables(step.payload, run.context)

        while True:
            try:
                result = await asyncio.wait_for(
                    self._call_agent(step.agent, step.action, payload),
                    timeout=step.timeout,
                )

                step.result = result
                step.status = StepStatus.COMPLETED
                step.completed_at = datetime.utcnow()
                duration = (step.completed_at - step.started_at).total_seconds()
                self._log(run, f"✓ Step completed: {step.name} ({duration:.1f}s)")

                # Store result in context for downstream steps
                run.context[f"step_{step.id}_result"] = result
                run.context[f"step_{step.name}_result"] = result

                # Extract named outputs
                if "output" in result:
                    run.context[f"{step.name}.output"] = result["output"]

                return

            except asyncio.TimeoutError:
                error_msg = f"Step timeout ({step.timeout}s)"
                if step.retry < step.max_retries:
                    step.retry += 1
                    step.status = StepStatus.RETRYING
                    backoff = min(2 ** step.retry, 30)
                    self._log(run, f"↻ Retry {step.retry}/{step.max_retries}: {step.name} (wait {backoff}s)")
                    await asyncio.sleep(backoff)
                else:
                    step.status = StepStatus.FAILED
                    step.error = error_msg
                    step.completed_at = datetime.utcnow()
                    self._log(run, f"✗ Step failed: {step.name} — {error_msg}", level="error")
                    raise RuntimeError(error_msg)

            except Exception as e:
                error_msg = str(e)
                if step.retry < step.max_retries:
                    step.retry += 1
                    step.status = StepStatus.RETRYING
                    backoff = min(2 ** step.retry, 30)
                    self._log(run, f"↻ Retry {step.retry}/{step.max_retries}: {step.name} — {error_msg}")
                    await asyncio.sleep(backoff)
                else:
                    step.status = StepStatus.FAILED
                    step.error = error_msg
                    step.completed_at = datetime.utcnow()
                    self._log(run, f"✗ Step failed: {step.name} — {error_msg}", level="error")
                    if step.on_failure == "fail":
                        raise
                    return

    async def _call_agent(self, agent: str, action: str, payload: Dict) -> Dict:
        """Call an agent via the agent module."""
        import importlib
        module = importlib.import_module(f"agents.{agent}.agent")
        agent_obj = module.Agent()
        return await agent_obj.execute(action, payload)

    def _resolve_variables(self, payload: Dict, context: Dict) -> Dict:
        """Replace {{variable}} placeholders in payload values."""
        import re

        def resolve_value(val):
            if isinstance(val, str):
                def replacer(m):
                    key = m.group(1).strip()
                    return str(context.get(key, m.group(0)))
                return re.sub(r"\{\{(.+?)\}\}", replacer, val)
            elif isinstance(val, dict):
                return {k: resolve_value(v) for k, v in val.items()}
            elif isinstance(val, list):
                return [resolve_value(item) for item in val]
            return val

        return resolve_value(payload)

    def _eval_condition(self, condition: str, context: Dict) -> bool:
        """Safely evaluate a step condition expression."""
        try:
            # Whitelist safe builtins
            safe_globals = {
                "__builtins__": {},
                "len": len, "str": str, "int": int, "float": float,
                "bool": bool, "list": list, "dict": dict,
            }
            return bool(eval(condition, safe_globals, context))  # noqa: S307
        except Exception as e:
            logger.warning(f"Condition eval error: {condition!r} — {e}")
            return False

    def _log(self, run: WorkflowRun, message: str, level: str = "info") -> None:
        ts = datetime.utcnow().strftime("%H:%M:%S")
        entry = f"[{ts}] {message}"
        run.logs.append(entry)
        getattr(logger, level)(f"[{run.run_id[:8]}] {message}")

    def _duration(self, run: WorkflowRun) -> float:
        if run.started_at and run.completed_at:
            return round((run.completed_at - run.started_at).total_seconds(), 2)
        return 0.0

    async def _notify(self, run: WorkflowRun, event: str) -> None:
        """Send workflow completion notification."""
        config = run.definition.on_success if event == "success" else run.definition.on_failure
        if not config:
            return

        channels = config.get("channels", [])
        message = config.get("message", f"Workflow {run.definition.name} {event}")

        for channel in channels:
            try:
                if channel == "telegram":
                    await self._notify_telegram(message, run)
                elif channel == "monitoring":
                    from agents.monitoring.agent import Agent
                    await Agent().execute("send_alert", {
                        "name": f"Workflow {event}",
                        "severity": "info" if event == "success" else "warning",
                        "message": message,
                    })
            except Exception as e:
                logger.error(f"Notification failed ({channel}): {e}")

    async def _notify_telegram(self, message: str, run: WorkflowRun) -> None:
        try:
            import httpx
            from app.core.config import settings
            if not settings.TELEGRAM_BOT_TOKEN:
                return
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={"chat_id": "@nexora_alerts", "text": message},
                )
        except Exception:
            pass


# ─── Built-in Workflow Templates ──────────────────────────────

def build_social_auto_post_workflow() -> WorkflowDefinition:
    """Template: Generate and post content to all social platforms."""
    return WorkflowDefinition(
        id="social-auto-post",
        name="Social Media Auto-Post",
        description="AI generates and posts content to all connected platforms",
        steps=[
            WorkflowStep(
                id="research",
                name="Trend Research",
                agent="seo",
                action="monitor_trends",
                payload={"platform": "twitter", "niche": "{{niche}}"},
                depends_on=[],
            ),
            WorkflowStep(
                id="generate_ig",
                name="Generate Instagram Content",
                agent="social",
                action="generate_content",
                payload={"topic": "{{topic}}", "platforms": ["instagram"], "language": "{{language|id}}"},
                depends_on=["research"],
            ),
            WorkflowStep(
                id="generate_tw",
                name="Generate Twitter Content",
                agent="social",
                action="generate_content",
                payload={"topic": "{{topic}}", "platforms": ["twitter"], "language": "{{language|id}}"},
                depends_on=["research"],
            ),
            WorkflowStep(
                id="generate_li",
                name="Generate LinkedIn Content",
                agent="social",
                action="generate_content",
                payload={"topic": "{{topic}}", "platforms": ["linkedin"], "language": "{{language|id}}"},
                depends_on=["research"],
            ),
            WorkflowStep(
                id="post_all",
                name="Schedule All Posts",
                agent="social",
                action="bulk_schedule",
                payload={"posts": []},   # populated from previous steps
                depends_on=["generate_ig", "generate_tw", "generate_li"],
            ),
            WorkflowStep(
                id="notify",
                name="Notify Team",
                agent="monitoring",
                action="send_alert",
                payload={
                    "name": "Social Posts Scheduled",
                    "severity": "info",
                    "message": "Content scheduled for all platforms",
                    "channels": ["telegram"],
                },
                depends_on=["post_all"],
            ),
        ],
        on_success={"channels": ["telegram"], "message": "✅ Social auto-post workflow completed"},
        on_failure={"channels": ["telegram"], "message": "❌ Social auto-post workflow failed"},
    )


def build_security_scan_workflow() -> WorkflowDefinition:
    """Template: Daily security scan and report."""
    return WorkflowDefinition(
        id="security-daily-scan",
        name="Daily Security Scan",
        description="Comprehensive daily security scan with auto-remediation",
        steps=[
            WorkflowStep(
                id="vuln_scan",
                name="Vulnerability Scan",
                agent="cybersecurity",
                action="scan",
                payload={"target": "localhost", "scan_type": "full"},
                timeout=600,
            ),
            WorkflowStep(
                id="audit",
                name="Security Audit",
                agent="cybersecurity",
                action="audit_security",
                payload={"scope": "system"},
                depends_on=["vuln_scan"],
            ),
            WorkflowStep(
                id="secrets_check",
                name="Secrets Exposure Check",
                agent="cybersecurity",
                action="check_secrets",
                payload={"path": "/opt/nexora"},
                depends_on=[],
            ),
            WorkflowStep(
                id="threat_monitor",
                name="Threat Monitoring",
                agent="cybersecurity",
                action="monitor_threats",
                payload={"duration": 60},
                depends_on=[],
            ),
            WorkflowStep(
                id="report",
                name="Generate Security Report",
                agent="cybersecurity",
                action="generate_report",
                payload={},
                depends_on=["vuln_scan", "audit", "secrets_check", "threat_monitor"],
            ),
            WorkflowStep(
                id="alert",
                name="Send Security Alert",
                agent="monitoring",
                action="send_alert",
                payload={
                    "name": "Daily Security Scan Complete",
                    "severity": "info",
                    "message": "Daily security scan finished. Check report.",
                    "channels": ["telegram"],
                },
                depends_on=["report"],
            ),
        ],
    )


def build_seo_weekly_workflow() -> WorkflowDefinition:
    """Template: Weekly SEO audit and content recommendations."""
    return WorkflowDefinition(
        id="seo-weekly-audit",
        name="Weekly SEO Audit",
        description="Weekly SEO audit with content recommendations",
        steps=[
            WorkflowStep(
                id="crawl",
                name="Crawl Site",
                agent="seo",
                action="crawl",
                payload={"url": "{{site_url}}", "max_pages": 50},
                timeout=300,
            ),
            WorkflowStep(
                id="technical",
                name="Technical SEO Check",
                agent="seo",
                action="technical_seo",
                payload={"domain": "{{domain}}"},
                depends_on=[],
            ),
            WorkflowStep(
                id="keywords",
                name="Keyword Research",
                agent="seo",
                action="keyword_research",
                payload={"topic": "{{niche}}", "country": "{{country|ID}}", "count": 30},
                depends_on=[],
            ),
            WorkflowStep(
                id="strategy",
                name="Content Strategy",
                agent="seo",
                action="content_strategy",
                payload={"topic": "{{niche}}", "months": 1, "posts_per_month": 8},
                depends_on=["keywords"],
            ),
            WorkflowStep(
                id="report",
                name="Generate Business Report",
                agent="business",
                action="generate_report",
                payload={"type": "weekly", "period": "last_7_days"},
                depends_on=["crawl", "technical", "strategy"],
            ),
        ],
    )


# ─── Singleton engine ─────────────────────────────────────────
workflow_engine = WorkflowEngine()
