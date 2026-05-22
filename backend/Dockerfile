# =============================================================
# NEXORA Backend — Dockerfile
# FastAPI + Python 3.12
# =============================================================

FROM python:3.12-slim AS base

LABEL maintainer="Iwa Permana <iwa@trustora.digital>"
LABEL org.opencontainers.image.title="NEXORA Backend"
LABEL org.opencontainers.image.description="Autonomous AI Ecosystem — Trustora Digital"
LABEL org.opencontainers.image.version="1.0.0"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    build-essential \
    postgresql-client \
    redis-tools \
    nmap \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

# Install Playwright system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libnss3 libnspr4 libdbus-1-3 \
    libatk1.0-0 libatk-bridge2.0-0 libexpat1 \
    libxcb1 libxkbcommon0 libx11-6 libxcomposite1 \
    libxdamage1 libxext6 libxfixes3 libxrandr2 \
    libgbm1 libpango-1.0-0 libcairo2 libasound2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ─── Builder stage ────────────────────────────────────────────
FROM base AS builder

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium --with-deps || true

# ─── Production stage ─────────────────────────────────────────
FROM base AS production

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

WORKDIR /app

# Copy application
COPY app/ ./app/
COPY agents/ ./agents/
COPY configs/ ./configs/

# Non-root user
RUN useradd -m -u 1000 nexora && \
    mkdir -p /app/logs && \
    chown -R nexora:nexora /app

USER nexora

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--loop", "uvloop", \
     "--access-log", \
     "--log-level", "info"]
