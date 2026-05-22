"""
NEXORA — Workflow Scheduler
Cron-based and event-driven workflow scheduling.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import re

logger = logging.getLogger("nexora.workflow.scheduler")


@dataclass
class ScheduledJob:
    job_id: str
    workflow_id: str
    cron: str             # "0 9 * * 1" = every Monday 9am
    timezone: str = "Asia/Jakarta"
    is_active: bool = True
    input_data: Dict[str, Any] = field(default_factory=dict)
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    fail_count: int = 0


class WorkflowScheduler:
    """
    Cron-based workflow scheduler.

    Supports:
    - Standard 5-field cron expressions
    - Timezone-aware scheduling
    - Missed run detection
    - Job enable/disable
    - Run history tracking

    Cron format: minute hour day month weekday
    Examples:
      "0 9 * * 1"    = Every Monday at 09:00
      "0 */6 * * *"  = Every 6 hours
      "*/15 * * * *" = Every 15 minutes
      "0 8 1 * *"    = First day of month at 08:00
    """

    CHECK_INTERVAL = 60  # Check every 60 seconds

    def __init__(self):
        self._jobs: Dict[str, ScheduledJob] = {}
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._hooks: Dict[str, List[Callable]] = {}

    async def start(self) -> None:
        """Start the scheduler loop."""
        self._running = True
        self._task = asyncio.create_task(self._scheduler_loop())
        logger.info("Workflow scheduler started")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        logger.info("Workflow scheduler stopped")

    def add_job(self, job: ScheduledJob) -> None:
        """Add a scheduled workflow job."""
        job.next_run = self._next_run(job.cron)
        self._jobs[job.job_id] = job
        logger.info(f"Job scheduled: {job.workflow_id} | cron={job.cron} | next={job.next_run}")

    def remove_job(self, job_id: str) -> bool:
        """Remove a scheduled job."""
        if job_id in self._jobs:
            del self._jobs[job_id]
            logger.info(f"Job removed: {job_id}")
            return True
        return False

    def enable_job(self, job_id: str) -> bool:
        """Enable a paused job."""
        if job_id in self._jobs:
            self._jobs[job_id].is_active = True
            self._jobs[job_id].next_run = self._next_run(self._jobs[job_id].cron)
            return True
        return False

    def disable_job(self, job_id: str) -> bool:
        """Disable a job without removing it."""
        if job_id in self._jobs:
            self._jobs[job_id].is_active = False
            return True
        return False

    def list_jobs(self) -> List[Dict[str, Any]]:
        """List all scheduled jobs."""
        return [
            {
                "job_id":      j.job_id,
                "workflow_id": j.workflow_id,
                "cron":        j.cron,
                "timezone":    j.timezone,
                "is_active":   j.is_active,
                "last_run":    j.last_run.isoformat() if j.last_run else None,
                "next_run":    j.next_run.isoformat() if j.next_run else None,
                "run_count":   j.run_count,
                "fail_count":  j.fail_count,
            }
            for j in self._jobs.values()
        ]

    def on_job_run(self, handler: Callable) -> None:
        """Register handler called before each job runs."""
        self._hooks.setdefault("before_run", []).append(handler)

    def on_job_complete(self, handler: Callable) -> None:
        """Register handler called after each job completes."""
        self._hooks.setdefault("after_run", []).append(handler)

    # ─── Internal ─────────────────────────────────────────────

    async def _scheduler_loop(self) -> None:
        """Main scheduler tick loop."""
        while self._running:
            try:
                now = datetime.utcnow()
                due_jobs = [
                    j for j in self._jobs.values()
                    if j.is_active
                    and j.next_run is not None
                    and j.next_run <= now
                ]

                for job in due_jobs:
                    asyncio.create_task(self._trigger_job(job))

            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")

            await asyncio.sleep(self.CHECK_INTERVAL)

    async def _trigger_job(self, job: ScheduledJob) -> None:
        """Trigger a workflow job."""
        logger.info(f"Triggering scheduled job: {job.job_id} ({job.workflow_id})")

        # Update schedule before running to avoid double-trigger
        job.last_run = datetime.utcnow()
        job.next_run = self._next_run(job.cron)
        job.run_count += 1

        # Before-run hooks
        for hook in self._hooks.get("before_run", []):
            try:
                await hook(job)
            except Exception as e:
                logger.error(f"before_run hook error: {e}")

        # Execute workflow
        try:
            from workflows.engine.executor import workflow_engine

            # Find workflow definition (in production, load from DB)
            definition = await self._load_workflow(job.workflow_id)
            if definition:
                run = await workflow_engine.execute(definition, job.input_data)
                logger.info(f"Job triggered successfully: {job.job_id} → run={run.run_id}")

                # After-run hooks
                for hook in self._hooks.get("after_run", []):
                    try:
                        await hook(job, run)
                    except Exception as e:
                        logger.error(f"after_run hook error: {e}")
            else:
                logger.error(f"Workflow not found: {job.workflow_id}")
                job.fail_count += 1

        except Exception as e:
            logger.error(f"Job execution failed: {job.job_id} — {e}")
            job.fail_count += 1

    async def _load_workflow(self, workflow_id: str):
        """Load workflow definition from database."""
        # In production, query PostgreSQL for workflow definition
        # Fallback to built-in templates
        from workflows.engine.executor import (
            build_social_auto_post_workflow,
            build_security_scan_workflow,
            build_seo_weekly_workflow,
        )
        templates = {
            "social-auto-post":    build_social_auto_post_workflow,
            "security-daily-scan": build_security_scan_workflow,
            "seo-weekly-audit":    build_seo_weekly_workflow,
        }
        builder = templates.get(workflow_id)
        return builder() if builder else None

    def _next_run(self, cron: str) -> Optional[datetime]:
        """Calculate next run time for a cron expression."""
        try:
            from croniter import croniter
            return croniter(cron, datetime.utcnow()).get_next(datetime)
        except ImportError:
            # Fallback without croniter: run in 1 hour
            from datetime import timedelta
            return datetime.utcnow() + timedelta(hours=1)
        except Exception as e:
            logger.error(f"Invalid cron expression '{cron}': {e}")
            return None


# ─── Default scheduled jobs ───────────────────────────────────

DEFAULT_JOBS = [
    ScheduledJob(
        job_id="daily-security-scan",
        workflow_id="security-daily-scan",
        cron="0 2 * * *",             # Every day at 02:00 UTC
        timezone="UTC",
        is_active=True,
    ),
    ScheduledJob(
        job_id="weekly-seo-audit",
        workflow_id="seo-weekly-audit",
        cron="0 8 * * 1",             # Every Monday at 08:00
        timezone="Asia/Jakarta",
        is_active=True,
        input_data={"country": "ID"},
    ),
    ScheduledJob(
        job_id="selfrepair-monitor",
        workflow_id="selfrepair-continuous",
        cron="*/5 * * * *",           # Every 5 minutes
        timezone="UTC",
        is_active=True,
    ),
]


# ─── Singleton ────────────────────────────────────────────────
scheduler = WorkflowScheduler()
