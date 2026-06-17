# syntax=docker/dockerfile:1
FROM infyartifactory.jfrog.io/rai-jp/base_python:24

ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG EMAIL_ID
ARG JFROG_TOKEN

ENV http_proxy=http://blrproxy.ad.infosys.com:80 \
    https_proxy=http://blrproxy.ad.infosys.com:443 \
    no_proxy=localhost,127.0.0.1

WORKDIR /app

COPY requirements.txt .
RUN pip install \
    --no-cache-dir \
    --proxy "http://blrproxy.ad.infosys.com:80" \
    --index-url "https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
    --trusted-host infyartifactory.jfrog.io \
    -r requirements.txt

COPY . .

# Version label — update on each release
LABEL version="1.0.0" service="product-service"

# Default: run migrations
# For Kubernetes Job: alembic -c alembic.ini upgrade head
# For future API: uvicorn app.main:app --host 0.0.0.0 --port 8000
CMD ["alembic", "-c", "alembic.ini", "upgrade", "head"]
