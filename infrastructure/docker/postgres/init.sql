-- =============================================================
-- NEXORA — PostgreSQL Database Schema
-- Created by: Iwa Permana | Trustora Digital
-- =============================================================

-- ─── Extensions ───────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";    -- full-text search

-- =============================================================
-- ORGANIZATIONS & USERS
-- =============================================================

CREATE TABLE organizations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(200) NOT NULL,
    domain          VARCHAR(200),
    plan            VARCHAR(50)  DEFAULT 'community',  -- community|cloud|enterprise
    max_users       INT          DEFAULT 5,
    sso_config      JSONB,
    settings        JSONB        DEFAULT '{}',
    created_at      TIMESTAMPTZ  DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id) ON DELETE CASCADE,
    email           VARCHAR(320) NOT NULL UNIQUE,
    name            VARCHAR(200) NOT NULL,
    password_hash   TEXT,
    roles           TEXT[]       DEFAULT ARRAY['viewer'],
    sso_provider    VARCHAR(50),
    sso_subject     VARCHAR(500),
    mfa_enabled     BOOLEAN      DEFAULT FALSE,
    mfa_secret      TEXT,
    is_active       BOOLEAN      DEFAULT TRUE,
    last_login      TIMESTAMPTZ,
    preferences     JSONB        DEFAULT '{}',
    created_at      TIMESTAMPTZ  DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE teams (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id) ON DELETE CASCADE,
    name            VARCHAR(200) NOT NULL,
    description     TEXT,
    settings        JSONB        DEFAULT '{}',
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE team_members (
    team_id         UUID REFERENCES teams(id) ON DELETE CASCADE,
    user_id         UUID REFERENCES users(id) ON DELETE CASCADE,
    role            VARCHAR(50) DEFAULT 'member',
    joined_at       TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (team_id, user_id)
);

-- =============================================================
-- AGENT SYSTEM
-- =============================================================

