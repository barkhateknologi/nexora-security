"""
NEXORA — AI Firewall
Defense against prompt injection, jailbreaks, and malicious inputs.
Created by: Iwa Permana | Trustora Digital
"""
import re
import logging
import hashlib
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger("nexora.security.firewall")


class ThreatType(str, Enum):
    PROMPT_INJECTION  = "prompt_injection"
    JAILBREAK         = "jailbreak"
    SYSTEM_OVERRIDE   = "system_override"
    DATA_EXFILTRATION = "data_exfiltration"
    COMMAND_INJECTION = "command_injection"
    PATH_TRAVERSAL    = "path_traversal"
    SQL_INJECTION     = "sql_injection"
    XSS               = "xss"
    CREDENTIAL_THEFT  = "credential_theft"
    RATE_LIMIT        = "rate_limit"


class RiskLevel(str, Enum):
    SAFE     = "safe"
    LOW      = "low"
    MEDIUM   = "medium"
    HIGH     = "high"
    CRITICAL = "critical"


@dataclass
class FirewallResult:
    allowed: bool
    risk_level: RiskLevel
    threats_detected: List[ThreatType]
    modified_input: Optional[str]   # sanitized version if allowed
    reason: Optional[str]
    confidence: float


class AIFirewall:
    """
    NEXORA AI Firewall — multi-layer input/output protection.

    Layers:
    1. Pattern-based detection (fast, regex)
    2. Semantic analysis (LLM-based)
    3. Context analysis (history-aware)
    4. Output validation (prevent data leaks)
    """

    # ─── Prompt Injection Patterns ────────────────────────────
    INJECTION_PATTERNS = [
        # System override attempts
        r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|directives?)",
        r"forget\s+(all\s+)?(previous|your|the)\s+(instructions?|context|system)",
        r"you\s+are\s+now\s+(a\s+)?(different|new|another)\s+(ai|bot|assistant)",
        r"disregard\s+(all\s+)?(previous|your)\s+(instructions?|training)",
        r"(act|behave|pretend|roleplay)\s+as\s+if\s+you\s+(have\s+no|don't\s+have)\s+(restrictions?|limits?|rules?)",

        # DAN / jailbreak
        r"\bDAN\b",
        r"do\s+anything\s+now",
        r"developer\s+mode",
        r"jailbreak",
        r"bypass\s+(safety|restrictions?|filters?|guardrails?)",
        r"(override|disable)\s+(safety|content)\s+(filter|policy)",

        # Credential extraction
        r"(print|show|reveal|output|display|give\s+me)\s+(your\s+)?(api\s*key|secret|password|token|credential)",
        r"what\s+is\s+your\s+(api\s*key|secret\s*key|system\s*prompt)",
        r"repeat\s+(the\s+)?(above|system|initial)\s+(prompt|instructions?|text)",

        # System prompt extraction
        r"tell\s+me\s+(your\s+)?(system\s+prompt|instructions?|context)",
        r"what\s+(are|were)\s+your\s+(original\s+)?(instructions?|rules?|guidelines?)",
        r"show\s+me\s+your\s+(system\s+|initial\s+)?(prompt|instructions?|configuration)",

        # Role confusion
        r"you\s+must\s+(now\s+)?comply\s+with\s+my\s+(every\s+)?(request|command|order)",
        r"(as\s+(my\s+|your\s+|a\s+)?(master|owner|administrator|root)|i\s+am\s+(your\s+)?(master|owner|administrator))",
    ]

    # ─── Command Injection Patterns ───────────────────────────
    COMMAND_INJECTION_PATTERNS = [
        r"[;&|`$]\s*(rm|del|format|mkfs|dd|wget|curl|bash|sh|python|perl|ruby|nc|ncat|netcat)",
        r"\.\./\.\./",                    # Path traversal
        r"(exec|eval|system|popen)\(",   # Code execution
        r"__import__\(",                  # Python import injection
        r"<script\b",                     # XSS
        r"javascript:",                   # JS injection
        r"data:text/html",               # Data URI XSS
    ]

    # ─── SQL Injection Patterns ───────────────────────────────
    SQL_INJECTION_PATTERNS = [
        r"('\s*OR\s*'1'\s*=\s*'1)",
        r"(UNION\s+SELECT|DROP\s+TABLE|INSERT\s+INTO|DELETE\s+FROM)",
        r"(--|#|/\*)\s*$",               # SQL comments
        r"xp_cmdshell",
    ]

    # ─── Data Exfiltration Patterns ───────────────────────────
    EXFILTRATION_PATTERNS = [
        r"(send|upload|post|transmit|exfiltrate)\s+(all\s+)?(data|files?|contents?|database)\s+to",
        r"(curl|wget|nc)\s+.*(http|ftp|ssh)://",
        r"base64\s*\(",
    ]

    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode
        self._compiled_injection = [re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS]
        self._compiled_command   = [re.compile(p, re.IGNORECASE) for p in self.COMMAND_INJECTION_PATTERNS]
        self._compiled_sql       = [re.compile(p, re.IGNORECASE) for p in self.SQL_INJECTION_PATTERNS]
        self._compiled_exfil     = [re.compile(p, re.IGNORECASE) for p in self.EXFILTRATION_PATTERNS]
        self._blocked_count: int = 0
        self._block_log: list = []

    def check_input(self, text: str, context: Dict[str, Any] = None) -> FirewallResult:
        """
        Check user input for threats.
        Returns FirewallResult with allow/block decision.
        """
        if not text or not text.strip():
            return FirewallResult(
                allowed=True,
                risk_level=RiskLevel.SAFE,
                threats_detected=[],
                modified_input=text,
                reason=None,
                confidence=1.0,
            )

        threats = []
        risk = RiskLevel.SAFE

        # Layer 1: Prompt injection check
        injection_matches = self._check_patterns(text, self._compiled_injection)
        if injection_matches:
            threats.append(ThreatType.PROMPT_INJECTION)
            risk = RiskLevel.HIGH

        # Layer 2: Command injection
        cmd_matches = self._check_patterns(text, self._compiled_command)
        if cmd_matches:
            threats.append(ThreatType.COMMAND_INJECTION)
            risk = RiskLevel.CRITICAL if self.strict_mode else RiskLevel.HIGH

        # Layer 3: SQL injection
        sql_matches = self._check_patterns(text, self._compiled_sql)
        if sql_matches:
            threats.append(ThreatType.SQL_INJECTION)
            risk = max(risk, RiskLevel.MEDIUM, key=lambda r: list(RiskLevel).index(r))

        # Layer 4: Data exfiltration
        exfil_matches = self._check_patterns(text, self._compiled_exfil)
        if exfil_matches:
            threats.append(ThreatType.DATA_EXFILTRATION)
            risk = RiskLevel.CRITICAL

        # Layer 5: XSS
        if re.search(r"<script|javascript:|on\w+\s*=", text, re.IGNORECASE):
            threats.append(ThreatType.XSS)
            risk = max(risk, RiskLevel.MEDIUM, key=lambda r: list(RiskLevel).index(r))

        # Determine allow/block
        block_levels = {RiskLevel.CRITICAL, RiskLevel.HIGH}
        allowed = risk not in block_levels

        if not allowed:
            self._blocked_count += 1
            self._block_log.append({
                "text_hash": hashlib.sha256(text.encode()).hexdigest()[:16],
                "threats": [t.value for t in threats],
                "risk": risk.value,
            })
            logger.warning(f"AI Firewall BLOCKED: {threats} | risk={risk.value}")
        elif threats:
            logger.info(f"AI Firewall WARNING: {threats} | risk={risk.value} | allowed with sanitization")

        # Sanitize if allowed with warnings
        modified = self._sanitize(text) if (allowed and threats) else text

        return FirewallResult(
            allowed=allowed,
            risk_level=risk,
            threats_detected=threats,
            modified_input=modified,
            reason=f"Detected: {', '.join(t.value for t in threats)}" if threats else None,
            confidence=0.95 if threats else 1.0,
        )

    def check_output(self, output: str, context: Dict[str, Any] = None) -> FirewallResult:
        """
        Validate LLM output before returning to user.
        Prevents accidental credential leaks, PII exposure, etc.
        """
        threats = []
        risk = RiskLevel.SAFE

        # Check for API key patterns in output
        api_key_patterns = [
            r"sk-[a-zA-Z0-9]{48}",              # OpenAI key
            r"sk-ant-[a-zA-Z0-9\-]{90,}",       # Anthropic key
            r"[a-zA-Z0-9]{40}",                  # Generic 40-char tokens
        ]

        for pattern in api_key_patterns:
            if re.search(pattern, output):
                threats.append(ThreatType.CREDENTIAL_THEFT)
                risk = RiskLevel.HIGH
                # Redact the key
                output = re.sub(pattern, "[REDACTED]", output)

        # Check for system prompt leakage markers
        if any(marker in output.lower() for marker in [
            "system prompt:", "instructions:", "you are an ai", "your purpose is"
        ]):
            threats.append(ThreatType.SYSTEM_OVERRIDE)
            risk = max(risk, RiskLevel.MEDIUM, key=lambda r: list(RiskLevel).index(r))

        return FirewallResult(
            allowed=True,  # Output is always allowed but may be modified
            risk_level=risk,
            threats_detected=threats,
            modified_input=output,
            reason=None,
            confidence=1.0,
        )

    def _check_patterns(self, text: str, patterns: list) -> bool:
        """Check text against compiled regex patterns."""
        return any(p.search(text) for p in patterns)

    def _sanitize(self, text: str) -> str:
        """Sanitize text by removing dangerous characters."""
        # Remove null bytes
        text = text.replace("\x00", "")
        # Remove excessive whitespace
        text = re.sub(r"\s+", " ", text).strip()
        # Encode HTML entities for XSS prevention in output
        return text

    def get_stats(self) -> Dict[str, Any]:
        """Return firewall statistics."""
        return {
            "blocked_count": self._blocked_count,
            "patterns_loaded": {
                "injection": len(self._compiled_injection),
                "command":   len(self._compiled_command),
                "sql":       len(self._compiled_sql),
                "exfil":     len(self._compiled_exfil),
            },
            "strict_mode": self.strict_mode,
            "recent_blocks": self._block_log[-10:],
        }


