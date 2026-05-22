"""
NEXORA — Coding Agent
Autonomous code generation, debugging, refactoring, testing.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import subprocess
import tempfile
import os
from typing import Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger("nexora.agent.coding")


@dataclass
class CodeResult:
    code: str
    language: str
    tests: Optional[str]
    documentation: Optional[str]
    lint_score: float
    test_passed: bool


class CodingAgent:
    """
    Coding Agent — autonomous software development.

    Capabilities:
    - Generate code from natural language specifications
    - Debug existing code
    - Refactor untuk performance/readability
    - Write unit tests
    - Code review dan quality analysis
    - Git operations
    - Multi-language support: Python, TypeScript, Go, Rust, etc.
    """

    SUPPORTED_LANGUAGES = [
        "python", "typescript", "javascript", "go",
        "rust", "java", "kotlin", "swift", "bash",
    ]

    SECURE_EXEC_TIMEOUT = 30  # seconds
    SANDBOX_ENABLED = True

    def __init__(self):
        self._llm_client = None  # Lazy-loaded

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Main dispatch method."""
        actions = {
            "write_code": self.write_code,
            "debug": self.debug_code,
            "refactor": self.refactor_code,
            "test": self.write_tests,
            "review_code": self.review_code,
            "explain_code": self.explain_code,
        }

        handler = actions.get(action, self.write_code)
        return await handler(payload)

    async def write_code(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate code from specification."""
        spec = payload.get("specification", "")
        language = payload.get("language", "python")
        include_tests = payload.get("include_tests", True)

        logger.info(f"Writing {language} code for: {spec[:80]}")

        # Build LLM prompt
        prompt = self._build_coding_prompt(spec, language)

        # Call AI provider
        code = await self._call_llm(prompt)

        # Run linting
        lint_score = await self._lint_code(code, language)

        # Generate tests if requested
        tests = None
        if include_tests:
            tests = await self._generate_tests(code, language)

        # Run tests in sandbox
        test_passed = False
        if tests:
            test_passed = await self._run_tests_sandbox(code, tests, language)

        return {
            "status": "success",
            "code": code,
            "language": language,
            "tests": tests,
            "lint_score": lint_score,
            "test_passed": test_passed,
        }

    async def debug_code(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Debug existing code and fix issues."""
        code = payload.get("code", "")
        error = payload.get("error", "")
        language = payload.get("language", "python")

        logger.info(f"Debugging {language} code. Error: {error[:100]}")

        prompt = f"""Debug this {language} code and fix the issue.

Error: {error}

Code:
```{language}
{code}
```

Return ONLY the fixed code, no explanation."""

        fixed_code = await self._call_llm(prompt)
        lint_score = await self._lint_code(fixed_code, language)

        return {
            "status": "success",
            "original_code": code,
            "fixed_code": fixed_code,
            "error_addressed": error,
            "lint_score": lint_score,
        }

    async def refactor_code(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Refactor code for performance and readability."""
        code = payload.get("code", "")
        goal = payload.get("goal", "improve readability and performance")
        language = payload.get("language", "python")

        prompt = f"""Refactor this {language} code. Goal: {goal}

```{language}
{code}
```

Return ONLY the refactored code."""

        refactored = await self._call_llm(prompt)
        lint_score = await self._lint_code(refactored, language)

        return {
            "status": "success",
            "original": code,
            "refactored": refactored,
            "lint_score": lint_score,
        }

    async def write_tests(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Write unit tests for given code."""
        code = payload.get("code", "")
        language = payload.get("language", "python")
        framework = payload.get("framework", "pytest" if language == "python" else "jest")

        tests = await self._generate_tests(code, language, framework)
        passed = await self._run_tests_sandbox(code, tests, language)

        return {
            "status": "success",
            "tests": tests,
            "framework": framework,
            "tests_passed": passed,
        }

    async def review_code(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Code review: security, performance, style."""
        code = payload.get("code", "")
        language = payload.get("language", "python")

        prompt = f"""Review this {language} code for:
1. Security vulnerabilities
2. Performance issues
3. Code style and best practices
4. Potential bugs

```{language}
{code}
```

Respond in JSON format:
{{
  "security_issues": [...],
  "performance_issues": [...],
  "style_issues": [...],
  "bugs": [...],
  "score": 0-100,
  "summary": "..."
}}"""

        review_json = await self._call_llm(prompt)

        return {
            "status": "success",
            "review": review_json,
            "language": language,
        }

    async def explain_code(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Explain what code does in plain language."""
        code = payload.get("code", "")
        language = payload.get("language", "python")
        detail_level = payload.get("detail", "medium")  # simple/medium/detailed

        prompt = f"""Explain this {language} code at a {detail_level} level:

```{language}
{code}
```"""

        explanation = await self._call_llm(prompt)
        return {"status": "success", "explanation": explanation}

    def _build_coding_prompt(self, spec: str, language: str) -> str:
        return f"""You are an expert {language} developer.
Write production-grade {language} code for the following specification:

{spec}

Requirements:
- Follow {language} best practices and idioms
- Include proper error handling
- Add type hints/annotations where appropriate
- Write clean, readable code with minimal comments
- Return ONLY the code, no markdown fences"""

    async def _call_llm(self, prompt: str) -> str:
        """Call the configured LLM provider."""
        try:
            # Try Anthropic first
            import anthropic
            from app.core.config import settings

            if settings.ANTHROPIC_API_KEY:
                client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                message = await client.messages.create(
                    model="claude-opus-4-5",
                    max_tokens=4096,
                    messages=[{"role": "user", "content": prompt}],
                )
                return message.content[0].text

        except Exception as e:
            logger.debug(f"Anthropic call failed: {e}")

        try:
            # Fallback to Ollama (local)
            import httpx
            from app.core.config import settings

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{settings.OLLAMA_URL}/api/generate",
                    json={"model": settings.OLLAMA_DEFAULT_MODEL, "prompt": prompt, "stream": False},
                    timeout=60.0,
                )
                return response.json().get("response", "")

        except Exception as e:
            logger.error(f"All LLM providers failed: {e}")
            return "# LLM provider unavailable\npass"

    async def _lint_code(self, code: str, language: str) -> float:
        """Run linter and return score 0-100."""
        if language == "python":
            return await self._lint_python(code)
        return 75.0  # Default score for other languages

    async def _lint_python(self, code: str) -> float:
        """Lint Python code with flake8."""
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".py", mode="w", delete=False
            ) as f:
                f.write(code)
                tmp_path = f.name

            result = subprocess.run(
                ["python", "-m", "flake8", "--count", tmp_path],
                capture_output=True, text=True, timeout=10
            )

            os.unlink(tmp_path)

            # Parse error count
            lines = result.stdout.strip().split("\n")
            try:
                error_count = int(lines[-1]) if lines[-1].isdigit() else 0
            except (ValueError, IndexError):
                error_count = 0

            # Convert to score
            score = max(0.0, 100.0 - (error_count * 5))
            return score

        except Exception:
            return 70.0

    async def _generate_tests(
        self, code: str, language: str, framework: str = "pytest"
    ) -> str:
        """Generate unit tests for the given code."""
        prompt = f"""Write comprehensive {framework} tests for this {language} code:

```{language}
{code}
```

Return ONLY the test code."""

        return await self._call_llm(prompt)

    async def _run_tests_sandbox(
        self, code: str, tests: str, language: str
    ) -> bool:
        """
        Run tests in isolated sandbox (Docker or subprocess).
        SECURITY: Never run user code without sandboxing.
        """
        if not self.SANDBOX_ENABLED:
            logger.warning("Sandbox disabled — skipping test execution")
            return False

        if language == "python":
            return await self._run_python_sandbox(code, tests)
        return False

    async def _run_python_sandbox(self, code: str, tests: str) -> bool:
        """Run Python tests in a temporary directory with timeout."""
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                # Write source file
                with open(os.path.join(tmpdir, "module.py"), "w") as f:
                    f.write(code)

                # Write test file
                with open(os.path.join(tmpdir, "test_module.py"), "w") as f:
                    f.write(tests)

                # Run pytest with strict timeout
                result = await asyncio.wait_for(
                    asyncio.create_subprocess_exec(
                        "python", "-m", "pytest",
                        os.path.join(tmpdir, "test_module.py"),
                        "-v", "--tb=short",
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                        cwd=tmpdir,
                    ),
                    timeout=self.SECURE_EXEC_TIMEOUT,
                )

                stdout, stderr = await result.communicate()
                passed = result.returncode == 0
                logger.info(f"Tests {'passed' if passed else 'failed'}")
                return passed

        except asyncio.TimeoutError:
            logger.warning(f"Test execution timed out after {self.SECURE_EXEC_TIMEOUT}s")
            return False
        except Exception as e:
            logger.error(f"Test sandbox error: {e}")
            return False


class Agent:
    def __init__(self):
        self._agent = CodingAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
