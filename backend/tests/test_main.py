"""
NEXORA — Backend Test Suite
Created by: Iwa Permana | Trustora Digital
"""
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch


# ─── Fixtures ─────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def app():
    """Create test FastAPI app."""
    import os
    os.environ.setdefault("ENVIRONMENT", "test")
    os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only")
    os.environ.setdefault("DATABASE_URL", "postgresql://nexora:test@localhost:5432/nexora_test")
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("TELEMETRY_ENABLED", "false")

    from app.main import app
    return app


@pytest.fixture
async def client(app):
    """Async test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac


@pytest.fixture
async def auth_headers(client):
    """Get auth headers for authenticated tests."""
    response = await client.post("/api/v1/auth/login", json={
        "email": "admin@nexora.local",
        "password": "ChangeMe123!",
    })
    token = response.json().get("access_token", "")
    return {"Authorization": f"Bearer {token}"}


# ─── Health Tests ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_endpoint(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "nexora-backend"
    assert data["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_root_endpoint(client):
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "NEXORA"


# ─── Auth Tests ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_login_success(client):
    response = await client.post("/api/v1/auth/login", json={
        "email": "admin@nexora.local",
        "password": "ChangeMe123!",
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    response = await client.post("/api/v1/auth/login", json={
        "email": "admin@nexora.local",
        "password": "wrongpassword",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_register_new_user(client):
    response = await client.post("/api/v1/auth/register", json={
        "email": "testuser@example.com",
        "password": "TestPass123!",
        "name": "Test User",
        "organization_name": "Test Org",
    })
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data


@pytest.mark.asyncio
async def test_register_weak_password(client):
    response = await client.post("/api/v1/auth/register", json={
        "email": "testuser2@example.com",
        "password": "weak",
        "name": "Test User",
    })
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_get_me_authenticated(client, auth_headers):
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "user_id" in data
    assert "roles" in data


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 403


# ─── Agents Tests ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_agents(client):
    response = await client.get("/api/v1/agents/")
    assert response.status_code == 200
    data = response.json()
    assert "agents" in data
    assert len(data["agents"]) == 12


@pytest.mark.asyncio
async def test_agent_names(client):
    response = await client.get("/api/v1/agents/")
    agents = {a["name"] for a in response.json()["agents"]}
    expected = {
        "commander", "coding", "devops", "cybersecurity",
        "seo", "browser", "business", "social",
        "memory", "monitoring", "selfrepair", "voice"
    }
    assert agents == expected


@pytest.mark.asyncio
async def test_get_agent_status(client):
    response = await client.get("/api/v1/agents/coding/status")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "coding"
    assert "status" in data


@pytest.mark.asyncio
async def test_get_invalid_agent(client):
    response = await client.get("/api/v1/agents/invalid-agent/status")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_submit_task_sync(client):
    with patch("app.api.v1.endpoints.agents._execute_agent_task") as mock_exec:
        mock_exec.return_value = {"status": "success", "result": "test"}
        response = await client.post("/api/v1/agents/task", json={
            "agent": "coding",
            "action": "write_code",
            "payload": {"specification": "Hello world"},
            "async_mode": False,
        })
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["agent"] == "coding"


# ─── Workflow Tests ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_workflows(client):
    response = await client.get("/api/v1/workflows/")
    assert response.status_code == 200
    data = response.json()
    assert "workflows" in data


@pytest.mark.asyncio
async def test_create_workflow(client):
    response = await client.post("/api/v1/workflows/", json={
        "name": "Test Workflow",
        "description": "Test",
        "definition": {
            "steps": [
                {"agent": "coding", "action": "write_code", "payload": {}}
            ]
        },
    })
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["name"] == "Test Workflow"


@pytest.mark.asyncio
async def test_list_workflow_templates(client):
    response = await client.get("/api/v1/workflows/templates/")
    assert response.status_code == 200
    data = response.json()
    assert "templates" in data
    assert len(data["templates"]) > 0


# ─── Memory Tests ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_memory_endpoints_exist(client):
    # Just verify endpoints return something (memory backends may not be connected in test)
    response = await client.post("/api/v1/memory/search", json={
        "query": "test query",
        "limit": 5
    })
    assert response.status_code in (200, 500)  # 500 if Qdrant not connected


# ─── Monitoring Tests ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_monitoring_health(client):
    response = await client.get("/api/v1/monitoring/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "services" in data


@pytest.mark.asyncio
async def test_monitoring_dashboard(client):
    response = await client.get("/api/v1/monitoring/dashboard")
    assert response.status_code == 200


# ─── Plugin Tests ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_plugin_marketplace(client):
    response = await client.get("/api/v1/plugins/marketplace")
    assert response.status_code == 200
    data = response.json()
    assert "plugins" in data
    assert len(data["plugins"]) > 0


# ─── Cloud Tests ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cloud_status(client):
    response = await client.get("/api/v1/cloud/status")
    assert response.status_code == 200
    data = response.json()
    assert "connected" in data


@pytest.mark.asyncio
async def test_cloud_connect_no_consent(client):
    response = await client.post("/api/v1/cloud/connect", json={
        "email": "test@example.com",
        "organization": "Test Org",
        "consent_telemetry": False,
        "consent_privacy_policy": False,
    })
    assert response.status_code == 400


# ─── Telemetry Tests ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_telemetry_status(client):
    response = await client.get("/api/v1/telemetry/status")
    assert response.status_code == 200
    data = response.json()
    assert "enabled" in data
    assert "data_collected" in data
    assert "data_never_collected" in data


@pytest.mark.asyncio
async def test_telemetry_opt_out(client):
    response = await client.post("/api/v1/telemetry/opt-out", json={
        "instance_id": "test-instance-id",
        "reason": "testing",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "opted_out"


# ─── Agent Unit Tests ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_commander_agent_direct():
    from agents.commander.agent import CommanderAgent
    agent = CommanderAgent()
    result = await agent.execute("write code for a REST API", {})
    assert result["status"] == "planned"
    assert "plan" in result
    assert "thought_chain" in result


@pytest.mark.asyncio
async def test_commander_agent_routing():
    from agents.commander.agent import CommanderAgent
    agent = CommanderAgent()
    assert agent._select_agent("write code") == "coding"
    assert agent._select_agent("deploy to kubernetes") == "devops"
    assert agent._select_agent("scan for vulnerabilities") == "cybersecurity"
    assert agent._select_agent("post to instagram") == "social"
    assert agent._select_agent("search for keywords") == "seo"
    assert agent._select_agent("navigate to website") == "browser"
    assert agent._select_agent("remember this context") == "memory"
    assert agent._select_agent("check system health") == "monitoring"
    assert agent._select_agent("repair the service") == "selfrepair"


@pytest.mark.asyncio
async def test_seo_schema_generation():
    from agents.seo.agent import SEOAgent
    agent = SEOAgent()
    result = await agent.generate_schema({
        "type": "Organization",
        "data": {"name": "NEXORA", "url": "https://nexora.ai"}
    })
    assert result["status"] == "success"
    assert "json_ld" in result
    assert "html_snippet" in result


@pytest.mark.asyncio
async def test_seo_sitemap_generation():
    from agents.seo.agent import SEOAgent
    agent = SEOAgent()
    result = await agent.generate_sitemap({
        "base_url": "https://nexora.ai",
        "urls": ["/", "/about", "/features", "/pricing"]
    })
    assert result["status"] == "success"
    assert "sitemap_xml" in result
    assert result["url_count"] == 4
    assert "<?xml" in result["sitemap_xml"]


@pytest.mark.asyncio
async def test_business_financial_model():
    from agents.business.agent import BusinessAgent
    agent = BusinessAgent()
    result = await agent.financial_model({
        "current_revenue": 100000,
        "growth_rate": 0.20,
        "years": 3,
        "current_costs": 60000,
    })
    assert result["status"] == "success"
    assert len(result["projections"]) == 3
    assert result["projections"][0]["year"] == 1
    assert result["projections"][0]["revenue"] > 100000


@pytest.mark.asyncio
async def test_business_kpi_tracker():
    from agents.business.agent import BusinessAgent
    agent = BusinessAgent()
    result = await agent.kpi_tracker({
        "kpis": [
            {"name": "Revenue", "target": 100000, "actual": 95000},
            {"name": "Users",   "target": 1000,   "actual": 500},
        ]
    })
    assert result["status"] == "success"
    assert "Revenue" in result["kpis"]
    assert result["kpis"]["Revenue"]["achievement_percent"] == 95.0
    assert result["kpis"]["Revenue"]["status"] == "on_track"
    assert result["kpis"]["Users"]["status"] == "off_track"


@pytest.mark.asyncio
async def test_selfrepair_health_check():
    from agents.selfrepair.agent import SelfRepairAgent
    agent = SelfRepairAgent()
    result = await agent.full_health_check({})
    assert "overall_health" in result
    assert "services" in result
    assert "checked_at" in result


@pytest.mark.asyncio
async def test_selfrepair_disk_check():
    from agents.selfrepair.agent import SelfRepairAgent
    agent = SelfRepairAgent()
    result = await agent.check_disk_space({})
    assert result["status"] == "success"


@pytest.mark.asyncio
async def test_selfrepair_memory_check():
    from agents.selfrepair.agent import SelfRepairAgent
    agent = SelfRepairAgent()
    result = await agent.check_memory({})
    assert result["status"] == "success"
    assert "percent" in result


# ─── Security Tests ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_cybersec_schema_check():
    """Ensure cybersecurity agent exists and has correct actions."""
    from agents.cybersecurity.agent import CyberSecurityAgent
    agent = CyberSecurityAgent()
    assert hasattr(agent, "execute")
    assert hasattr(agent, "vulnerability_scan")
    assert hasattr(agent, "security_audit")
    assert hasattr(agent, "incident_response")


@pytest.mark.asyncio
async def test_plugin_sdk_verification():
    """Test plugin integrity verification."""
    from plugins.sdk.base import PluginRegistry, NexoraPlugin, PluginManifest, PluginCategory
    registry = PluginRegistry()

    class BadPlugin(NexoraPlugin):
        # Missing manifest
        async def on_install(self, ctx): pass
        async def on_uninstall(self, ctx): pass
        async def execute(self, action, payload, ctx): return {}

    bad_plugin = BadPlugin()
    assert not registry._verify_plugin(bad_plugin)


@pytest.mark.asyncio
async def test_telemetry_never_collects_personal_data():
    """Ensure telemetry payload never contains personal data."""
    from app.services.telemetry.collector import TelemetryCollector
    collector = TelemetryCollector()
    payload = collector._build_payload()

    # These fields must NOT be in payload
    forbidden_fields = ["email", "username", "password", "chat", "message", "file", "credential"]
    for field in forbidden_fields:
        assert field not in payload, f"Telemetry payload contains forbidden field: {field}"

    # These fields must be present
    assert "instance_id" in payload
    assert "version" in payload
    assert "deployment_type" in payload