CREATE TABLE agent_tasks (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    user_id         UUID         REFERENCES users(id),
    agent_name      VARCHAR(100) NOT NULL,
    action          VARCHAR(200) NOT NULL,
    payload         JSONB        DEFAULT '{}',
    priority        INT          DEFAULT 5,
    status          VARCHAR(50)  DEFAULT 'queued',   -- queued|running|completed|failed|cancelled
    result          JSONB,
    error           TEXT,
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    duration_ms     INT,
    retry_count     INT          DEFAULT 0,
    max_retries     INT          DEFAULT 3,
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX idx_agent_tasks_status     ON agent_tasks(status);
CREATE INDEX idx_agent_tasks_agent      ON agent_tasks(agent_name);
CREATE INDEX idx_agent_tasks_org        ON agent_tasks(organization_id);
CREATE INDEX idx_agent_tasks_created    ON agent_tasks(created_at DESC);

CREATE TABLE agent_metrics (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_name      VARCHAR(100) NOT NULL,
    tasks_completed BIGINT       DEFAULT 0,
    tasks_failed    BIGINT       DEFAULT 0,
    avg_duration_ms FLOAT,
    last_active     TIMESTAMPTZ,
    recorded_at     TIMESTAMPTZ  DEFAULT NOW()
);

-- =============================================================
-- WORKFLOWS
-- =============================================================

CREATE TABLE workflows (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    team_id         UUID         REFERENCES teams(id),
    created_by      UUID         REFERENCES users(id),
    name            VARCHAR(200) NOT NULL,
    description     TEXT,
    definition      JSONB        NOT NULL,   -- workflow DAG definition
    version         INT          DEFAULT 1,
    is_active       BOOLEAN      DEFAULT TRUE,
    trigger_type    VARCHAR(50)  DEFAULT 'manual',  -- manual|schedule|webhook|event
    trigger_config  JSONB        DEFAULT '{}',
    tags            TEXT[]       DEFAULT ARRAY[]::TEXT[],
    run_count       BIGINT       DEFAULT 0,
    last_run_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE workflow_runs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workflow_id     UUID         REFERENCES workflows(id) ON DELETE CASCADE,
    triggered_by    UUID         REFERENCES users(id),
    status          VARCHAR(50)  DEFAULT 'running',  -- running|completed|failed|cancelled
    input           JSONB        DEFAULT '{}',
    output          JSONB,
    logs            TEXT[],
    steps_total     INT          DEFAULT 0,
    steps_completed INT          DEFAULT 0,
    error           TEXT,
    started_at      TIMESTAMPTZ  DEFAULT NOW(),
    completed_at    TIMESTAMPTZ,
    duration_ms     INT
);

CREATE INDEX idx_workflow_runs_workflow  ON workflow_runs(workflow_id);
CREATE INDEX idx_workflow_runs_status    ON workflow_runs(status);

CREATE TABLE workflow_schedules (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workflow_id     UUID         REFERENCES workflows(id) ON DELETE CASCADE,
    cron_expression VARCHAR(100),        -- "0 9 * * 1" = every Monday 9am
    timezone        VARCHAR(100) DEFAULT 'Asia/Jakarta',
    is_active       BOOLEAN      DEFAULT TRUE,
    next_run_at     TIMESTAMPTZ,
    last_run_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

-- =============================================================
-- MEMORY SYSTEM
-- =============================================================

CREATE TABLE episodic_memories (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    user_id         UUID         REFERENCES users(id),
    session_id      VARCHAR(200),
    content         TEXT         NOT NULL,
    summary         TEXT,
    tags            TEXT[]       DEFAULT ARRAY[]::TEXT[],
    importance      FLOAT        DEFAULT 0.5,
    memory_type     VARCHAR(50)  DEFAULT 'episodic',
    metadata        JSONB        DEFAULT '{}',
    expires_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX idx_memories_org       ON episodic_memories(organization_id);
CREATE INDEX idx_memories_session   ON episodic_memories(session_id);
CREATE INDEX idx_memories_tags      ON episodic_memories USING gin(tags);
CREATE INDEX idx_memories_content   ON episodic_memories USING gin(to_tsvector('english', content));

-- =============================================================
-- PLUGINS
-- =============================================================

CREATE TABLE plugins (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    plugin_id       VARCHAR(200) NOT NULL UNIQUE,   -- "vendor/plugin-name"
    name            VARCHAR(200) NOT NULL,
    version         VARCHAR(50)  NOT NULL,
    description     TEXT,
    author          VARCHAR(200),
    category        VARCHAR(100),
    permissions     TEXT[]       DEFAULT ARRAY[]::TEXT[],
    manifest        JSONB        NOT NULL,
    verified        BOOLEAN      DEFAULT FALSE,
    paid            BOOLEAN      DEFAULT FALSE,
    price_usd       NUMERIC(10,2) DEFAULT 0,
    download_count  BIGINT       DEFAULT 0,
    rating          FLOAT,
    published_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE installed_plugins (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id) ON DELETE CASCADE,
    plugin_id       VARCHAR(200) NOT NULL,
    version         VARCHAR(50),
    is_enabled      BOOLEAN      DEFAULT TRUE,
    config          JSONB        DEFAULT '{}',
    granted_permissions TEXT[]   DEFAULT ARRAY[]::TEXT[],
    installed_by    UUID         REFERENCES users(id),
    installed_at    TIMESTAMPTZ  DEFAULT NOW(),
    UNIQUE(organization_id, plugin_id)
);

-- =============================================================
-- SOCIAL MEDIA
-- =============================================================

CREATE TABLE social_accounts (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id) ON DELETE CASCADE,
    platform        VARCHAR(50)  NOT NULL,   -- instagram|twitter|tiktok|etc
    account_name    VARCHAR(200),
    account_id      VARCHAR(200),
    access_token    TEXT,                    -- encrypted
    refresh_token   TEXT,                    -- encrypted
    token_expires   TIMESTAMPTZ,
    is_active       BOOLEAN      DEFAULT TRUE,
    metadata        JSONB        DEFAULT '{}',
    connected_at    TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE scheduled_posts (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id) ON DELETE CASCADE,
    created_by      UUID         REFERENCES users(id),
    social_account_id UUID       REFERENCES social_accounts(id),
    platform        VARCHAR(50)  NOT NULL,
    content         TEXT         NOT NULL,
    media_urls      TEXT[]       DEFAULT ARRAY[]::TEXT[],
    hashtags        TEXT[]       DEFAULT ARRAY[]::TEXT[],
    scheduled_at    TIMESTAMPTZ  NOT NULL,
    status          VARCHAR(50)  DEFAULT 'scheduled',   -- scheduled|posted|failed|cancelled
    post_id         VARCHAR(200),   -- platform post ID after posting
    post_url        TEXT,
    error           TEXT,
    posted_at       TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX idx_scheduled_posts_scheduled ON scheduled_posts(scheduled_at);
CREATE INDEX idx_scheduled_posts_status    ON scheduled_posts(status);

-- =============================================================
-- SECURITY & AUDIT
-- =============================================================

CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    user_id         UUID         REFERENCES users(id),
    action          VARCHAR(200) NOT NULL,
    resource_type   VARCHAR(100),
    resource_id     VARCHAR(200),
    result          VARCHAR(50),     -- success|denied|error
    details         JSONB        DEFAULT '{}',
    ip_address      INET,
    user_agent      TEXT,
    log_hash        VARCHAR(64), -- tamper-evident hash
    created_at      TIMESTAMPTZ  DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Partition audit logs by month
CREATE TABLE audit_logs_2025_01 PARTITION OF audit_logs
    FOR VALUES FROM ('2025-01-01') TO ('2025-02-01');
CREATE TABLE audit_logs_2025_06 PARTITION OF audit_logs
    FOR VALUES FROM ('2025-06-01') TO ('2025-07-01');
CREATE TABLE audit_logs_default PARTITION OF audit_logs DEFAULT;

CREATE INDEX idx_audit_logs_org        ON audit_logs(organization_id);
CREATE INDEX idx_audit_logs_user       ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_action     ON audit_logs(action);
CREATE INDEX idx_audit_logs_created    ON audit_logs(created_at DESC);

CREATE TABLE security_events (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    event_type      VARCHAR(100) NOT NULL,   -- brute_force|intrusion|anomaly|etc
    severity        VARCHAR(50)  NOT NULL,   -- info|low|medium|high|critical
    source          VARCHAR(100),            -- wazuh|crowdsec|fail2ban|custom
    source_ip       INET,
    affected_service VARCHAR(100),
    description     TEXT,
    raw_event       JSONB,
    resolved        BOOLEAN      DEFAULT FALSE,
    resolved_at     TIMESTAMPTZ,
    resolved_by     UUID         REFERENCES users(id),
    created_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX idx_sec_events_severity   ON security_events(severity);
CREATE INDEX idx_sec_events_resolved   ON security_events(resolved);

-- =============================================================
-- CLOUD PLATFORM
-- =============================================================

CREATE TABLE cloud_instances (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    instance_id     VARCHAR(200) NOT NULL UNIQUE,   -- UUID from installer
    organization_id UUID         REFERENCES organizations(id),
    owner_email     VARCHAR(320),
    owner_telegram  VARCHAR(200),
    version         VARCHAR(50),
    deployment_type VARCHAR(50)  DEFAULT 'docker',  -- docker|kubernetes|bare-metal
    cloud_connected BOOLEAN      DEFAULT FALSE,
    telemetry_enabled BOOLEAN    DEFAULT FALSE,
    last_seen       TIMESTAMPTZ,
    registered_at   TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE instance_metrics (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    instance_id     VARCHAR(200) NOT NULL,
    cpu_percent     FLOAT,
    memory_percent  FLOAT,
    disk_percent    FLOAT,
    uptime_seconds  BIGINT,
    agent_count     INT          DEFAULT 12,
    tasks_today     INT          DEFAULT 0,
    recorded_at     TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX idx_instance_metrics_instance ON instance_metrics(instance_id);
CREATE INDEX idx_instance_metrics_recorded ON instance_metrics(recorded_at DESC);

-- =============================================================
-- AI COST TRACKING
-- =============================================================

CREATE TABLE ai_usage_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID         REFERENCES organizations(id),
    user_id         UUID         REFERENCES users(id),
    agent_name      VARCHAR(100),
    provider        VARCHAR(50)  NOT NULL,  -- anthropic|openai|ollama|google
    model           VARCHAR(100) NOT NULL,
    tokens_input    INT          DEFAULT 0,
    tokens_output   INT          DEFAULT 0,
    cost_usd        NUMERIC(10,6) DEFAULT 0,
    latency_ms      INT,
    task_id         UUID         REFERENCES agent_tasks(id),
    created_at      TIMESTAMPTZ  DEFAULT NOW()
) PARTITION BY RANGE (created_at);

CREATE TABLE ai_usage_logs_default PARTITION OF ai_usage_logs DEFAULT;

CREATE INDEX idx_ai_usage_org      ON ai_usage_logs(organization_id);
CREATE INDEX idx_ai_usage_provider ON ai_usage_logs(provider);
CREATE INDEX idx_ai_usage_created  ON ai_usage_logs(created_at DESC);

-- =============================================================
-- TRIGGERS & FUNCTIONS
-- =============================================================

-- Auto-update updated_at
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_organizations_updated
    BEFORE UPDATE ON organizations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_users_updated
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_workflows_updated
    BEFORE UPDATE ON workflows
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- Auto-calculate task duration
CREATE OR REPLACE FUNCTION calc_task_duration()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.completed_at IS NOT NULL AND OLD.started_at IS NOT NULL THEN
        NEW.duration_ms = EXTRACT(EPOCH FROM (NEW.completed_at - OLD.started_at)) * 1000;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_agent_task_duration
    BEFORE UPDATE ON agent_tasks
    FOR EACH ROW EXECUTE FUNCTION calc_task_duration();

-- =============================================================
-- INITIAL DATA
-- =============================================================

-- Default organization
INSERT INTO organizations (id, name, domain, plan, max_users)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    'Trustora Digital',
    'trustora.digital',
    'enterprise',
    1000
) ON CONFLICT DO NOTHING;

-- Super admin user (change password immediately!)
INSERT INTO users (id, organization_id, email, name, password_hash, roles)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    '00000000-0000-0000-0000-000000000001',
    'admin@nexora.local',
    'NEXORA Admin',
    crypt('ChangeMe123!', gen_salt('bf', 12)),
    ARRAY['super_admin']
) ON CONFLICT DO NOTHING;

-- Default plugins
INSERT INTO plugins (plugin_id, name, version, description, author, category, verified, manifest)
VALUES
    ('nexora/webhook', 'Webhook Sender', '1.0.0', 'Send data to any webhook URL', 'Trustora Digital', 'integration', TRUE, '{"id":"nexora/webhook","permissions":["network"]}'),
    ('nexora/slack-notify', 'Slack Notifications', '1.0.0', 'Send alerts to Slack channels', 'Trustora Digital', 'integration', TRUE, '{"id":"nexora/slack-notify","permissions":["network"]}'),
    ('nexora/html-report', 'HTML Report Generator', '1.0.0', 'Generate beautiful HTML reports', 'Trustora Digital', 'utility', TRUE, '{"id":"nexora/html-report","permissions":["filesystem"]}')
ON CONFLICT DO NOTHING;

-- Grant: success message
DO $$ BEGIN RAISE NOTICE 'NEXORA database schema initialized successfully.'; END $$;
