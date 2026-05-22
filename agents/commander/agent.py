"""
NEXORA — Commander Agent
Primary orchestration agent: planning, routing, reasoning.
Created by: Iwa Permana | Trustora Digital
"""
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("nexora.agent.commander")


class ReasoningStep(str, Enum):
    ANALYZE = "analyze"
    PLAN = "plan"
    DELEGATE = "delegate"
    REFLECT = "reflect"
    CRITIQUE = "critique"
    EXECUTE = "execute"
    VERIFY = "verify"


@dataclass
class ThoughtChain:
    """Recursive reasoning chain untuk autonomous planning."""
    step: ReasoningStep
    thought: str
    confidence: float
    sub_thoughts: List["ThoughtChain"] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ExecutionPlan:
    """Structured execution plan dari Commander."""
    goal: str
    steps: List[Dict[str, Any]]
    estimated_time: int  # seconds
    required_agents: List[str]
    confidence: float
    created_at: datetime = field(default_factory=datetime.utcnow)


class CommanderAgent:
    """
    Commander Agent — otak utama NEXORA.

    Bertanggung jawab untuk:
    - Menerima goal/intent dari user
    - Recursive planning dan task decomposition
    - Delegasi ke agent yang tepat
    - Self-critique dan reflection loop
    - Monitoring hasil eksekusi
    """

    AGENT_CAPABILITIES = {
        "coding": ["write_code", "debug", "refactor", "test", "review_code", "git"],
        "devops": ["deploy", "docker", "kubernetes", "terraform", "ci_cd", "infrastructure"],
        "cybersecurity": ["scan", "audit_security", "monitor_threats", "firewall", "pentest"],
        "seo": ["keyword_research", "on_page_seo", "backlink", "content_strategy", "crawl"],
        "browser": ["navigate", "scrape", "fill_form", "screenshot", "extract_data"],
        "business": ["analyze_data", "generate_report", "crm", "forecast", "dashboard"],
        "social": ["post_content", "schedule_post", "analyze_engagement", "auto_reply"],
        "memory": ["store", "retrieve", "search_knowledge", "update_context"],
        "monitoring": ["check_health", "analyze_metrics", "send_alert", "log_event"],
        "selfrepair": ["detect_issue", "auto_fix", "restart_service", "rollback"],
        "voice": ["transcribe", "text_to_speech", "voice_command"],
    }

    def __init__(self):
        self.active_plans: Dict[str, ExecutionPlan] = {}
        self.thought_history: List[ThoughtChain] = []

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Main entry point for Commander agent."""
        logger.info(f"Commander received: {action}")

        # Recursive reasoning
        thought_chain = await self._reason(action, payload)

        # Generate execution plan
        plan = await self._plan(action, payload, thought_chain)

        # Self-critique
        critiqued_plan = await self._critique(plan)

        # Return plan for orchestrator to execute
        return {
            "status": "planned",
            "plan": {
                "goal": critiqued_plan.goal,
                "steps": critiqued_plan.steps,
                "required_agents": critiqued_plan.required_agents,
                "confidence": critiqued_plan.confidence,
            },
            "thought_chain": self._serialize_thoughts(thought_chain),
        }

    async def _reason(self, goal: str, context: Dict[str, Any]) -> ThoughtChain:
        """
        Recursive reasoning engine.
        Multi-step thinking sebelum membuat plan.
        """
        # Step 1: Analyze goal
        analysis = ThoughtChain(
            step=ReasoningStep.ANALYZE,
            thought=f"Analyzing goal: '{goal}'. Context keys: {list(context.keys())}",
            confidence=0.9,
        )

        # Step 2: Break down into sub-problems
        sub_problems = self._decompose_goal(goal)
        for problem in sub_problems:
            analysis.sub_thoughts.append(
                ThoughtChain(
                    step=ReasoningStep.PLAN,
                    thought=f"Sub-problem identified: {problem}",
                    confidence=0.85,
                )
            )

        # Step 3: Reflect
        reflection = ThoughtChain(
            step=ReasoningStep.REFLECT,
            thought=f"Reflection: {len(sub_problems)} sub-problems identified. "
                    f"Required agents: {self._identify_agents(goal)}",
            confidence=0.88,
        )
        analysis.sub_thoughts.append(reflection)

        self.thought_history.append(analysis)
        return analysis

    async def _plan(
        self,
        goal: str,
        context: Dict[str, Any],
        thought_chain: ThoughtChain,
    ) -> ExecutionPlan:
        """Generate structured execution plan."""
        required_agents = self._identify_agents(goal)
        steps = self._generate_steps(goal, required_agents)

        return ExecutionPlan(
            goal=goal,
            steps=steps,
            estimated_time=len(steps) * 30,
            required_agents=required_agents,
            confidence=thought_chain.confidence,
        )

    async def _critique(self, plan: ExecutionPlan) -> ExecutionPlan:
        """
        Self-critique engine: review plan sebelum eksekusi.
        Identifikasi potential issues dan improve.
        """
        issues = []

        # Check agent availability
        for agent in plan.required_agents:
            if agent not in self.AGENT_CAPABILITIES:
                issues.append(f"Unknown agent: {agent}")

        # Check step completeness
        if len(plan.steps) == 0:
            issues.append("Plan has no steps")
            plan.steps = [{"action": "clarify_goal", "agent": "commander"}]

        # Adjust confidence based on issues
        if issues:
            plan.confidence *= 0.8
            logger.warning(f"Plan critique found {len(issues)} issues: {issues}")
        else:
            logger.info(f"Plan critique passed. Confidence: {plan.confidence:.2f}")

        return plan

    def _decompose_goal(self, goal: str) -> List[str]:
        """Break a goal into sub-problems."""
        # Simple decomposition based on keywords
        sub_problems = [f"Understand: {goal}"]

        keywords = {
            "and": lambda g: g.split(" and "),
            "then": lambda g: g.split(" then "),
        }

        for keyword, splitter in keywords.items():
            if keyword in goal.lower():
                parts = splitter(goal.lower())
                sub_problems.extend([f"Task: {p.strip()}" for p in parts])

        sub_problems.append(f"Verify: {goal}")
        return sub_problems

    def _identify_agents(self, goal: str) -> List[str]:
        """Identify which agents are needed for the goal."""
        goal_lower = goal.lower()
        required = []

        for agent, capabilities in self.AGENT_CAPABILITIES.items():
            if any(cap.replace("_", " ") in goal_lower for cap in capabilities):
                required.append(agent)

        if not required:
            required = ["commander"]

        return required

    def _generate_steps(
        self, goal: str, agents: List[str]
    ) -> List[Dict[str, Any]]:
        """Generate ordered execution steps."""
        steps = []

        # Memory: store goal context
        steps.append({
            "step": 1,
            "agent": "memory",
            "action": "store_context",
            "description": f"Store goal context: {goal[:100]}",
        })

        # Agent-specific steps
        for i, agent in enumerate(agents, start=2):
            steps.append({
                "step": i,
                "agent": agent,
                "action": f"execute_{agent}_task",
                "description": f"Execute {agent} agent for: {goal[:50]}",
                "depends_on": [i - 1],
            })

        # Verification step
        steps.append({
            "step": len(steps) + 1,
            "agent": "commander",
            "action": "verify_results",
            "description": "Verify all agent results meet goal requirements",
            "depends_on": [len(steps)],
        })

        return steps

    def _serialize_thoughts(self, thought: ThoughtChain) -> Dict[str, Any]:
        """Serialize thought chain to dict."""
        return {
            "step": thought.step.value,
            "thought": thought.thought,
            "confidence": thought.confidence,
            "timestamp": thought.timestamp.isoformat(),
            "sub_thoughts": [
                self._serialize_thoughts(st) for st in thought.sub_thoughts
            ],
        }


# Module-level agent instance
class Agent:
    def __init__(self):
        self._commander = CommanderAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._commander.execute(action, payload)
