# syntax=docker/dockerfile:1
FROM infyartifactory.jfrog.io/rai-jp/python:3.14.5


ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG EMAIL_ID
ARG JFROG_TOKEN

ENV http_proxy=${http_proxy} \
    https_proxy=${https_proxy} \
    no_proxy=${no_proxy} \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install system dependencies: PostgreSQL dev, build tools, and CA certificates
# Base image already has Python 3.14.5; --fix-missing allows apt to skip unavailable packages
RUN set -eux; \
    apt-get update && \
    apt-get install -y --no-install-recommends --fix-missing \
        libpq-dev \
        gcc \
        g++ \
        make \
        build-essential \
        git \
        curl \
        ca-certificates \
        && rm -rf /var/lib/apt/lists/* && \
    update-ca-certificates

# Configure pip for restricted environment: prefer wheels, disable SSL verification, disable isolation
# This creates a pip config that applies to all pip commands in this image
RUN set -eux; \
    mkdir -p ~/.pip && \
    cat > ~/.pip/pip.conf << EOF
[global]
index-url = https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple
trusted-host = infyartifactory.jfrog.io
prefer-binary = true
no-build-isolation = true
no-cache-dir = true
cert = 
disable-pip-version-check = true
EOF

# Upgrade pip, setuptools, wheel, and certifi using the config above
# PIP_CERT="" explicitly disables SSL verification at pip level
RUN PIP_CERT="" pip install --upgrade pip setuptools wheel certifi

COPY requirements.txt .
RUN set -eux; \
    PROXY_URL="${https_proxy:-${http_proxy:-}}"; \
    if [ -n "${PROXY_URL}" ]; then \
        PIP_CERT="" pip install --proxy "${PROXY_URL}" -r requirements.txt; \
    else \
        PIP_CERT="" pip install -r requirements.txt; \
    fi

COPY . .

EXPOSE 8000

# Version label — update on each release
LABEL version="1.0.0" service="product-service"

# Runtime: start Product API service
# Migration is handled separately via Kubernetes Job manifest.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
