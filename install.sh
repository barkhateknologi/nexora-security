#!/usr/bin/env bash
# =============================================================
# NEXORA — Ubuntu 24.04 VPS Installation Script
# Created by: Iwa Permana | Trustora Digital
# =============================================================

set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

banner() {
cat << 'EOF'
███╗   ██╗███████╗██╗  ██╗ ██████╗ ██████╗  █████╗ 
████╗  ██║██╔════╝╚██╗██╔╝██╔═══██╗██╔══██╗██╔══██╗
██╔██╗ ██║█████╗   ╚███╔╝ ██║   ██║██████╔╝███████║
██║╚██╗██║██╔══╝   ██╔██╗ ██║   ██║██╔══██╗██╔══██║
██║ ╚████║███████╗██╔╝ ██╗╚██████╔╝██║  ██║██║  ██║
╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝
     Autonomous AI Ecosystem — Trustora Digital
EOF
}

log()     { echo -e "${GREEN}[✓]${NC} $1"; }
warn()    { echo -e "${YELLOW}[!]${NC} $1"; }
error()   { echo -e "${RED}[✗]${NC} $1"; exit 1; }
section() { echo -e "\n${CYAN}${BOLD}══ $1 ══${NC}\n"; }

banner
echo ""
echo -e "${BOLD}Installer NEXORA v1.0.0 — Ubuntu 24.04${NC}"
echo "Created by: Iwa Permana | Trustora Digital"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ─── Check OS ────────────────────────────────────────────────
if ! grep -q "Ubuntu 24" /etc/os-release 2>/dev/null; then
  warn "Script ini dioptimalkan untuk Ubuntu 24.04. Melanjutkan..."
fi

# ─── System Update ───────────────────────────────────────────
section "1. System Update & Dependencies"
sudo apt update && sudo apt upgrade -y
sudo apt install -y \
  curl wget git unzip zip \
  htop ufw fail2ban \
  build-essential software-properties-common \
  ca-certificates gnupg lsb-release \
  jq tree net-tools nmap \
  apt-transport-https
log "System dependencies installed"

# ─── Docker ──────────────────────────────────────────────────
section "2. Docker Engine"
if ! command -v docker &>/dev/null; then
  curl -fsSL https://get.docker.com | sh
  sudo usermod -aG docker "$USER"
  log "Docker installed"
else
  log "Docker already installed: $(docker --version)"
fi

sudo systemctl enable docker
sudo systemctl start docker
sudo apt install -y docker-compose-plugin
log "Docker Compose plugin installed"

# ─── Node.js ─────────────────────────────────────────────────
section "3. Node.js 22 LTS"
if ! command -v node &>/dev/null; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt install -y nodejs
  log "Node.js installed: $(node --version)"
else
  log "Node.js already installed: $(node --version)"
fi
sudo npm install -g pnpm pm2 tsx
log "Global npm tools installed (pnpm, pm2, tsx)"

# ─── Python ──────────────────────────────────────────────────
section "4. Python 3.12"
sudo apt install -y python3 python3-pip python3-venv python3-dev
sudo update-alternatives --install /usr/bin/python python /usr/bin/python3 1
log "Python installed: $(python --version)"

# ─── PostgreSQL ──────────────────────────────────────────────
section "5. PostgreSQL 16"
sudo apt install -y postgresql postgresql-contrib
sudo systemctl enable postgresql
sudo systemctl start postgresql
log "PostgreSQL installed"

# Create NEXORA database
sudo -u postgres psql <<SQL
CREATE USER nexora WITH PASSWORD 'nexora_secret_change_me';
CREATE DATABASE nexora_db OWNER nexora;
GRANT ALL PRIVILEGES ON DATABASE nexora_db TO nexora;
SQL
log "PostgreSQL: nexora_db database created"

# ─── Redis ───────────────────────────────────────────────────
section "6. Redis"
sudo apt install -y redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server
log "Redis installed"

# ─── Nginx ───────────────────────────────────────────────────
section "7. Nginx"
sudo apt install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx
log "Nginx installed"

# ─── Certbot (SSL) ───────────────────────────────────────────
sudo apt install -y certbot python3-certbot-nginx
log "Certbot installed"

# ─── Firewall ────────────────────────────────────────────────
section "8. UFW Firewall"
sudo ufw --force reset
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 3000/tcp   # Frontend
sudo ufw allow 8000/tcp   # Backend API
sudo ufw allow 9090/tcp   # Prometheus
sudo ufw allow 3001/tcp   # Grafana
sudo ufw --force enable
log "Firewall configured"

# ─── Fail2Ban ────────────────────────────────────────────────
section "9. Fail2Ban"
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
log "Fail2Ban active"

