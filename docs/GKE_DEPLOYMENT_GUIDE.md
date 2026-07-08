# GKE Deployment Guide

## Overview

This document outlines how to deploy the AI Shopping Platform to Google Kubernetes Engine (GKE) with Cloud SQL and Google Cloud Storage.

## Current Local Setup (Development)

```
┌─────────────────────────────────────────┐
│         Local Development               │
├─────────────────────────────────────────┤
│ Frontend:      Vite on :5175            │
│ User Service:  Uvicorn on :8000         │
│ Product Service: Uvicorn on :8001       │
│ Database:      SQLite (./users.db)      │
│ Images:        Local files + SVG        │
└─────────────────────────────────────────┘
```

## Target GKE Setup

```
┌──────────────────────────────────────────────────────┐
│              Google Cloud Platform (GCP)             │
├──────────────────────────────────────────────────────┤
│ ┌────────────────────────────────────────────────┐  │
│ │         Google Kubernetes Engine (GKE)         │  │
│ ├────────────────────────────────────────────────┤  │
│ │ Frontend Deployment (Cloud Run or GKE)         │  │
│ │ User Service Deployment (GKE)                  │  │
│ │ Product Service Deployment (GKE)               │  │
│ └────────────────────────────────────────────────┘  │
│                       ↓                              │
│ ┌────────────────────────────────────────────────┐  │
│ │         Cloud SQL (PostgreSQL)                 │  │
│ │  ├─ users.db                                   │  │
│ │  └─ products.db                                │  │
│ └────────────────────────────────────────────────┘  │
│                       ↓                              │
│ ┌────────────────────────────────────────────────┐  │
│ │      Google Cloud Storage (GCS)                │  │
│ │  ├─ Furniture images                           │  │
│ │  └─ Product photos                             │  │
│ └────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────┘
```

## Step-by-Step Deployment

### Phase 1: GCP Project Setup

1. **Create GCP Project**
   ```bash
   gcloud projects create ai-shopping-platform --name "AI Shopping Platform"
   gcloud config set project ai-shopping-platform
   ```

2. **Enable Required APIs**
   ```bash
   gcloud services enable container.googleapis.com
   gcloud services enable sqladmin.googleapis.com
   gcloud services enable storage-api.googleapis.com
   gcloud services enable compute.googleapis.com
   ```

3. **Create Cloud SQL Instance**
   ```bash
   gcloud sql instances create ecommerce-postgres \
     --database-version=POSTGRES_14 \
     --tier=db-f1-micro \
     --region=us-central1 \
     --no-backup
   ```

4. **Create databases**
   ```bash
   gcloud sql databases create users_db --instance=ecommerce-postgres
   gcloud sql databases create products_db --instance=ecommerce-postgres
   ```

5. **Create Cloud SQL user**
   ```bash
   gcloud sql users create appuser \
     --instance=ecommerce-postgres \
     --password=YOUR-SECURE-PASSWORD
   ```

### Phase 2: Cloud Storage Setup

1. **Create GCS Bucket**
   ```bash
   gsutil mb gs://ai-shopping-platform-assets
   ```

2. **Upload product images**
   ```bash
   gsutil -m cp -r ./data/images/* gs://ai-shopping-platform-assets/
   ```

3. **Make bucket publicly readable** (if needed for development)
   ```bash
   gsutil iam ch serviceAccount:YOUR-GKE-SA@PROJECT.iam.gserviceaccount.com:objectViewer gs://ai-shopping-platform-assets
   ```

### Phase 3: GKE Cluster Setup

1. **Create GKE Cluster**
   ```bash
   gcloud container clusters create ai-shopping-platform \
     --zone us-central1-a \
     --num-nodes=2 \
     --machine-type=n1-standard-2 \
     --enable-stackdriver-kubernetes
   ```

2. **Get cluster credentials**
   ```bash
   gcloud container clusters get-credentials ai-shopping-platform \
     --zone us-central1-a
   ```

3. **Create namespace**
   ```bash
   kubectl create namespace ecommerce
   ```

### Phase 4: Kubernetes Secrets & Config

1. **Create Cloud SQL Secrets**
   ```bash
   kubectl create secret generic cloud-sql-credentials \
     --from-file=key.json=./YOUR-GCP-KEY.json \
     -n ecommerce
   
   kubectl create secret generic user-service-db \
     --from-literal=database_url='postgresql://appuser:PASSWORD@CLOUD_SQL_IP:5432/users_db?sslmode=require' \
     -n ecommerce
   
   kubectl create secret generic product-service-db \
     --from-literal=database_url='postgresql://appuser:PASSWORD@CLOUD_SQL_IP:5432/products_db?sslmode=require' \
     -n ecommerce
   ```

2. **Create ConfigMaps**
   ```bash
   kubectl create configmap app-config \
     --from-literal=ENVIRONMENT=gke \
     --from-literal=GCS_PUBLIC_BASE_URL=https://storage.googleapis.com \
     --from-literal=PRODUCT_IMAGE_BASE_URL=gs://ai-shopping-platform-assets \
     --from-literal=GOOGLE_CLOUD_PROJECT=YOUR-PROJECT-ID \
     -n ecommerce
   ```

