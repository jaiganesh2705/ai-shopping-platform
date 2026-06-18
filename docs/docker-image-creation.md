# Docker Image Creation Guide (user-service)

## Purpose
Build and push the user-service Docker image from the develop branch to JFrog Artifactory.

## Prerequisites
- Repo is cloned on Ubuntu VM.
- You are on branch develop.
- Docker is installed and running.
- JFrog account has access to:
  - `pypi-remote` (or your org PyPI virtual repo)
  - `docker-local/ai-shopping-platform/*`
- Corporate proxy is reachable from VM.

## Security First
- Never hardcode token values in files.
- Do not share screenshots containing tokens.
- If a token was exposed, revoke and regenerate it before continuing.

## Working Commands (Develop + FCOPS tag)

```bash
cd ~/ai-shopping-platform/backend/user-service

COMMIT=$(git rev-parse --short HEAD)
TAG="dev-fcops72-${COMMIT}"
IMAGE="infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend:${TAG}"

# Build
# Use your working identity format (email or username) as required by your JFrog setup.
docker build --network=host --pull=false --no-cache \
  --build-arg EMAIL_ID="<your-jfrog-identity>" \
  --build-arg JFROG_TOKEN="<your-jfrog-token>" \
  -t "${IMAGE}" .

# Login and push
docker login infyartifactory.jfrog.io
docker push "${IMAGE}"

echo "Pushed: ${IMAGE}"
```

## Optional Stable Tag (Release Style)

```bash
IMAGE_LOCAL="user-service:v1.0.0"
IMAGE_REMOTE="infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0"

docker build --network=host --pull=false --no-cache \
  --build-arg EMAIL_ID="<your-jfrog-identity>" \
  --build-arg JFROG_TOKEN="<your-jfrog-token>" \
  -t "${IMAGE_LOCAL}" .

docker tag "${IMAGE_LOCAL}" "${IMAGE_REMOTE}"
docker login infyartifactory.jfrog.io
docker push "${IMAGE_REMOTE}"
```

## Verification

```bash
docker images | grep -E "user-service|ai-shopping-platform/backend"
```

In JFrog UI, verify the image appears under:
- `docker-local/ai-shopping-platform/backend:<dev-fcops72-...>` or
- `docker-local/ai-shopping-platform/user-service:v1.0.0`

## Troubleshooting

### 1) Build fails with 401 from JFrog PyPI
- Cause: invalid token/identity, or missing PyPI repo permission.
- Action:
  - Revoke/regenerate token.
  - Confirm identity format expected by JFrog (email vs username).
  - Validate with curl:

```bash
curl -I -u "${EMAIL_ID}:${JFROG_TOKEN}" \
"https://infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple/fastapi/"
```

### 2) Push fails with `tag does not exist`
- Cause: build did not succeed, so local image is missing.
- Action: fix build first, then push.

### 3) Wrong Dockerfile used during build
- Cause: stale checkout or wrong folder.
- Action:

```bash
pwd
head -n 5 Dockerfile
git checkout develop && git pull --ff-only origin develop
```

## Recommended Tagging Practice
- Development: `dev-<feature>-<commit>`
- Release: `v<major>.<minor>.<patch>`

For this task, prefer:
- `dev-fcops72-<short-commit>`
