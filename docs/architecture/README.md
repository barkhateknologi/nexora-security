# NEXORA Architecture Guide
> Created by: Iwa Permana | Trustora Digital

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          NEXORA PLATFORM                             │
│                                                                       │
│  ┌──────────────┐   ┌──────────────────┐   ┌─────────────────────┐ │
│  │  COMMUNITY   │   │      CLOUD       │   │     ENTERPRISE      │ │
│  │  Open-source │   │  Managed SaaS    │   │   On-prem/Hybrid    │ │
│  │  Self-hosted │   │  GPU · Sync      │   │  SSO·RBAC·SIEM·Audit│ │
│  └──────────────┘   └──────────────────┘   └─────────────────────┘ │
│                                                                       │
├─────────────────────────────────────────────────────────────────────┤
│                        USER INTERFACE LAYER                           │
│   Next.js 15 + React + TypeScript + TailwindCSS + Framer Motion     │
│   WebSocket real-time updates · Three.js 3D visualization           │
├─────────────────────────────────────────────────────────────────────┤
│                        API GATEWAY LAYER                              │
│   Nginx · Rate limiting · SSL/TLS · Load balancing                  │
│   FastAPI (REST + WebSocket + GraphQL)                               │
├─────────────────────────────────────────────────────────────────────┤
│                    ORCHESTRATION LAYER                                │
│                                                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                    COMMANDER AGENT                            │  │
│   │          Recursive planning · Self-critique · Routing        │  │
│   └──────────┬───────────────────────────────────────────────────┘  │
│              │                                                        │
│   ┌──────────▼───────────────────────────────────────────────────┐  │
│   │                   AGENT NETWORK (12 agents)                   │  │
│   │  Coding · DevOps · CyberSec · SEO · Browser · Business       │  │
│   │  Social · Memory · Monitoring · Self-Repair · Voice          │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                       │
├─────────────────────────────────────────────────────────────────────┤
│                       AI REASONING ENGINE                             │
│   Recursive planning · Reflection loop · Self-critique              │
│   LangGraph · LangChain · Anthropic Claude · OpenAI · Ollama        │
├─────────────────────────────────────────────────────────────────────┤
│                         MEMORY SYSTEM                                 │
│   Qdrant (vector/semantic) · Neo4j (knowledge graph)                │
│   Redis (working/short-term) · PostgreSQL (episodic/long-term)      │
├─────────────────────────────────────────────────────────────────────┤
│                       SECURITY LAYER                                  │
│   Zero Trust · JWT/Refresh · RBAC · MFA · SSO (OIDC/SAML)         │
│   Wazuh · CrowdSec · Fail2Ban · Vault · Falco · AI Firewall        │
├─────────────────────────────────────────────────────────────────────┤
│                      INFRASTRUCTURE LAYER                             │
│   Docker · Kubernetes · Terraform · GitHub Actions                  │
│   Prometheus · Grafana · Loki · Jaeger · AlertManager               │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow

### Task Execution Flow
```
User Input
    │
    ▼
API Gateway (Nginx)
    │
    ▼
FastAPI Backend (/api/v1/agents/task)
    │
    ▼
AgentOrchestrator
    │── Priority Queue
    │── Worker Pool (4 concurrent)
    │
    ▼
Commander Agent (if routing needed)
    │── Recursive reasoning
    │── Intent analysis
    │── Agent selection
    │
    ▼
Target Agent (e.g. Coding Agent)
    │── LLM call (Anthropic/OpenAI/Ollama)
    │── Tool execution (sandbox)
    │── Result validation
    │
    ▼
Memory Agent (context storage)
    │── Qdrant (semantic)
    │── Neo4j (entities)
    │── Redis (working)
    │
    ▼
Response → User (REST or WebSocket)
    │
    ▼
Monitoring Agent (metrics + audit)
```

---

## Agent Communication Protocol

Agents communicate via the orchestrator using a standardized interface:

```python
# Every agent implements:
class Agent:
    async def execute(self, action: str, payload: Dict) -> Dict:
        # action: what to do
        # payload: input data
        # returns: {"status": "success|error", ...result}
        pass
```

Agents can call each other through the orchestrator (never directly), ensuring:
- Permission checking (plugin permissions model)
- Rate limiting per agent
- Audit logging
- Retry on failure

---

## Memory Architecture

