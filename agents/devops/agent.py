"""
NEXORA — DevOps Agent
Infrastructure automation: Docker, Kubernetes, Terraform, CI/CD.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import subprocess
from typing import Dict, Any, List
from pathlib import Path

logger = logging.getLogger("nexora.agent.devops")


class DevOpsAgent:
    """
    DevOps Agent — autonomous infrastructure management.

    Capabilities:
    - Docker: build, push, run, compose management
    - Kubernetes: deploy, scale, rollback, health check
    - Terraform: plan, apply, destroy infrastructure
    - CI/CD: GitHub Actions workflow generation
    - Nginx: virtual host configuration
    - SSL: Certbot certificate management
    - Service health monitoring and auto-restart
    """

    def __init__(self):
        self._kubectl_available = self._check_command("kubectl")
        self._terraform_available = self._check_command("terraform")
        self._docker_available = self._check_command("docker")

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "deploy": self.deploy_service,
            "docker": self.manage_docker,
            "kubernetes": self.manage_kubernetes,
            "terraform": self.run_terraform,
            "ci_cd": self.generate_cicd,
            "infrastructure": self.provision_infrastructure,
            "health_check": self.check_infrastructure_health,
        }
        handler = actions.get(action, self.deploy_service)
        return await handler(payload)

    async def deploy_service(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy a service using Docker Compose or Kubernetes."""
        service = payload.get("service", "")
        method = payload.get("method", "docker-compose")
        env = payload.get("environment", "production")

        logger.info(f"Deploying {service} via {method} to {env}")

        if method == "docker-compose":
            result = await self._run_command(
                ["docker", "compose", "up", "-d", "--build", service],
                cwd=payload.get("working_dir", "."),
            )
        elif method == "kubernetes":
            manifest = payload.get("manifest_path", f"k8s/{service}.yaml")
            result = await self._run_command(
                ["kubectl", "apply", "-f", manifest],
            )
        else:
            result = {"returncode": 1, "error": f"Unknown method: {method}"}

        return {
            "status": "success" if result.get("returncode") == 0 else "error",
            "service": service,
            "method": method,
            "output": result.get("stdout", ""),
            "error": result.get("stderr", ""),
        }

    async def manage_docker(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Docker management operations."""
        operation = payload.get("operation", "ps")

        operations = {
            "ps": ["docker", "ps", "--format", "json"],
            "images": ["docker", "images", "--format", "json"],
            "stats": ["docker", "stats", "--no-stream", "--format", "json"],
            "prune": ["docker", "system", "prune", "-f"],
            "logs": ["docker", "logs", payload.get("container", ""), "--tail", "100"],
        }

        cmd = operations.get(operation, ["docker", "ps"])
        result = await self._run_command(cmd)

        return {
            "status": "success" if result.get("returncode") == 0 else "error",
            "operation": operation,
            "output": result.get("stdout", ""),
        }

    async def manage_kubernetes(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Kubernetes cluster management."""
        operation = payload.get("operation", "get_pods")
        namespace = payload.get("namespace", "nexora")

        if not self._kubectl_available:
            return {"status": "error", "message": "kubectl not available"}

        operations = {
            "get_pods": ["kubectl", "get", "pods", "-n", namespace, "-o", "wide"],
            "get_services": ["kubectl", "get", "svc", "-n", namespace],
            "get_deployments": ["kubectl", "get", "deployments", "-n", namespace],
            "rollout_restart": ["kubectl", "rollout", "restart",
                                f"deployment/{payload.get('deployment', '')}", "-n", namespace],
            "scale": ["kubectl", "scale", f"deployment/{payload.get('deployment', '')}",
                      f"--replicas={payload.get('replicas', 1)}", "-n", namespace],
            "logs": ["kubectl", "logs", f"deployment/{payload.get('deployment', '')}",
                     "-n", namespace, "--tail=100"],
        }

        cmd = operations.get(operation, ["kubectl", "get", "pods"])
        result = await self._run_command(cmd)

        return {
            "status": "success" if result.get("returncode") == 0 else "error",
            "operation": operation,
            "namespace": namespace,
            "output": result.get("stdout", ""),
        }

    async def run_terraform(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Run Terraform operations."""
        operation = payload.get("operation", "plan")
        working_dir = payload.get("working_dir", "./infrastructure/terraform")

        if not self._terraform_available:
            return {"status": "error", "message": "terraform not available"}

        if operation == "plan":
            cmd = ["terraform", "plan", "-out=tfplan"]
        elif operation == "apply":
            cmd = ["terraform", "apply", "-auto-approve", "tfplan"]
        elif operation == "destroy":
            cmd = ["terraform", "destroy", "-auto-approve"]
        elif operation == "init":
            cmd = ["terraform", "init"]
        else:
            return {"status": "error", "message": f"Unknown operation: {operation}"}

        result = await self._run_command(cmd, cwd=working_dir)

        return {
            "status": "success" if result.get("returncode") == 0 else "error",
            "operation": operation,
            "output": result.get("stdout", ""),
            "error": result.get("stderr", ""),
        }

    async def generate_cicd(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate GitHub Actions CI/CD workflow."""
        project_type = payload.get("project_type", "python")
        service_name = payload.get("service_name", "nexora-service")
        registry = payload.get("registry", "ghcr.io")

        workflow = self._build_github_actions_workflow(project_type, service_name, registry)

        return {
            "status": "success",
            "workflow_yaml": workflow,
            "file_path": f".github/workflows/{service_name}-ci.yml",
        }

    def _build_github_actions_workflow(
        self, project_type: str, service_name: str, registry: str
    ) -> str:
        return f"""name: {service_name} CI/CD

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

env:
  REGISTRY: {registry}
  IMAGE_NAME: ${{{{ github.repository }}}}

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run tests
        run: pytest tests/ -v --cov=app

  build-and-push:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - name: Log in to registry
        uses: docker/login-action@v3
        with:
          registry: {registry}
          username: ${{{{ github.actor }}}}
          password: ${{{{ secrets.GITHUB_TOKEN }}}}
      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: {registry}/${{{{ github.repository }}}}:latest

  deploy:
    needs: build-and-push
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - name: Deploy to VPS
        uses: appleboy/ssh-action@v1
        with:
          host: ${{{{ secrets.VPS_HOST }}}}
          username: ${{{{ secrets.VPS_USER }}}}
          key: ${{{{ secrets.VPS_SSH_KEY }}}}
          script: |
            cd /opt/nexora
            docker compose pull
            docker compose up -d --remove-orphans
            echo "✓ {service_name} deployed"
"""

    async def check_infrastructure_health(
        self, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check health of all infrastructure components."""
        checks = {}

        # Docker
        result = await self._run_command(["docker", "info"])
        checks["docker"] = result.get("returncode") == 0

        # PostgreSQL
        result = await self._run_command(
            ["pg_isready", "-h", "localhost", "-U", "nexora"]
        )
        checks["postgresql"] = result.get("returncode") == 0

        # Redis
        result = await self._run_command(["redis-cli", "ping"])
        checks["redis"] = "PONG" in result.get("stdout", "")

        # Nginx
        result = await self._run_command(["nginx", "-t"])
        checks["nginx"] = result.get("returncode") == 0

        all_healthy = all(checks.values())

        return {
            "status": "healthy" if all_healthy else "degraded",
            "checks": checks,
            "summary": f"{sum(checks.values())}/{len(checks)} services healthy",
        }

    async def provision_infrastructure(
        self, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate Terraform/infrastructure configuration."""
        provider = payload.get("provider", "aws")
        resources = payload.get("resources", ["vpc", "ec2", "rds"])

        config = self._generate_terraform_config(provider, resources)

        return {
            "status": "success",
            "provider": provider,
            "terraform_config": config,
        }

    def _generate_terraform_config(
        self, provider: str, resources: List[str]
    ) -> str:
        return f"""# NEXORA — Terraform Configuration
# Provider: {provider}
# Generated by DevOps Agent

terraform {{
  required_providers {{
    {provider} = {{
      source  = "hashicorp/{provider}"
      version = "~> 5.0"
    }}
  }}
  backend "s3" {{
    bucket = "nexora-terraform-state"
    key    = "nexora/terraform.tfstate"
    region = "ap-southeast-1"
  }}
}}

provider "{provider}" {{
  region = var.aws_region
}}

variable "aws_region" {{
  default = "ap-southeast-1"
}}

variable "environment" {{
  default = "production"
}}

# VPC
resource "aws_vpc" "nexora" {{
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  tags = {{
    Name = "nexora-vpc-${{var.environment}}"
  }}
}}
"""

    async def _run_command(
        self, cmd: List[str], cwd: str = None, timeout: int = 60
    ) -> Dict[str, Any]:
        """Run a system command with timeout."""
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
            return {
                "returncode": proc.returncode,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
            }
        except asyncio.TimeoutError:
            return {"returncode": -1, "error": f"Command timed out: {' '.join(cmd)}"}
        except FileNotFoundError:
            return {"returncode": -1, "error": f"Command not found: {cmd[0]}"}
        except Exception as e:
            return {"returncode": -1, "error": str(e)}

    def _check_command(self, cmd: str) -> bool:
        """Check if a command is available in PATH."""
        try:
            subprocess.run([cmd, "--version"], capture_output=True, timeout=5)
            return True
        except Exception:
            return False


class Agent:
    def __init__(self):
        self._agent = DevOpsAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
