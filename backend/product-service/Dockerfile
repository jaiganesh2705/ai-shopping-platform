# syntax=docker/dockerfile:1
FROM infyartifactory.jfrog.io/rai-jp/base_python/24-copy


ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG EMAIL_ID_ENCODED
ARG JFROG_TOKEN_ENCODED

ENV http_proxy=http://blrproxy.ad.infosys.com:80 \
    https_proxy=http://blrproxy.ad.infosys.com:443 \
    no_proxy=localhost,127.0.0.1

WORKDIR /app

COPY requirements.txt .
RUN pip install \
    --no-cache-dir \
    --proxy "http://blrproxy.ad.infosys.com:80" \
    --index-url "https://${EMAIL_ID_ENCODED}:${JFROG_TOKEN_ENCODED}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
    --trusted-host infyartifactory.jfrog.io \
    -r requirements.txt

COPY . .

EXPOSE 8000

# Version label — update on each release
LABEL version="1.0.0" service="product-service"

# Runtime: start Product API service
# Migration is handled separately via Kubernetes Job manifest.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