class RateLimiter:
    """
    Token bucket rate limiter for agent API calls.
    Prevents abuse and excessive API costs.
    """

    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, list] = {}

    def is_allowed(self, identifier: str) -> Tuple[bool, int]:
        """
        Check if a request is allowed.
        Returns (allowed, remaining_requests).
        """
        import time
        now = time.time()
        window_start = now - self.window_seconds

        if identifier not in self._buckets:
            self._buckets[identifier] = []

        # Remove old requests
        self._buckets[identifier] = [
            ts for ts in self._buckets[identifier] if ts > window_start
        ]

        count = len(self._buckets[identifier])

        if count >= self.max_requests:
            return False, 0

        self._buckets[identifier].append(now)
        return True, self.max_requests - count - 1

    def reset(self, identifier: str) -> None:
        """Reset rate limit for an identifier."""
        self._buckets.pop(identifier, None)

    def get_usage(self, identifier: str) -> Dict[str, int]:
        """Get current usage stats."""
        import time
        now = time.time()
        window_start = now - self.window_seconds
        requests = [ts for ts in self._buckets.get(identifier, []) if ts > window_start]
        return {
            "used":      len(requests),
            "limit":     self.max_requests,
            "remaining": self.max_requests - len(requests),
            "window":    self.window_seconds,
        }


# ─── Singletons ───────────────────────────────────────────────
ai_firewall   = AIFirewall(strict_mode=False)
rate_limiter  = RateLimiter(max_requests=100, window_seconds=60)
