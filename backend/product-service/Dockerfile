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

# Upgrade pip, setuptools, and wheel using Jfrog index (authenticated)
# Use --prefer-binary to skip source compilation and only use pre-built wheels
# Disable SSL verification for build environment (certs not accessible in container)
ENV PIP_INDEX_URL="https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
    PIP_TRUSTED_HOST="infyartifactory.jfrog.io" \
    PIP_NO_BUILD_ISOLATION="1" \
    PIP_NO_CACHE_DIR="1" \
    PYTHONHTTPSVERIFY="0"

RUN set -eux; \
    pip install \
        --prefer-binary \
        --upgrade pip setuptools wheel certifi

COPY requirements.txt .
RUN set -eux; \
    PROXY_URL="${https_proxy:-${http_proxy:-}}"; \
    if [ -n "${PROXY_URL}" ]; then \
        pip install \
            --no-cache-dir \
            --proxy "${PROXY_URL}" \
            --prefer-binary \
            -r requirements.txt; \
    else \
        pip install \
            --no-cache-dir \
            --prefer-binary \
            -r requirements.txt; \
    fi

COPY . .

EXPOSE 8000

# Version label — update on each release
LABEL version="1.0.0" service="product-service"

# Runtime: start Product API service
# Migration is handled separately via Kubernetes Job manifest.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
