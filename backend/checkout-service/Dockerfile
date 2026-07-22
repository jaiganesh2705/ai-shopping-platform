# syntax=docker/dockerfile:1
#image has been updated to use the new base image with copy support
FROM infyartifactory.jfrog.io/rai-jp/base_python:24-copy

ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG EMAIL_ID
ARG JFROG_TOKEN

ENV http_proxy=${http_proxy} \
    https_proxy=${https_proxy} \
    no_proxy=${no_proxy}

WORKDIR /app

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
LABEL version="1.0.0" service="checkout-service"

# Runtime: start Checkout API service
# Migration is handled separately via Kubernetes Job manifest.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
