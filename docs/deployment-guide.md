# Full Deployment Guide: From Development to GKE

This guide covers the end-to-end process for building, containerizing, and deploying the AI Shopping Platform application to the GKE Autopilot cluster.

## 1. Prerequisites

- **Local Machine:** VS Code for editing.
- **Ubuntu VM:** Docker, build tools (`build-essential`, `python3-dev`), and network access to JFrog Artifactory and Google Cloud.
- **Google Cloud Shell:** `gcloud` and `kubectl` CLI tools configured to access the `pcs-gcp-cr-10055-prj-infy-hck` project and the `ecommerce-poc-autopilot-opentofu` cluster.
- **JFrog Artifactory:** A valid user token with permissions to push to the `docker-local/ai-shopping-platform/` repository.

---

## 2. Docker Image Creation (on Ubuntu VM)

This process is done on the Ubuntu build VM, which has the necessary proxy configuration to access the internet and internal resources.

### a) Backend: `user-service`

The backend is a Python FastAPI application.

```bash
# Navigate to the user-service directory
cd ~/ai-shopping-platform/backend/user-service

# Run the Docker build command
# This command uses build arguments for proxies and JFrog credentials
docker build --pull=false \
  --build-arg http_proxy=http://blrproxy.ad.infosys.com:80 \
  --build-arg https_proxy=http://blrproxy.ad.infosys.com:443 \
  --build-arg EMAIL_ID=<your-email@infosys.com> \
  --build-arg JFROG_TOKEN=<your-jfrog-token> \
  -t user-service:v1.0.0 .
```

### b) Frontend: `frontend`

The frontend is a React application served by nginx. It uses a multi-stage build.

```bash
# Navigate to the frontend directory
cd ~/ai-shopping-platform/frontend

# Run the Docker build command
# The build process installs npm packages, builds the React app,
# and copies the static files into a lightweight nginx image.
docker build --pull=false \
  --build-arg http_proxy=http://blrproxy.ad.infosys.com:80 \
  --build-arg https_proxy=http://blrproxy.ad.infosys.com:443 \
  -t frontend:v1.4.0 .
```

---

## 3. Pushing Images to JFrog Artifactory

After building the images, they must be tagged with the full JFrog repository path and pushed.

```bash
# 1. Tag the backend image
docker tag user-service:v1.0.0 infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0

# 2. Push the backend image
docker push infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0

# 3. Tag the frontend image
docker tag frontend:v1.4.0 infyartifactory.jfrog.io/docker-local/ai-shopping-platform/frontend:v1.4.0

# 4. Push the frontend image
docker push infyartifactory.jfrog.io/docker-local/ai-shopping-platform/frontend:v1.4.0
```

---

## 4. Deployment to GKE Autopilot

This process is done from **Google Cloud Shell**.

### a) Accessing Images from GKE

GKE cannot pull images from a private registry like JFrog by default. We must provide it with credentials.

1.  **Create a Kubernetes Secret:** We create a secret named `jfrog-secret` that contains the username and token required to log in to `infyartifactory.jfrog.io`. This is a one-time setup per cluster.

    ```bash
    kubectl create secret docker-registry jfrog-secret \
      --docker-server=infyartifactory.jfrog.io \
      --docker-username=<your-jfrog-username> \
      --docker-password=<your-jfrog-token> \
      --docker-email=<your-email@infosys.com>
    ```

2.  **Reference the Secret in Deployments:** Our Kubernetes YAML files (`frontend.yaml` and `user-service-direct-psc.yaml`) contain a section that tells the pods to use this secret when pulling their images:

    ```yaml
    spec:
      imagePullSecrets:
        - name: jfrog-secret
      containers:
      - name: user-service
        image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/user-service:v1.0.0
    ```

### b) Applying the Kubernetes Manifests

With the images pushed and the secret created, we can deploy the application.

1.  **Upload Manifests:** Ensure the `k8s/` directory containing `frontend.yaml` and `user-service-direct-psc.yaml` is available in your Cloud Shell.

2.  **Apply the Manifests:** The `kubectl apply` command tells GKE to create or update the resources defined in the files.

    ```bash
    # Deploy the backend (creates the DB secret, deployment, and service)
    kubectl apply -f k8s/user-service-direct-psc.yaml

    # Deploy the frontend (creates the deployment and service)
    kubectl apply -f k8s/frontend.yaml
    ```

3.  **Verify the Deployment:** Watch the pods until they are in the `Running` state.

    ```bash
    # Watch the pods come online
    kubectl get pods -w

    # Check the logs to ensure they started without errors
    kubectl logs -l app=user-service
    kubectl logs -l app=user-service-front
    ```

At this point, the application is fully deployed and running on GKE, connected to Cloud SQL.

---

## 5. Accessing the Application (Login Screen)

Both services are deployed as `ClusterIP`, which means they are only reachable from inside the cluster. To open the login screen in your browser, use one of the following options.

### Option A — Port-forward (recommended for POC / demo)

Run from Cloud Shell:

```bash
kubectl port-forward svc/user-service-front 8080:80
```

Then click **Web Preview → Preview on port 8080** in the Cloud Shell toolbar. The login screen will appear.

### Option B — Expose via LoadBalancer (public IP)

```bash
kubectl patch svc user-service-front -p '{"spec":{"type":"LoadBalancer"}}'

# Wait until EXTERNAL-IP is no longer <pending>
kubectl get svc user-service-front -w
```

Open `http://<EXTERNAL-IP>` in any browser.

---

## 6. Daily Operations

Once deployed, the pods keep running 24/7 on GKE — you do **not** need to re-build images or re-apply YAMLs every day.

### Daily startup checklist (Cloud Shell)

```bash
# 1. Point kubectl at the cluster (once per fresh Cloud Shell session)
gcloud container clusters get-credentials ecommerce-poc-autopilot-opentofu \
  --region <your-region> --project pcs-gcp-cr-10055-prj-infy-hck

# 2. Check pods are healthy
kubectl get pods
# Expect STATUS = Running and READY = 1/1 for both pods

# 3. Check services exist
kubectl get svc

# 4. Open the app via port-forward
kubectl port-forward svc/user-service-front 8080:80
# → Cloud Shell toolbar → Web Preview → Preview on port 8080
```

### When you DO need to re-apply

| Situation | Action |
|---|---|
| Code change → new image tag (e.g. `v1.4.1`) | Edit YAML `image:` line → `kubectl apply -f ~/frontend.yaml` |
| Changed env vars or secrets in the YAML | `kubectl apply -f ~/<file>.yaml` |
| Pod stuck or crash-looping | `kubectl rollout restart deployment/<name>` |
| Deployment deleted by mistake | Re-run both `kubectl apply` commands |

### Troubleshooting commands

```bash
# Inspect a pod
kubectl describe pod <pod-name>

# Tail logs
kubectl logs -f -l app=user-service
kubectl logs -f -l app=user-service-front

# Clean restart
kubectl rollout restart deployment/user-service
kubectl rollout restart deployment/user-service-front
```

### Cost saving (optional)

Scale pods to zero at end of day to minimize Autopilot compute cost:

```bash
# End of day — stop
kubectl scale deployment user-service --replicas=0
kubectl scale deployment user-service-front --replicas=0

# Next morning — start
kubectl scale deployment user-service --replicas=1
kubectl scale deployment user-service-front --replicas=1
```
