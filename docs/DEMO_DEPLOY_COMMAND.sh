#!/bin/bash
# ===== DEMO DEPLOYMENT - Complete One-Command Setup =====
# Date: 2026-06-25
# Purpose: Deploy AI Shopping Platform to GKE with all corrections pre-applied
# Usage: Copy and paste entire block into Cloud Shell or terminal

# ===== SET CONFIG =====
PROJECT_ID="pcs-gcp-cr-10055-prj-infy-hck"
CLUSTER="ecommerce-poc-autopilot-opentofu"
REGION="asia-south1"

gcloud config set project "$PROJECT_ID"
gcloud container clusters get-credentials "$CLUSTER" --region="$REGION"
kubectl config current-context
kubectl get ns

# ===== CREATE AND APPLY MANIFEST =====
cat > /tmp/ecommerce-platform.yaml <<'EOF'
# ============================================================================
# ECOMMERCE PLATFORM - Single Kubernetes Manifest
# ============================================================================
---
apiVersion: v1
kind: Secret
metadata:
  name: product-service-db
  namespace: default
  labels:
    app: product-service
    component: database
type: Opaque
stringData:
  database_url: "postgresql://ECOMMERCEPOC:Test%40Password2026@100.96.9.216:5432/product_db?sslmode=require"

---
apiVersion: v1
kind: ConfigMap
metadata:
  name: product-service-config
  namespace: default
  labels:
    app: product-service
    component: configuration
data:
  gcs_public_base_url: "https://storage.googleapis.com"
  product_image_base_url: "https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets"

---
apiVersion: v1
kind: Secret
metadata:
  name: user-service-db
  namespace: default
  labels:
    app: user-app
    component: database
type: Opaque
stringData:
  database_url: "postgresql://ECOMMERCEPOC:Test%40Password2026@100.96.9.216:5432/ecommerceshopping-poc-dna?sslmode=require"
  jwt_secret: "your-jwt-secret-key-here"

---
apiVersion: batch/v1
kind: Job
metadata:
  name: product-service-db-migrate-table-design
  namespace: default
  labels:
    app: product-service
    job: db-migration
spec:
  backoffLimit: 1
  ttlSecondsAfterFinished: 3600
  template:
    metadata:
      labels:
        app: product-service
        job: db-migration
    spec:
      restartPolicy: Never
      imagePullSecrets:
        - name: jfrog-secret
      containers:
        - name: migrate
          image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend/product-service:dev-fcops-pl-182-6d18bf4-fixed4
          command: ["/bin/sh", "-c"]
          args:
            - alembic -c alembic.ini upgrade head
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: product-service-db
                  key: database_url
            - name: GCS_PUBLIC_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: product-service-config
                  key: gcs_public_base_url
            - name: PRODUCT_IMAGE_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: product-service-config
                  key: product_image_base_url
          resources:
            requests:
              memory: "128Mi"
              cpu: "100m"
            limits:
              memory: "256Mi"
              cpu: "500m"

---
apiVersion: batch/v1
kind: Job
metadata:
  name: user-service-db-migrate-fcops72
  namespace: default
  labels:
    app: user-app
    job: db-migration
spec:
  backoffLimit: 1
  ttlSecondsAfterFinished: 3600
  template:
    metadata:
      labels:
        app: user-app
        job: db-migration
    spec:
      restartPolicy: Never
      imagePullSecrets:
        - name: jfrog-secret
      containers:
        - name: migrate
          image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend/user-service:dev-fcops-pl-182-6d18bf4-fixed4
          command: ["/bin/sh", "-c"]
          args:
            - alembic -c alembic.ini upgrade head
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: user-service-db
                  key: database_url
          resources:
            requests:
              memory: "128Mi"
              cpu: "100m"
            limits:
              memory: "256Mi"
              cpu: "500m"

---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: product-service
  namespace: default
  labels:
    app: product-service
    component: api-server
