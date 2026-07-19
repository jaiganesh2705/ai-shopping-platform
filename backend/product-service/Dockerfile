# syntax=docker/dockerfile:1
FROM infyartifactory.jfrog.io/rai-jp/python:3.14.5


ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG EMAIL_ID
ARG JFROG_TOKEN

ENV http_proxy=${http_proxy} \
    https_proxy=${https_proxy} \
    no_proxy=${no_proxy}

WORKDIR /app

# Install system dependencies required for psycopg2 and other packages
RUN set -eux; \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq-dev \
        gcc \
        git \
        && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN set -eux; \
        PROXY_URL="${https_proxy:-${http_proxy:-}}"; \
        if [ -n "${PROXY_URL}" ]; then \
            pip install \
                --no-cache-dir \
                --proxy "${PROXY_URL}" \
                --index-url "https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
                --trusted-host infyartifactory.jfrog.io \
                -r requirements.txt; \
        else \
            pip install \
                --no-cache-dir \
                --index-url "https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
                --trusted-host infyartifactory.jfrog.io \
                -r requirements.txt; \
        fi

COPY . .

EXPOSE 8000

# Version label — update on each release
LABEL version="1.0.0" service="product-service"

# Runtime: start Product API service
# Migration is handled separately via Kubernetes Job manifest.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