# ─── Python Virtual Environment ──────────────────────────────
section "10. Python Virtual Environment"
cd /opt
sudo mkdir -p nexora
sudo chown "$USER:$USER" /opt/nexora
python -m venv /opt/nexora/venv
source /opt/nexora/venv/bin/activate
pip install --upgrade pip wheel setuptools
log "Python venv created at /opt/nexora/venv"

# ─── Ollama (Local AI) ───────────────────────────────────────
section "11. Ollama (Local AI Runtime)"
if ! command -v ollama &>/dev/null; then
  curl -fsSL https://ollama.com/install.sh | sh
  log "Ollama installed"
else
  log "Ollama already installed"
fi
sudo systemctl enable ollama
sudo systemctl start ollama || true

# ─── Cloud Connection Prompt ─────────────────────────────────
section "12. Nexora Cloud Setup"
echo ""
echo -e "${BOLD}Connect this instance to Nexora Cloud?${NC}"
echo ""
echo "  [y] Yes — aktifkan cloud sync, monitoring, dan marketplace"
echo "  [n] No  — jalankan dalam mode offline (self-hosted penuh)"
echo ""
read -rp "Pilihan Anda [y/N]: " CLOUD_CHOICE

if [[ "$CLOUD_CHOICE" =~ ^[Yy]$ ]]; then
  echo ""
  echo -e "${CYAN}Data berikut digunakan untuk:${NC}"
  echo "  • Cloud synchronization & backup"
  echo "  • Monitoring & observability"
  echo "  • AI Marketplace access"
  echo "  • Notifikasi (Telegram/WhatsApp)"
  echo "  • Team collaboration"
  echo ""
  read -rp "Email         : " REG_EMAIL
  read -rp "Telegram      : " REG_TELEGRAM
  read -rp "WhatsApp      : " REG_WHATSAPP
  read -rp "Organization  : " REG_ORG
  read -rp "Team Name     : " REG_TEAM
  echo ""
  echo -e "${YELLOW}PRIVACY POLICY — NEXORA HANYA MENGUMPULKAN:${NC}"
  echo "  ✓ instance_id, version, enabled_modules"
  echo "  ✓ crash_reports, performance_metrics"
  echo "  ✓ plugin_usage_statistics (anonim)"
  echo ""
  echo -e "${RED}NEXORA TIDAK PERNAH:${NC}"
  echo "  ✗ Membaca pesan atau chat pribadi"
  echo "  ✗ Mengambil file atau credential user"
  echo "  ✗ Hidden tracking atau spyware"
  echo ""
  read -rp "Saya menyetujui Privacy Policy & Telemetry Policy [y/N]: " CONSENT

  if [[ "$CONSENT" =~ ^[Yy]$ ]]; then
    INSTANCE_ID=$(cat /proc/sys/kernel/random/uuid 2>/dev/null || uuidgen)
    cat > /opt/nexora/cloud.json <<JSON
{
  "instance_id": "$INSTANCE_ID",
  "email": "$REG_EMAIL",
  "telegram": "$REG_TELEGRAM",
  "whatsapp": "$REG_WHATSAPP",
  "organization": "$REG_ORG",
  "team": "$REG_TEAM",
  "cloud_connected": true,
  "consent_given": true,
  "consent_timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
JSON
    log "Cloud registration saved. Instance ID: $INSTANCE_ID"
  else
    warn "Cloud connection dibatalkan. Berjalan dalam mode offline."
  fi
else
  cat > /opt/nexora/cloud.json <<JSON
{
  "cloud_connected": false,
  "mode": "offline_self_hosted"
}
JSON
  log "Mode offline (self-hosted) dipilih"
fi

# ─── Summary ─────────────────────────────────────────────────
section "✓ Instalasi Selesai"
echo ""
echo -e "${BOLD}Langkah selanjutnya:${NC}"
echo ""
echo "  1. Jalankan: cd nexora && docker compose up -d"
echo "  2. Akses dashboard: http://$(curl -s ifconfig.me 2>/dev/null || echo 'YOUR_IP'):3000"
echo "  3. Baca dokumentasi: https://docs.nexora.ai"
echo ""
echo -e "${CYAN}Services yang berjalan:${NC}"
systemctl is-active --quiet docker     && echo "  ✓ Docker"     || echo "  ✗ Docker"
systemctl is-active --quiet postgresql && echo "  ✓ PostgreSQL" || echo "  ✗ PostgreSQL"
systemctl is-active --quiet redis      && echo "  ✓ Redis"      || echo "  ✗ Redis"
systemctl is-active --quiet nginx      && echo "  ✓ Nginx"      || echo "  ✗ Nginx"
echo ""
echo -e "${GREEN}${BOLD}NEXORA siap dijalankan!${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