spec:
  replicas: 1
  selector:
    matchLabels:
      app: product-service
  template:
    metadata:
      labels:
        app: product-service
        component: api-server
    spec:
      imagePullSecrets:
        - name: jfrog-secret
      serviceAccountName: backend-ksa
      containers:
        - name: product-service
          image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend/product-service:dev-fcops-pl-182-6d18bf4-fixed4
          ports:
            - containerPort: 8000
              name: http
              protocol: TCP
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: product-service-db
                  key: database_url
            - name: GCS_PUBLIC_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: product-service-config
                  key: gcs_public_base_url
            - name: PRODUCT_IMAGE_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: product-service-config
                  key: product_image_base_url
            - name: GOOGLE_CLOUD_PROJECT
              value: "pcs-gcp-cr-10055-prj-infy-hck"
            - name: GCS_SIGNED_URLS_ENABLED
              value: "true"
            - name: GCS_SIGNED_URL_TTL_SECONDS
              value: "1800"
            - name: NO_PROXY
              value: "metadata.google.internal,*.googleapis.com,iamcredentials.googleapis.com"
            - name: no_proxy
              value: "metadata.google.internal,*.googleapis.com,iamcredentials.googleapis.com"
          resources:
            requests:
              memory: "128Mi"
              cpu: "100m"
            limits:
              memory: "256Mi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /api/v1/categories/health
              port: http
            initialDelaySeconds: 30
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /api/v1/categories/health
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 2

---
apiVersion: v1
kind: Service
metadata:
  name: product-service
  annotations:
    cloud.google.com/neg: '{"ingress": true}'
  namespace: default
  labels:
    app: product-service
spec:
  type: ClusterIP
  selector:
    app: product-service
  ports:
    - port: 80
      targetPort: 8000
      protocol: TCP
      name: http

---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: user-service
  namespace: default
  labels:
    app: user-app
    component: api-server
spec:
  replicas: 1
  selector:
    matchLabels:
      app: user-app
  template:
    metadata:
      labels:
        app: user-app
        component: api-server
    spec:
      imagePullSecrets:
        - name: jfrog-secret
      serviceAccountName: backend-ksa
      containers:
        - name: user-service
          image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend/user-service:dev-fcops-pl-182-6d18bf4-fixed4
          command: ["uvicorn"]
          args: ["app.main:app", "--host", "0.0.0.0", "--port", "5000"]
          ports:
            - containerPort: 5000
              name: http
              protocol: TCP
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: user-service-db
                  key: database_url
            - name: JWT_SECRET_KEY
              valueFrom:
                secretKeyRef:
                  name: user-service-db
                  key: jwt_secret
          resources:
            requests:
              memory: "128Mi"
              cpu: "100m"
            limits:
              memory: "256Mi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 30
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 2

---
apiVersion: v1
kind: Service
metadata:
  name: user-app
  annotations:
    cloud.google.com/neg: '{"ingress": true}'
  namespace: default
  labels:
    app: user-app
spec:
  type: ClusterIP
  selector:
    app: user-app
  ports:
    - port: 80
      targetPort: 5000
      protocol: TCP
      name: http

---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: user-service-front
  namespace: default
  labels:
    app: user-service-front
    component: web-ui
spec:
  replicas: 1
  selector:
    matchLabels:
      app: user-service-front
  template:
    metadata:
      labels:
        app: user-service-front
        component: web-ui
    spec:
      imagePullSecrets:
        - name: jfrog-secret
      containers:
        - name: frontend
          image: infyartifactory.jfrog.io/docker-local/ai-shopping-platform/frontend:dev-fcops-pl-182-6d18bf4-fixed4
          ports:
            - containerPort: 80
              name: http
              protocol: TCP
          resources:
            requests:
              memory: "64Mi"
              cpu: "50m"
            limits:
              memory: "128Mi"
              cpu: "200m"
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 2

---
apiVersion: v1
kind: Service
metadata:
  name: user-service-front
  annotations:
    cloud.google.com/neg: '{"ingress": true}'
  namespace: default
  labels:
    app: user-service-front
spec:
  type: ClusterIP
  selector:
    app: user-service-front
  ports:
    - port: 80
      targetPort: 80
      protocol: TCP
      name: http
EOF

# ===== APPLY AND VALIDATE =====
kubectl apply -f /tmp/ecommerce-platform.yaml
kubectl get deploy,svc,job -n default
kubectl get pods -n default
kubectl rollout status deployment/product-service -n default --timeout=300s
kubectl rollout status deployment/user-service -n default --timeout=300s
kubectl rollout status deployment/user-service-front -n default --timeout=300s

# ===== DEMO READY CHECK =====
kubectl port-forward -n default svc/user-service-front 8080:80 &
sleep 3
curl -i http://127.0.0.1:8080/product-api/api/v1/categories | head -n 20
