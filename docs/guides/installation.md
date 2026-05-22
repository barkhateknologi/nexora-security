# NEXORA — Installation & Quick Start Guide
> Created by: Iwa Permana | Trustora Digital

---

## Prerequisites

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| OS | Ubuntu 22.04 | Ubuntu 24.04 LTS |
| CPU | 2 cores | 8+ cores |
| RAM | 4 GB | 16+ GB |
| Disk | 40 GB | 200+ GB SSD |
| Docker | 24.x | 27.x |
| Node.js | 20 LTS | 22 LTS |
| Python | 3.11 | 3.12 |

---

## Method 1: Auto-Installer (Recommended)

```bash
# 1. Clone repository
git clone https://github.com/trustora-digital/nexora.git
cd nexora

# 2. Run auto-installer (Ubuntu 24.04)
chmod +x install.sh
sudo ./install.sh

# 3. Configure environment
cp .env.example .env
nano .env   # Fill in required values

# 4. Start all services
docker compose up -d

# 5. Run database migrations
docker compose exec backend alembic upgrade head

# 6. Access dashboard
echo "Dashboard: http://$(curl -s ifconfig.me):3000"
echo "API Docs:  http://$(curl -s ifconfig.me):8000/api/docs"
```

---

## Method 2: Docker Compose Only

```bash
# Clone
git clone https://github.com/trustora-digital/nexora.git
cd nexora

# Configure
cp .env.example .env
# Edit .env with your settings

# Start
docker compose up -d

# Check status
docker compose ps
docker compose logs -f backend
```

---

## Method 3: Kubernetes (Production)

```bash
# 1. Apply namespace + secrets
kubectl apply -f infrastructure/kubernetes/namespace.yaml

kubectl create secret generic nexora-secrets \
  --from-literal=database-url="postgresql://nexora:pass@postgres:5432/nexora_db" \
  --from-literal=secret-key="your-secret-key" \
  --from-literal=anthropic-api-key="sk-ant-..." \
  -n nexora

# 2. Deploy
kubectl apply -f infrastructure/kubernetes/nexora.yaml

# 3. Check pods
kubectl get pods -n nexora

# 4. Get service URL
kubectl get ingress -n nexora
```

---

## Environment Configuration

Copy `.env.example` to `.env` and configure:

### Required
```env
SECRET_KEY=<64-char-random-string>
DB_PASSWORD=<strong-password>
```

### AI Providers (at least one)
```env
ANTHROPIC_API_KEY=sk-ant-...    # Recommended
OPENAI_API_KEY=sk-...            # Optional
# Or use local Ollama (free, no key needed)
OLLAMA_DEFAULT_MODEL=llama3.2
```

### Optional: Social Media
```env
TELEGRAM_BOT_TOKEN=...
INSTAGRAM_APP_ID=...
TWITTER_API_KEY=...
```

### Optional: Cloud Connection
```env
NEXORA_CLOUD_ENABLED=true
NEXORA_CLOUD_API_KEY=...
```

Generate a secure `SECRET_KEY`:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## Local AI with Ollama

NEXORA supports local AI models via Ollama (no cloud API needed):

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull recommended models
ollama pull llama3.2        # General purpose (fast)
ollama pull codellama       # Code generation
ollama pull mistral         # Balanced performance

# NEXORA will auto-detect Ollama at OLLAMA_URL=http://localhost:11434
```

---

## First Login

Default admin credentials (change immediately!):
- **Email:** `admin@nexora.local`
- **Password:** `ChangeMe123!`

```bash
# Change password via API
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@nexora.local","password":"ChangeMe123!"}'

# Use returned access_token to change password
curl -X POST http://localhost:8000/api/v1/auth/change-password \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"current_password":"ChangeMe123!","new_password":"YourNewPassword!"}'
```

---

## Verify Installation

```bash
# Check all services
docker compose ps

# Test backend health
curl http://localhost:8000/health
# Expected: {"status":"healthy","service":"nexora-backend","version":"1.0.0"}

# Test agents list
curl http://localhost:8000/api/v1/agents/
# Expected: {"agents":[{"name":"commander",...},...]}

# Test monitoring
curl http://localhost:8000/api/v1/monitoring/health

# Access Grafana
open http://localhost:3001
# Default: admin / (from .env GRAFANA_PASSWORD)

# Access Prometheus
open http://localhost:9090
```

---

## SSL/HTTPS Setup (Production)

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx -y

# Get certificate
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Update nginx config
# Edit infrastructure/nginx/nginx.conf
# Change yourdomain.com to your actual domain

# Reload nginx
docker compose restart nginx
```

---

## Local Model Setup (Agent-specific)

```bash
# For Coding Agent — use CodeLlama
ollama pull codellama:13b

# For general tasks — use Llama 3.2
ollama pull llama3.2:3b     # Fast, light
ollama pull llama3.2:70b    # More capable (needs 40GB+ RAM)

# For Indonesian language tasks
ollama pull llama3.2        # Supports Bahasa Indonesia well

# Set in .env:
OLLAMA_DEFAULT_MODEL=llama3.2
```

---

## Plugin Installation

```bash
# Install a plugin via API
curl -X POST http://localhost:8000/api/v1/plugins/nexora%2Fwebhook/install \
  -H "Authorization: Bearer <token>"

# Or install from marketplace URL
# Visit http://localhost:3000/plugins/marketplace
```

---

## Monitoring Setup

```bash
# Grafana is auto-provisioned with NEXORA dashboards
# Access: http://localhost:3001
# Default: admin / (GRAFANA_PASSWORD from .env)

# Dashboards available:
# - NEXORA Overview
# - Agent Performance
# - AI Cost Tracking
# - Security Events
# - Infrastructure Health

# Prometheus scrapes metrics automatically
# Access: http://localhost:9090
```

---

## Backup & Recovery

```bash
# Backup database
docker compose exec postgres pg_dump -U nexora nexora_db > nexora_backup_$(date +%Y%m%d).sql

# Backup volumes
docker run --rm \
  -v nexora_postgres_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/postgres_$(date +%Y%m%d).tar.gz /data

# Restore database
cat nexora_backup.sql | docker compose exec -T postgres psql -U nexora nexora_db
```

---

## Troubleshooting

### Backend won't start
```bash
docker compose logs backend
# Check DATABASE_URL and REDIS_URL in .env
```

### Agents not responding
```bash
curl http://localhost:8000/api/v1/agents/
docker compose logs orchestrator
```

### Ollama not connecting
```bash
curl http://localhost:11434/api/tags
systemctl status ollama
```

### Database connection failed
```bash
docker compose exec postgres pg_isready -U nexora
docker compose restart postgres
```

### Out of disk space
```bash
docker system prune -f
docker volume prune -f
```

---

## Upgrading

```bash
# Pull latest
git pull origin main

# Rebuild images
docker compose build --no-cache

# Run migrations
docker compose exec backend alembic upgrade head

# Restart
docker compose up -d --remove-orphans

# Check version
curl http://localhost:8000/health | jq .version
```

---

## Uninstall

```bash
# Stop and remove containers
docker compose down -v

# Remove images
docker rmi $(docker images 'nexora*' -q) 2>/dev/null || true

# Remove data (WARNING: permanent)
sudo rm -rf /opt/nexora

# Remove install directory
cd .. && rm -rf nexora/
```

---

## Support

- **Documentation:** https://docs.nexora.ai
- **GitHub Issues:** https://github.com/trustora-digital/nexora/issues
- **Discord Community:** https://discord.gg/nexora
- **Email:** support@trustora.digital

---

*NEXORA v1.0.0 — Created by Iwa Permana | Trustora Digital © 2025*
