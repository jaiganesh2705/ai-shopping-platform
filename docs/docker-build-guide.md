# Docker Build Guide — Ubuntu VM Setup

## Overview
This document captures the complete process of building the `user-service` Docker image on an Ubuntu VM inside the Infosys corporate network (behind Zscaler proxy), and pushing to JFrog Artifactory.

---

## Environment

| Item | Value |
|---|---|
| Ubuntu VM IP | `10.174.243.50` |
| VM User | `projadmin` |
| Docker Version | 29.1.3 |
| JFrog Registry | `infyartifactory.jfrog.io` |
| Corporate Proxy (HTTP) | `blrproxy.ad.infosys.com:80` |
| Corporate Proxy (HTTPS) | `blrproxy.ad.infosys.com:443` |
| Corporate DNS Servers | `10.76.122.2`, `10.76.151.8`, `10.78.171.132`, `10.78.171.148` |

---

## Issues Faced & Solutions

### Issue 1 — Docker Hub Blocked by Zscaler
**Error:**
```
registry-1.docker.io: 403 Forbidden
```
**Cause:** Zscaler blocks direct access to Docker Hub (`registry-1.docker.io`).

**Solution:** Use JFrog `docker-remote` repo as a Docker Hub proxy.
```dockerfile
# Before (broken)
FROM python:3.12-slim

# After (fixed)
FROM infyartifactory.jfrog.io/docker-remote/python:3.14-slim
```

---

### Issue 2 — JFrog Xray Blocking Python Base Images
**Error:**
```
Artifact download request rejected: was not downloaded due to the
download blocking policy configured in Xray for docker-remote-cache.
```
**Cause:** JFrog Xray security policy blocks images with critical CVEs.  
Affected images: `python:3.12-slim`, `python:3.13-slim`, `python:3.13-alpine`

**Solution:** Use the org-internal pre-approved base image:
```dockerfile
FROM infyartifactory.jfrog.io/rai-jp/base_python:24
```

---

### Issue 3 — Alpine `apk` Package Manager Blocked
**Error:**
```
WARNING: fetching https://dl-cdn.alpinelinux.org/alpine/v3.23/main/...: DNS: transient error
ERROR: unable to select packages: gcc (no such package)
```
**Cause:** Alpine's package mirror (`dl-cdn.alpinelinux.org`) is also blocked by Zscaler.  
`apk add gcc musl-dev libffi-dev` failed — no build tools available for C extensions.

**Solution:** Switched from Alpine to `rai-jp/base_python:24` (Debian-based). Pre-built wheels for `bcrypt` and `cryptography` work without build tools.

---

### Issue 4 — PyPI Blocked Inside Docker Container
**Error:**
```
Failed to resolve 'pypi.org' ([Errno -3] Try again)
ERROR: Could not find a version that satisfies the requirement fastapi==0.115.0
```
**Cause:** `pip` inside the container tries to reach `pypi.org` — blocked by Zscaler.

**Solution:** Use JFrog `pypi-remote` as PyPI proxy with `--proxy` and `--index-url`:
```dockerfile
RUN pip install \
    --no-cache-dir \
    --proxy "http://blrproxy.ad.infosys.com:80" \
    --index-url "https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
    --trusted-host infyartifactory.jfrog.io \
    -r requirements.txt
```

---

### Issue 5 — DNS Resolution Fails Inside Build Containers
**Error:**
```
Failed to establish a new connection: [Errno -3] Temporary failure in name resolution
```
**Cause:** Docker containers use their own DNS by default. VM's `/etc/resolv.conf` shows `nameserver 127.0.0.53` (systemd-resolved stub) — not reachable from inside containers.

**Solution:** Configure Docker daemon with real corporate DNS servers.

Find real DNS servers:
```bash
resolvectl status | grep "DNS Servers"
# Output: 10.76.122.2  10.76.151.8  10.78.171.132  10.78.171.148
```

Configure Docker daemon:
```bash
sudo tee /etc/docker/daemon.json <<EOF
{
  "dns": ["10.76.122.2", "10.76.151.8", "10.78.171.132", "10.78.171.148"]
}
EOF

sudo systemctl restart docker
```

---

### Issue 6 — Docker Permission Denied
**Error:**
```
permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock
```
**Solution:** Add user to docker group (one-time setup):
```bash
sudo usermod -aG docker projadmin
# Re-login for changes to take effect
```

---

### Issue 7 — Git Push to Infosys Org Fails (SAML SSO)
**Error:**
```
The 'Infosys-GithubCopilot-backup' organization has enabled or enforced SAML SSO.
fatal: unable to access: The requested URL returned error: 403
```
**Solution:**
1. Generate a PAT at `https://github.com/settings/tokens` with `repo` scope
2. Click **Configure SSO** → Authorize for `Infosys-GithubCopilot-backup`
3. Embed token in remote URL:
```bash
git remote set-url origin https://<TOKEN>@github.com/Infosys-GithubCopilot-backup/ai-shopping-platform.git
```

---

### Issue 8 — SSH/SCP Connection Drops
**Error:**
```
Connection closed by 10.174.243.50 port 22
```
**Cause:** VM's SSH service restarted or network timeout.

**Solution:** Retry after a moment. If SSH stays down, restart via VM console:
```bash
sudo systemctl restart ssh
```

---

## Final Working Dockerfile

```dockerfile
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

EXPOSE 8000

LABEL version="1.0.0" service="user-service"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Build Command (Ubuntu VM)

```bash
cd ~/user-service

docker build --network=host --pull=false \
  --build-arg http_proxy="http://blrproxy.ad.infosys.com:80" \
  --build-arg https_proxy="http://blrproxy.ad.infosys.com:443" \
  --build-arg no_proxy="localhost,127.0.0.1,infyartifactory.jfrog.io" \
  --build-arg EMAIL_ID=jaiganesh.j@ad.infosys.com \
  --build-arg JFROG_TOKEN=<YOUR-JFROG-API-KEY> \
  -t user-service:v1.0.0 .
```

> **`--pull=false`** — uses the locally cached base image, bypasses Xray on re-pull  
> **`--network=host`** — container uses VM's network stack directly

---

## Tag & Push Image to JFrog

```bash
# Tag with project folder path (auto-creates folder in JFrog)
docker tag user-service:v1.0.0 \
  infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0

# Push
docker push infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0
```

Image will appear in JFrog UI at:
```
docker-local/
  └── ai-shopping-platform/
        └── user-service/
              └── v1.0.0
```

---

## JFrog Repositories Used

| Repo | Type | Purpose |
|---|---|---|
| `docker-remote` | Remote (Docker Hub proxy) | Pull base images |
| `rai-jp` | Local | Org-internal approved base images |
| `docker-local` | Local | Store built project images |
| `pypi-remote` | Remote (PyPI proxy) | Install Python packages via pip |

---

## JFrog Login

```bash
docker login infyartifactory.jfrog.io
# Username: jaiganesh.j@ad.infosys.com
# Password: <JFrog API Key — Profile → Edit Profile → API Key>
```

> If org uses SAML SSO, generate an **API Key** from JFrog UI — do NOT use your SSO password directly.

---

## Git Remote Setup (Two Repositories)

| Remote | Repository | Purpose |
|---|---|---|
| `origin` | `Infosys-GithubCopilot-backup/ai-shopping-platform` | Primary (default push/pull) |
| `backup` | `jaiganesh2705/ai-shopping-platform` | Personal backup |

```bash
# Push to Infosys org (origin)
git push origin develop

# Push to personal backup
git push backup --all
```
