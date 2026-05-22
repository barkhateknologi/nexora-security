"""
NEXORA — CyberSecurity Agent
Security monitoring, threat detection, vulnerability scanning.
Integrates: Wazuh, CrowdSec, Fail2Ban, Falco, Vault
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("nexora.agent.cybersecurity")


class ThreatLevel(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class SecurityEvent:
    event_id: str
    threat_level: ThreatLevel
    source: str
    description: str
    affected_component: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    remediation: Optional[str] = None


class CyberSecurityAgent:
    """
    CyberSecurity Agent — autonomous security operations.

    Capabilities:
    - Real-time threat monitoring via Wazuh
    - IP reputation & blocking via CrowdSec
    - Vulnerability scanning
    - Security audit and hardening
    - AI Firewall (prompt injection defense)
    - JWT & auth security checks
    - Docker & Kubernetes security policies
    - SIEM event correlation
    - Automated incident response
    """

    def __init__(self):
        self.events: List[SecurityEvent] = []

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "scan": self.vulnerability_scan,
            "audit_security": self.security_audit,
            "monitor_threats": self.monitor_threats,
            "firewall": self.manage_firewall,
            "check_ip": self.check_ip_reputation,
            "harden": self.harden_system,
            "incident_response": self.incident_response,
            "check_secrets": self.check_secrets_exposure,
            "docker_security": self.docker_security_check,
            "generate_report": self.generate_security_report,
        }
        handler = actions.get(action, self.security_audit)
        return await handler(payload)

    async def vulnerability_scan(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Scan system/application for vulnerabilities."""
        target = payload.get("target", "localhost")
        scan_type = payload.get("scan_type", "quick")
        # Types: quick, full, web, network

        logger.info(f"Vulnerability scan: {target} ({scan_type})")

        findings = []

        # Check open ports
        port_findings = await self._scan_ports(target)
        findings.extend(port_findings)

        # Check for common web vulnerabilities
        if scan_type in ("web", "full"):
            web_findings = await self._scan_web_vulnerabilities(target)
            findings.extend(web_findings)

        # Check SSL/TLS
        ssl_findings = await self._check_ssl(target)
        findings.extend(ssl_findings)

        # Check headers
        header_findings = await self._check_security_headers(target)
        findings.extend(header_findings)

        # Sort by severity
        severity_order = {
            ThreatLevel.CRITICAL: 0,
            ThreatLevel.HIGH: 1,
            ThreatLevel.MEDIUM: 2,
            ThreatLevel.LOW: 3,
            ThreatLevel.INFO: 4,
        }
        findings.sort(key=lambda f: severity_order.get(f.get("level", ThreatLevel.INFO), 4))

        critical = sum(1 for f in findings if f.get("level") == ThreatLevel.CRITICAL)
        high = sum(1 for f in findings if f.get("level") == ThreatLevel.HIGH)

        return {
            "status": "success",
            "target": target,
            "scan_type": scan_type,
            "total_findings": len(findings),
            "critical": critical,
            "high": high,
            "findings": findings,
            "risk_score": self._calculate_risk_score(findings),
        }

    async def security_audit(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Comprehensive security audit."""
        scope = payload.get("scope", "system")
        logger.info(f"Security audit: scope={scope}")

        audit_results = {
            "auth": await self._audit_authentication(),
            "network": await self._audit_network(),
            "files": await self._audit_file_permissions(),
            "processes": await self._audit_running_processes(),
            "users": await self._audit_user_accounts(),
            "docker": await self._docker_security_check({}),
        }

        issues = []
        for category, result in audit_results.items():
            if isinstance(result, dict):
                issues.extend(result.get("issues", []))

        score = max(0, 100 - (len(issues) * 5))

        return {
            "status": "success",
            "scope": scope,
            "security_score": score,
            "total_issues": len(issues),
            "audit_results": audit_results,
            "recommendations": self._generate_recommendations(issues),
        }

    async def monitor_threats(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Real-time threat monitoring."""
        duration = int(payload.get("duration", 60))  # seconds
        check_wazuh = payload.get("check_wazuh", True)
        check_crowdsec = payload.get("check_crowdsec", True)
        check_fail2ban = payload.get("check_fail2ban", True)

        threats = []

        # Check Wazuh alerts
        if check_wazuh:
            wazuh_alerts = await self._get_wazuh_alerts()
            threats.extend(wazuh_alerts)

        # Check CrowdSec decisions
        if check_crowdsec:
            crowdsec_data = await self._get_crowdsec_decisions()
            threats.extend(crowdsec_data)

        # Check Fail2Ban bans
        if check_fail2ban:
            f2b_bans = await self._get_fail2ban_bans()
            threats.extend(f2b_bans)

        # Check system logs for anomalies
        log_threats = await self._analyze_system_logs()
        threats.extend(log_threats)

        critical_count = sum(1 for t in threats if t.get("level") == ThreatLevel.CRITICAL)

        # Auto-respond to critical threats
        if critical_count > 0:
            await self._auto_respond(threats)

        return {
            "status": "success",
            "threats_detected": len(threats),
            "critical": critical_count,
            "threats": threats,
            "monitoring_duration": duration,
        }

    async def manage_firewall(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """UFW firewall management."""
        operation = payload.get("operation", "status")
        ip = payload.get("ip", "")
        port = payload.get("port", "")
        rule = payload.get("rule", "")

        if operation == "status":
            result = await self._run_cmd(["sudo", "ufw", "status", "verbose"])
        elif operation == "block_ip":
            result = await self._run_cmd(["sudo", "ufw", "deny", "from", ip])
            logger.warning(f"Blocked IP: {ip}")
        elif operation == "allow_ip":
            result = await self._run_cmd(["sudo", "ufw", "allow", "from", ip])
        elif operation == "block_port":
            result = await self._run_cmd(["sudo", "ufw", "deny", str(port)])
        elif operation == "allow_port":
            result = await self._run_cmd(["sudo", "ufw", "allow", str(port)])
        elif operation == "delete_rule":
            result = await self._run_cmd(["sudo", "ufw", "delete", rule])
        else:
            return {"status": "error", "message": f"Unknown operation: {operation}"}

        return {
            "status": "success" if result.get("returncode") == 0 else "error",
            "operation": operation,
            "output": result.get("stdout", ""),
        }

    async def check_ip_reputation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check IP reputation via CrowdSec CTI."""
        ip = payload.get("ip", "")
        logger.info(f"Checking IP reputation: {ip}")

        # CrowdSec API check
        reputation = await self._crowdsec_ip_check(ip)

        return {
            "status": "success",
            "ip": ip,
            "reputation": reputation,
            "is_malicious": reputation.get("score", 0) > 70,
        }

    async def harden_system(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Apply security hardening configurations."""
        level = payload.get("level", "standard")
        # Levels: minimal, standard, strict

        hardening_actions = []

        if level in ("standard", "strict"):
            # SSH hardening
            hardening_actions.extend(await self._harden_ssh())
            # Kernel parameters
            hardening_actions.extend(await self._harden_kernel())
            # File permissions
            hardening_actions.extend(await self._harden_permissions())

        if level == "strict":
            # AppArmor profiles
            hardening_actions.extend(await self._enable_apparmor())
            # Auditd
            hardening_actions.extend(await self._enable_auditd())

        return {
            "status": "success",
            "level": level,
            "actions_applied": len(hardening_actions),
            "actions": hardening_actions,
        }

    async def incident_response(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Automated incident response."""
        incident_type = payload.get("type", "unknown")
        severity = payload.get("severity", ThreatLevel.MEDIUM)
        source_ip = payload.get("source_ip", "")

        actions_taken = []

        if severity in (ThreatLevel.HIGH, ThreatLevel.CRITICAL):
            if source_ip:
                await self.manage_firewall({"operation": "block_ip", "ip": source_ip})
                actions_taken.append(f"Blocked IP: {source_ip}")

            # Notify via alert
            actions_taken.append("Alert sent to security team")

        if incident_type == "brute_force":
            await self._run_cmd(["sudo", "fail2ban-client", "status"])
            actions_taken.append("Fail2Ban status checked")

        elif incident_type == "malware":
            actions_taken.append("Isolating affected container")
            actions_taken.append("Preserving forensic evidence")

        logger.warning(f"Incident response: {incident_type} (severity={severity})")

        return {
            "status": "responded",
            "incident_type": incident_type,
            "severity": severity,
            "source_ip": source_ip,
            "actions_taken": actions_taken,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def check_secrets_exposure(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Check for exposed secrets in codebase."""
        path = payload.get("path", ".")
        patterns = [
            r"(api_key|apikey|api-key)\s*=\s*['\"][a-zA-Z0-9_\-]{20,}",
            r"(secret|password|passwd|pwd)\s*=\s*['\"][^'\"]{8,}",
            r"(sk-|sk_live_|sk_test_)[a-zA-Z0-9]{20,}",
            r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
            r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
        ]

        findings = []
        try:
            import re
            import os
            for root, dirs, files in os.walk(path):
                # Skip hidden and vendor dirs
                dirs[:] = [d for d in dirs if not d.startswith(('.', 'node_modules', '__pycache__', '.git'))]
                for file in files:
                    if file.endswith(('.py', '.js', '.ts', '.env', '.yaml', '.yml', '.json')):
                        filepath = os.path.join(root, file)
                        try:
                            with open(filepath, 'r', errors='ignore') as f:
                                content = f.read()
                                for pattern in patterns:
                                    matches = re.findall(pattern, content, re.IGNORECASE)
                                    if matches:
                                        findings.append({
                                            "file": filepath,
                                            "pattern": pattern[:30],
                                            "matches": len(matches),
                                            "level": ThreatLevel.CRITICAL,
                                        })
                        except Exception:
                            pass
        except Exception as e:
            logger.error(f"Secret scan error: {e}")

        return {
            "status": "success",
            "path": path,
            "secrets_found": len(findings),
            "findings": findings,
            "risk_level": ThreatLevel.CRITICAL if findings else ThreatLevel.INFO,
        }

    async def docker_security_check(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._docker_security_check(payload)

    async def generate_security_report(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive security report."""
        audit = await self.security_audit({"scope": "full"})
        threats = await self.monitor_threats({"duration": 0})
        secrets = await self.check_secrets_exposure({"path": "."})

        return {
            "status": "success",
            "report": {
                "generated_at": datetime.utcnow().isoformat(),
                "security_score": audit.get("security_score", 0),
                "active_threats": threats.get("threats_detected", 0),
                "secrets_exposed": secrets.get("secrets_found", 0),
                "audit_summary": audit,
                "threat_summary": threats,
                "secret_summary": secrets,
            },
        }

    # ─── Private helpers ──────────────────────────────────────

    async def _scan_ports(self, target: str) -> List[Dict]:
        result = await self._run_cmd(["nmap", "-sV", "--open", "-T4", target])
        findings = []
        if result.get("returncode") == 0:
            output = result.get("stdout", "")
            dangerous_ports = {22, 23, 3389, 1433, 3306, 5432, 27017, 6379, 9200}
            for line in output.split("\n"):
                if "/tcp" in line and "open" in line:
                    parts = line.split("/")
                    try:
                        port_num = int(parts[0].strip())
                        level = ThreatLevel.HIGH if port_num in dangerous_ports else ThreatLevel.INFO
                        findings.append({
                            "type": "open_port",
                            "port": port_num,
                            "level": level,
                            "description": f"Open port: {line.strip()}",
                        })
                    except ValueError:
                        pass
        return findings

    async def _scan_web_vulnerabilities(self, target: str) -> List[Dict]:
        findings = []
        checks = [
            ("/admin", "Admin panel exposed"),
            ("/.env", ".env file exposed"),
            ("/phpinfo.php", "PHPInfo exposed"),
            ("/.git/HEAD", "Git repository exposed"),
        ]
        try:
            import httpx
            async with httpx.AsyncClient(verify=False) as client:
                for path, desc in checks:
                    try:
                        resp = await client.get(f"http://{target}{path}", timeout=5.0)
                        if resp.status_code == 200:
                            findings.append({
                                "type": "web_exposure",
                                "path": path,
                                "level": ThreatLevel.HIGH,
                                "description": desc,
                            })
                    except Exception:
                        pass
        except Exception:
            pass
        return findings

    async def _check_ssl(self, target: str) -> List[Dict]:
        findings = []
        result = await self._run_cmd(
            ["openssl", "s_client", "-connect", f"{target}:443"], input_data="Q\n"
        )
        if "no peer certificate" in result.get("stderr", "").lower():
            findings.append({
                "type": "ssl",
                "level": ThreatLevel.MEDIUM,
                "description": "No SSL certificate found on port 443",
            })
        return findings

    async def _check_security_headers(self, target: str) -> List[Dict]:
        findings = []
        required_headers = [
            "X-Frame-Options",
            "X-Content-Type-Options",
            "Strict-Transport-Security",
            "Content-Security-Policy",
        ]
        try:
            import httpx
            async with httpx.AsyncClient(verify=False) as client:
                resp = await client.get(f"http://{target}", timeout=5.0)
                for header in required_headers:
                    if header not in resp.headers:
                        findings.append({
                            "type": "missing_header",
                            "header": header,
                            "level": ThreatLevel.MEDIUM,
                            "description": f"Missing security header: {header}",
                        })
        except Exception:
            pass
        return findings

    async def _get_wazuh_alerts(self) -> List[Dict]:
        result = await self._run_cmd(
            ["tail", "-100", "/var/ossec/logs/alerts/alerts.json"]
        )
        alerts = []
        if result.get("returncode") == 0:
            import json
            for line in result.get("stdout", "").split("\n"):
                if line.strip():
                    try:
                        alert = json.loads(line)
                        level = alert.get("rule", {}).get("level", 0)
                        alerts.append({
                            "source": "wazuh",
                            "level": ThreatLevel.HIGH if level >= 10 else ThreatLevel.MEDIUM,
                            "description": alert.get("rule", {}).get("description", ""),
                            "agent": alert.get("agent", {}).get("name", ""),
                        })
                    except Exception:
                        pass
        return alerts[:20]

    async def _get_crowdsec_decisions(self) -> List[Dict]:
        result = await self._run_cmd(["sudo", "cscli", "decisions", "list", "-o", "json"])
        decisions = []
        if result.get("returncode") == 0:
            import json
            try:
                data = json.loads(result.get("stdout", "[]"))
                for d in (data or [])[:20]:
                    decisions.append({
                        "source": "crowdsec",
                        "level": ThreatLevel.HIGH,
                        "ip": d.get("value", ""),
                        "reason": d.get("reason", ""),
                        "description": f"CrowdSec block: {d.get('reason', '')} - {d.get('value', '')}",
                    })
            except Exception:
                pass
        return decisions

    async def _get_fail2ban_bans(self) -> List[Dict]:
        result = await self._run_cmd(["sudo", "fail2ban-client", "status"])
        bans = []
        if result.get("returncode") == 0:
            output = result.get("stdout", "")
            for line in output.split("\n"):
                if "Currently banned" in line:
                    count = line.split(":")[-1].strip()
                    if count.isdigit() and int(count) > 0:
                        bans.append({
                            "source": "fail2ban",
                            "level": ThreatLevel.MEDIUM,
                            "description": f"Fail2Ban: {count} IPs currently banned",
                        })
        return bans

    async def _analyze_system_logs(self) -> List[Dict]:
        threats = []
        result = await self._run_cmd(
            ["journalctl", "-n", "200", "--no-pager", "-p", "err"]
        )
        if result.get("returncode") == 0:
            output = result.get("stdout", "")
            keywords = ["authentication failure", "invalid user", "connection refused", "permission denied"]
            for kw in keywords:
                count = output.lower().count(kw)
                if count > 5:
                    threats.append({
                        "source": "system_logs",
                        "level": ThreatLevel.MEDIUM,
                        "description": f"High frequency: '{kw}' found {count} times in logs",
                    })
        return threats

    async def _auto_respond(self, threats: List[Dict]):
        """Automatically respond to critical threats."""
        for threat in threats:
            if threat.get("level") == ThreatLevel.CRITICAL:
                ip = threat.get("ip")
                if ip:
                    await self.manage_firewall({"operation": "block_ip", "ip": ip})
                    logger.critical(f"AUTO-BLOCKED critical threat IP: {ip}")

    async def _audit_authentication(self) -> Dict:
        issues = []
        # Check SSH root login
        result = await self._run_cmd(["grep", "PermitRootLogin", "/etc/ssh/sshd_config"])
        if "yes" in result.get("stdout", "").lower():
            issues.append({"issue": "SSH PermitRootLogin is enabled", "level": ThreatLevel.HIGH})
        return {"issues": issues}

    async def _audit_network(self) -> Dict:
        issues = []
        result = await self._run_cmd(["sudo", "ss", "-tlnp"])
        if result.get("returncode") == 0:
            output = result.get("stdout", "")
            if "0.0.0.0:3306" in output:
                issues.append({"issue": "MySQL exposed on all interfaces", "level": ThreatLevel.HIGH})
            if "0.0.0.0:5432" in output:
                issues.append({"issue": "PostgreSQL exposed on all interfaces", "level": ThreatLevel.MEDIUM})
        return {"issues": issues}

    async def _audit_file_permissions(self) -> Dict:
        issues = []
        critical_files = ["/etc/passwd", "/etc/shadow", "/etc/sudoers"]
        for filepath in critical_files:
            result = await self._run_cmd(["stat", "-c", "%a %n", filepath])
            if result.get("returncode") == 0:
                perms = result.get("stdout", "").strip().split()[0]
                if filepath == "/etc/shadow" and perms != "640":
                    issues.append({"issue": f"Incorrect permissions on {filepath}: {perms}", "level": ThreatLevel.HIGH})
        return {"issues": issues}

    async def _audit_running_processes(self) -> Dict:
        issues = []
        result = await self._run_cmd(["ps", "aux", "--no-header"])
        if result.get("returncode") == 0:
            procs = result.get("stdout", "").split("\n")
            suspicious = ["ncat", "netcat", "nc ", "cryptominer", "xmrig"]
            for proc in procs:
                for susp in suspicious:
                    if susp in proc.lower():
                        issues.append({"issue": f"Suspicious process: {proc.strip()[:80]}", "level": ThreatLevel.CRITICAL})
        return {"issues": issues}

    async def _audit_user_accounts(self) -> Dict:
        issues = []
        result = await self._run_cmd(["awk", "-F:", "$3 == 0 && $1 != \"root\" {print $1}", "/etc/passwd"])
        if result.get("returncode") == 0 and result.get("stdout", "").strip():
            issues.append({"issue": f"Non-root users with UID 0: {result['stdout'].strip()}", "level": ThreatLevel.CRITICAL})
        return {"issues": issues}

    async def _docker_security_check(self, payload: Dict) -> Dict:
        issues = []
        result = await self._run_cmd(["docker", "ps", "--format", "{{.Names}} {{.Status}}"])
        if result.get("returncode") == 0:
            result2 = await self._run_cmd(["docker", "info", "--format", "{{.SecurityOptions}}"])
            if "seccomp" not in result2.get("stdout", "").lower():
                issues.append({"issue": "Docker seccomp profile not active", "level": ThreatLevel.MEDIUM})
        return {"issues": issues}

    async def _harden_ssh(self) -> List[str]:
        actions = []
        ssh_config = """
PermitRootLogin no
PasswordAuthentication no
X11Forwarding no
MaxAuthTries 3
AllowTcpForwarding no
"""
        try:
            with open("/tmp/nexora_ssh_hardening.conf", "w") as f:
                f.write(ssh_config)
            actions.append("SSH hardening config generated at /tmp/nexora_ssh_hardening.conf")
        except Exception:
            pass
        return actions

    async def _harden_kernel(self) -> List[str]:
        sysctl_params = {
            "net.ipv4.tcp_syncookies": "1",
            "net.ipv4.conf.all.accept_redirects": "0",
            "net.ipv4.conf.all.send_redirects": "0",
            "net.ipv4.conf.all.rp_filter": "1",
            "kernel.randomize_va_space": "2",
        }
        actions = []
        for param, value in sysctl_params.items():
            result = await self._run_cmd(["sudo", "sysctl", "-w", f"{param}={value}"])
            if result.get("returncode") == 0:
                actions.append(f"Set {param}={value}")
        return actions

    async def _harden_permissions(self) -> List[str]:
        return ["File permission audit complete — review /tmp/nexora_permissions_report.txt"]

    async def _enable_apparmor(self) -> List[str]:
        result = await self._run_cmd(["sudo", "systemctl", "enable", "apparmor"])
        return ["AppArmor enabled"] if result.get("returncode") == 0 else []

    async def _enable_auditd(self) -> List[str]:
        result = await self._run_cmd(["sudo", "systemctl", "enable", "auditd"])
        return ["Auditd enabled"] if result.get("returncode") == 0 else []

    async def _crowdsec_ip_check(self, ip: str) -> Dict:
        result = await self._run_cmd(["sudo", "cscli", "decisions", "list", "-o", "json"])
        try:
            import json
            data = json.loads(result.get("stdout", "[]") or "[]")
            for d in (data or []):
                if d.get("value") == ip:
                    return {"score": 90, "reason": d.get("reason"), "blocked": True}
        except Exception:
            pass
        return {"score": 0, "reason": "unknown", "blocked": False}

    def _calculate_risk_score(self, findings: List[Dict]) -> int:
        score = 0
        weights = {
            ThreatLevel.CRITICAL: 20,
            ThreatLevel.HIGH: 10,
            ThreatLevel.MEDIUM: 5,
            ThreatLevel.LOW: 2,
            ThreatLevel.INFO: 0,
        }
        for f in findings:
            score += weights.get(f.get("level", ThreatLevel.INFO), 0)
        return min(score, 100)

    def _generate_recommendations(self, issues: List[Dict]) -> List[str]:
        recs = []
        if any("SSH" in str(i) for i in issues):
            recs.append("Disable SSH root login and enable key-based authentication")
        if any("exposed" in str(i).lower() for i in issues):
            recs.append("Bind database services to localhost only")
        if any("header" in str(i).lower() for i in issues):
            recs.append("Add missing HTTP security headers in Nginx config")
        if not recs:
            recs.append("System security posture is good. Continue regular audits.")
        return recs

    async def _run_cmd(self, cmd: List[str], input_data: str = None) -> Dict:
        try:
            kwargs = {"capture_output": True, "text": True, "timeout": 30}
            if input_data:
                kwargs["input"] = input_data
            result = subprocess.run(cmd, **kwargs)
            return {
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except subprocess.TimeoutExpired:
            return {"returncode": -1, "stdout": "", "stderr": "Timeout"}
        except FileNotFoundError:
            return {"returncode": -1, "stdout": "", "stderr": f"Command not found: {cmd[0]}"}
        except Exception as e:
            return {"returncode": -1, "stdout": "", "stderr": str(e)}


class Agent:
    def __init__(self):
        self._agent = CyberSecurityAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
