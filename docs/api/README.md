# NEXORA API Documentation
> Created by: Iwa Permana | Trustora Digital  
> Base URL: `https://yourdomain.com/api/v1`  
> Interactive Docs: `https://yourdomain.com/api/docs`

---

## Authentication

All protected endpoints require a `Bearer` token in the `Authorization` header.

```
Authorization: Bearer <access_token>
```

### POST /auth/register
Register new user and organization.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "name": "John Doe",
  "organization_name": "My Company"
}
```

**Response:**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": { "id": "uuid", "email": "...", "name": "...", "roles": ["org_admin"] }
}
```

### POST /auth/login
```json
{ "email": "...", "password": "...", "mfa_code": "123456" }
```

### POST /auth/refresh
```json
{ "refresh_token": "eyJ..." }
```

### POST /auth/logout
```json
{ "refresh_token": "eyJ..." }
```

### GET /auth/me
Returns current user info.

---

## Agents

### GET /agents/
List all 12 agents and their current status.

```json
{
  "agents": [
    { "name": "commander", "status": "idle", "description": "Orchestration & planning" },
    { "name": "coding",    "status": "idle", "description": "Autonomous code generation" }
  ]
}
```

### GET /agents/{agent_name}/status
```json
{
  "name": "commander",
  "status": "idle",
  "tasks_completed": 42,
  "tasks_failed": 1,
  "last_active": "2025-01-01T12:00:00Z"
}
```

### POST /agents/task
Submit a task to a specific agent.

```json
{
  "agent": "coding",
  "action": "write_code",
  "payload": {
    "specification": "Write a Python function to sort a list of dictionaries by a key",
    "language": "python",
    "include_tests": true
  },
  "priority": 5,
  "async_mode": false
}
```

**Response:**
```json
{
  "task_id": "uuid",
  "agent": "coding",
  "action": "write_code",
  "status": "completed",
  "result": {
    "status": "success",
    "code": "def sort_dicts(data, key):\n    return sorted(data, key=lambda x: x[key])",
    "language": "python",
    "lint_score": 95.0,
    "test_passed": true
  }
}
```

### POST /agents/commander/route
Send natural language to Commander for automatic routing.

```json
{
  "intent": "Deploy the backend service to Kubernetes and monitor it",
  "context": { "environment": "production" }
}
```

---

## Agent Actions Reference

### Commander Agent
| Action | Description |
|--------|-------------|
| (any intent) | Routes to best agent automatically |

### Coding Agent
| Action | Payload Keys |
|--------|-------------|
| `write_code` | `specification`, `language`, `include_tests` |
| `debug` | `code`, `error`, `language` |
| `refactor` | `code`, `goal`, `language` |
| `test` | `code`, `language`, `framework` |
| `review_code` | `code`, `language` |
| `explain_code` | `code`, `language`, `detail` |

### DevOps Agent
| Action | Payload Keys |
|--------|-------------|
| `deploy` | `service`, `method`, `environment` |
| `docker` | `operation` (ps/images/stats/prune/logs) |
| `kubernetes` | `operation`, `namespace` |
| `terraform` | `operation` (plan/apply/destroy/init) |
| `ci_cd` | `project_type`, `service_name` |
| `health_check` | — |

### CyberSecurity Agent
| Action | Payload Keys |
|--------|-------------|
| `scan` | `target`, `scan_type` (quick/full/web/network) |
| `audit_security` | `scope` |
| `monitor_threats` | `duration` |
| `firewall` | `operation`, `ip`, `port` |
| `check_ip` | `ip` |
| `harden` | `level` (minimal/standard/strict) |
| `incident_response` | `type`, `severity`, `source_ip` |
| `check_secrets` | `path` |
| `generate_report` | — |

### SEO Agent
| Action | Payload Keys |
|--------|-------------|
| `keyword_research` | `topic`, `country`, `count`, `long_tail` |
| `on_page_seo` | `url`, `keyword` |
| `content_strategy` | `topic`, `niche`, `months`, `posts_per_month` |
| `content_brief` | `keyword`, `target_words` |
| `generate_sitemap` | `base_url`, `urls` |
| `generate_schema` | `type`, `data` |
| `technical_seo` | `domain` |
| `competitor_analysis` | `competitors`, `keyword` |

### Social Media Agent
| Action | Payload Keys |
|--------|-------------|
| `generate_content` | `topic`, `platforms`, `tone`, `language` |
| `post_content` | `platform`, `content`, `media_urls`, `hashtags` |
| `schedule_post` | `platform`, `content`, `scheduled_at`, `use_best_time` |
| `cross_post` | `content`, `platforms`, `media_urls` |
| `analyze_engagement` | `platform`, `period_days` |
| `monitor_trends` | `platform`, `location`, `niche` |
| `hashtag_research` | `topic`, `platform`, `count` |
| `bulk_schedule` | `posts: [{platform, content, scheduled_at}]` |