```
Short-term (Redis)          Working memory · Session context
    │                       TTL: 1 hour · Fast access
    │
    ▼
Long-term Semantic (Qdrant) Semantic search · Embeddings
    │                       Persistent · Similarity search
    │
    ▼
Knowledge Graph (Neo4j)     Entity relationships
    │                       Domain knowledge · Graph traversal
    │
    ▼
Episodic (PostgreSQL)       Time-stamped experiences
                            GDPR-compliant deletion
```

**Memory Consolidation:**  
The Memory Agent runs a consolidation process (similar to hippocampal consolidation during sleep) that promotes important short-term memories to long-term storage based on importance scores.

---

## Security Architecture

### Zero Trust Model
- Every API request authenticated and authorized
- No implicit trust between services
- Mutual TLS for service-to-service (production)

### Authentication Flow
```
Client → Login (email+password+MFA)
       → JWT (30min) + Refresh (30 days)
       → Bearer token on every request
       → RBAC check per endpoint
       → Audit log every action
```

### SSO Flow (Enterprise)
```
Client → /auth/sso/callback?provider=okta
       → Exchange code → tokens
       → Get userinfo from provider
       → Find/create NEXORA user
       → Issue NEXORA JWT
```

### Threat Detection Pipeline
```
Incoming Traffic
    │
    ▼
CrowdSec (IP reputation)
    │
    ▼
Nginx (rate limiting + WAF rules)
    │
    ▼
Fail2Ban (brute force protection)
    │
    ▼
Application (JWT validation + RBAC)
    │
    ▼
Wazuh (runtime anomaly detection)
    │
    ▼
Falco (container security)
    │
    ▼
CyberSecurity Agent (AI threat analysis)
    │
    ▼
Auto-incident-response (block IP, alert team)
```

---

## Plugin Architecture

```
Plugin SDK (plugins/sdk/base.py)
    │
    ├── NexoraPlugin (abstract base)
    │   ├── on_install(), on_uninstall()
    │   ├── execute(action, payload, ctx)
    │   └── Permission-checked helpers
    │
    ├── PluginManifest (metadata + permissions)
    │
    └── PluginRegistry
        ├── Permission grant system
        ├── Sandbox execution (timeout: 60s)
        ├── Integrity verification
        └── Lifecycle management
```

**Plugin Permissions:**
- `NETWORK` — HTTP/WebSocket calls
- `FILESYSTEM` — local file read/write
- `SHELL` — execute commands (dangerous)
- `DATABASE` — DB read/write
- `AGENTS` — call other agents
- `MEMORY` — read/write memory
- `SOCIAL` — social media APIs
- `NOTIFICATIONS` — send alerts

---

## Telemetry Design (Privacy-First)

```
Installation
    │
    ├── Prompt: "Connect to Nexora Cloud?" [y/N]
    │
    ├── If YES:
    │   ├── Show what data will be collected (full disclosure)
    │   ├── Require explicit consent checkbox
    │   └── Generate instance_id (UUID, anonymous)
    │
    └── Telemetry ONLY sends:
        ✓ instance_id (UUID)
        ✓ nexora version
        ✓ deployment_type
        ✓ crash type + module (no stack trace)
        ✓ performance metrics (aggregated)
        ✓ plugin_id usage (anonymous count)
        
        ✗ NEVER: chat content, files, credentials,
                 IP address, user identity
```

---

## Database Schema Summary

| Table | Purpose |
|-------|---------|
| `organizations` | Multi-tenant orgs |
| `users` | User accounts + SSO |
| `teams` + `team_members` | Team management |
| `agent_tasks` | Task queue + results |
| `workflows` + `workflow_runs` | Workflow DAG execution |
| `episodic_memories` | Long-term AI memory |
| `plugins` + `installed_plugins` | Plugin registry |
| `social_accounts` + `scheduled_posts` | Social media |
| `audit_logs` | GDPR-compliant audit (partitioned) |
| `security_events` | SIEM events |
| `cloud_instances` | Multi-instance registry |
| `ai_usage_logs` | Token + cost tracking |

---

## Scalability

### Horizontal Scaling
- Backend: multiple FastAPI workers (Kubernetes HPA)
- Agents: run as separate pods, scale independently
- Memory: Qdrant cluster mode
- Queue: Redis Cluster

### Vertical Scaling
- GPU nodes for AI inference (g4dn.xlarge on AWS)
- Ollama with GPU acceleration
- vLLM for high-throughput inference

### Caching Strategy
- Redis: session cache, working memory, rate limit counters
- CDN: static frontend assets
- Prometheus: metrics (15s scrape interval)

---

*NEXORA Architecture v1.0.0 — Trustora Digital © 2025*