3. **Create SMTP Secret** (if using Gmail)
   ```bash
   kubectl create secret generic smtp-credentials \
     --from-literal=SMTP_HOST=smtp.gmail.com \
     --from-literal=SMTP_PORT=587 \
     --from-literal=SMTP_USER=YOUR-EMAIL@gmail.com \
     --from-literal=SMTP_PASSWORD=YOUR-APP-PASSWORD \
     --from-literal=FROM_EMAIL=YOUR-EMAIL@gmail.com \
     -n ecommerce
   ```

### Phase 5: Deploy Services

1. **Update k8s manifests** with actual GCP values:
   - `k8s/ecommerce-platform.yaml`
   - Replace `<CLOUD_SQL_IP>` with actual Cloud SQL IP
   - Replace `<BUCKET_NAME>` with actual GCS bucket
   - Replace `<PROJECT_ID>` with your GCP project

2. **Deploy to GKE**
   ```bash
   kubectl apply -f k8s/ecommerce-platform.yaml -n ecommerce
   ```

3. **Verify deployments**
   ```bash
   kubectl get deployments -n ecommerce
   kubectl get pods -n ecommerce
   kubectl logs -n ecommerce -l app=user-app --follow
   ```

## Environment Variables for GKE

Update your `.env` file for GKE deployment:

```
ENVIRONMENT=gke
DATABASE_URL=postgresql://appuser:PASSWORD@CLOUD_SQL_IP:5432/users_db?sslmode=require
GCS_PUBLIC_BASE_URL=https://storage.googleapis.com
PRODUCT_IMAGE_BASE_URL=gs://ai-shopping-platform-assets
GOOGLE_CLOUD_PROJECT=YOUR-PROJECT-ID
SMTP_HOST=smtp.gmail.com
SMTP_USER=YOUR-EMAIL@gmail.com
SMTP_PASSWORD=YOUR-APP-PASSWORD
JWT_SECRET=YOUR-SECRET
```

## Running Database Migrations in GKE

1. **Port-forward Cloud SQL**
   ```bash
   cloud_sql_proxy -instances=YOUR-PROJECT:us-central1:ecommerce-postgres=tcp:5432
   ```

2. **Run migrations locally**
   ```bash
   cd backend/user-service
   DATABASE_URL="postgresql://appuser:PASSWORD@localhost:5432/users_db" alembic upgrade head
   ```

   Or create a Kubernetes Job to run migrations:
   ```yaml
   apiVersion: batch/v1
   kind: Job
   metadata:
     name: user-service-migrate
     namespace: ecommerce
   spec:
     template:
       spec:
         containers:
         - name: migrate
           image: YOUR-IMAGE:latest
           command: ["alembic", "upgrade", "head"]
           env:
           - name: DATABASE_URL
             valueFrom:
               secretKeyRef:
                 name: user-service-db
                 key: database_url
         restartPolicy: Never
   ```

## Local Development with GKE Config

To test your app locally with GKE configuration:

1. **Set environment variables**
   ```bash
   $env:ENVIRONMENT="local"  # Keep as local for development
   $env:DATABASE_URL="sqlite:///./users.db"
   $env:SMS_PROVIDER="mock"
   # Leave SMTP_HOST empty for mock email
   ```

2. **Run services locally**
   ```bash
   cd frontend && npm run dev
   cd backend/user-service && uvicorn app.main:app --reload --port 8000
   cd backend/product-service && uvicorn app.main:app --reload --port 8001
   ```

## Switching Between Local and GKE

| Setting | Local | GKE |
|---------|-------|-----|
| ENVIRONMENT | local | gke |
| DATABASE_URL | sqlite:///./users.db | postgresql://... |
| SMTP_HOST | (empty - mock) | smtp.gmail.com |
| IMAGE_URL | local/SVG | gs://bucket/path |
| Ports | 5175, 8000, 8001 | Service IPs |

## Troubleshooting

### Cloud SQL Connection Issues
```bash
# Test connectivity
gcloud sql connect ecommerce-postgres --user=appuser

# Check service account permissions
gcloud sql instances describe ecommerce-postgres
```

### GCS Permission Issues
```bash
# Grant Cloud SQL service account GCS access
gcloud projects add-iam-policy-binding YOUR-PROJECT \
  --member=serviceAccount:YOUR-SA@PROJECT.iam.gserviceaccount.com \
  --role=roles/storage.objectViewer
```

### Pod Logs
```bash
kubectl logs -n ecommerce POD_NAME
kubectl describe pod -n ecommerce POD_NAME
```

## Monitoring

1. **Check pod status**
   ```bash
   kubectl get pods -n ecommerce
   ```

2. **View logs**
   ```bash
   kubectl logs -n ecommerce -l app=user-app --tail=100 --follow
   ```

3. **Check resource usage**
   ```bash
   kubectl top pods -n ecommerce
   ```

## Rollback

If deployment fails:

```bash
kubectl rollout history deployment/user-app -n ecommerce
kubectl rollout undo deployment/user-app -n ecommerce
```

## Next Steps

1. Update Docker images in `k8s/ecommerce-platform.yaml` with your registry
2. Set up CI/CD pipeline to auto-build and push images
3. Configure ingress for external access
4. Set up monitoring and logging with Stackdriver
5. Configure SSL certificates with Let's Encrypt or Google-managed certs