### Browser Agent
| Action | Payload Keys |
|--------|-------------|
| `navigate` | `url`, `wait_for`, `extract_text` |
| `scrape` | `url`, `selectors` |
| `fill_form` | `url`, `fields`, `submit` |
| `screenshot` | `url`, `full_page`, `selector` |
| `click` | `url`, `selector` |
| `extract_data` | `url`, `schema` |
| `execute_js` | `url`, `script` |
| `pdf` | `url`, `output_path` |
| `bulk_scrape` | `urls`, `selectors`, `max_concurrent` |

### Memory Agent
| Action | Payload Keys |
|--------|-------------|
| `store` | `content`, `type`, `tags`, `importance` |
| `search_knowledge` | `query`, `limit`, `min_score` |
| `update_context` | `session_id`, `key`, `value` |
| `get_context` | `session_id` |
| `store_entity` | `name`, `type`, `properties`, `relationships` |
| `get_related` | `name`, `depth`, `relationship_type` |
| `consolidate` | `session_id`, `importance_threshold` |
| `forget` | `memory_id` or `session_id` |

### Voice Agent
| Action | Payload Keys |
|--------|-------------|
| `transcribe` | `audio_base64` or `audio_url`, `language` |
| `text_to_speech` | `text`, `language`, `voice`, `speed` |
| `voice_command` | `audio_base64` or `transcript`, `language` |
| `detect_language` | `text` or `audio_base64` |
| `translate_speech` | `audio_base64`, `source_language`, `target_language` |

### Monitoring Agent
| Action | Payload Keys |
|--------|-------------|
| `check_health` | `services` (list) |
| `analyze_metrics` | `service`, `period` |
| `send_alert` | `name`, `severity`, `message`, `channels` |
| `query_prometheus` | `query`, `range` |
| `query_logs` | `query`, `limit` |
| `cost_tracking` | `period`, `provider` |
| `dashboard_data` | — |
| `anomaly_detect` | `metric`, `sensitivity` |

### Self-Repair Agent
| Action | Payload Keys |
|--------|-------------|
| `detect_issue` | — |
| `auto_fix` | — |
| `restart_service` | `service`, `force` |
| `rollback` | `service`, `version` |
| `health_check` | — |
| `start_monitoring` | `interval`, `auto_repair` |
| `clean_resources` | `aggressive` |
| `check_disk` | — |
| `check_memory` | — |
| `recover_db` | `db_type` |

---

## Workflows

### GET /workflows/
### POST /workflows/
### POST /workflows/{id}/run
### GET /workflows/{id}/runs
### GET /workflows/templates/

---

## Memory

### POST /memory/store
### POST /memory/search
### POST /memory/context
### GET /memory/context/{session_id}
### DELETE /memory/{memory_id}
### GET /memory/stats

---

## Monitoring

### GET /monitoring/health
### GET /monitoring/dashboard
### GET /monitoring/metrics?service=nexora-backend&period=1h
### POST /monitoring/alert
### GET /monitoring/uptime
### GET /monitoring/costs

---

## Plugins

### GET /plugins/marketplace
### GET /plugins/installed
### POST /plugins/{plugin_id}/execute
### GET /plugins/{plugin_id}

---

## Cloud

### POST /cloud/connect
### POST /cloud/disconnect
### GET /cloud/status
### POST /cloud/sync
### GET /cloud/marketplace/workflows

---

## Telemetry (Privacy-First)

### GET /telemetry/status
### POST /telemetry/opt-in
### POST /telemetry/opt-out
### DELETE /telemetry/data/{instance_id}  *(GDPR erasure)*

---

## WebSocket API

### WS /ws/dashboard
Real-time dashboard metrics and alerts.

Message types received:
- `connected` — initial connection
- `metrics` — system metrics (every 5s)
- `alert` — security/monitoring alert
- `agent_event` — agent status change

Message types to send:
- `ping` → server responds `pong`
- `subscribe_agent` `{"agent": "coding"}` 
- `run_task` `{"agent": "...", "action": "...", "payload": {...}}`

### WS /ws/agent/{agent_name}
Direct WebSocket to a specific agent for streaming output.

### WS /ws/notifications
Global notification stream.

---

## Error Codes

| Code | Meaning |
|------|---------|
| 400  | Bad Request — invalid input |
| 401  | Unauthorized — token missing or expired |
| 403  | Forbidden — insufficient permissions |
| 404  | Not Found |
| 422  | Validation Error — field validation failed |
| 429  | Rate Limited |
| 500  | Internal Server Error |

---

## Rate Limits

| Endpoint | Limit |
|----------|-------|
| `/auth/*` | 10 req/min |
| `/api/v1/*` | 100 req/min |
| `/ws/*` | No limit (WebSocket) |

---

*NEXORA API v1.0.0 — Trustora Digital © 2025*
