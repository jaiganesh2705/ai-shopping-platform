# AI Shopping Platform Demo Runbook

This file is a practical runbook for tomorrow's demo so you can reproduce the same working result quickly.

## 1) Demo Goal

- Home page opens from frontend service
- Category and product images load correctly
- Clicking a subcategory opens product list with images
- Product Service, User Service, and Frontend are all healthy

## 2) Known Good Architecture

- Frontend service name: user-service-front (service port 80)
- Product API service name: product-service (service port 80)
- User API service name: user-app (service port 80)
- Product container app port: 8000
- Product health endpoint: /api/v1/categories/health
- Product categories endpoint: /api/v1/categories
- Signed GCS URLs must be enabled for private bucket image access

## 3) Prerequisites

- You are authenticated in gcloud and kubectl
- You have access to the target GKE cluster
- Namespace is default
- JFrog image pull secret exists as jfrog-secret
- Database credentials and PSC IP are correct in product-service-db and user-service-db secrets

## 4) Cluster Setup

Run this first.

~~~bash
PROJECT_ID="pcs-gcp-cr-10055-prj-infy-hck"
CLUSTER="ecommerce-poc-autopilot-opentofu"
REGION="asia-south1"

gcloud config set project "$PROJECT_ID"
gcloud container clusters get-credentials "$CLUSTER" --region="$REGION"
kubectl config current-context
kubectl get ns
~~~

## 5) Apply Manifest

If you already have the corrected file locally, apply it directly.

~~~bash
kubectl apply -f /tmp/ecommerce-platform.yaml
kubectl get deploy,svc,job -n default
~~~

## 6) Critical Runtime Fixes (Must Match)

Even if manifest is applied, verify these exact values.

### 6.1 Product Service Deployment and Service

~~~bash
# Product deployment probes and port
kubectl patch deployment product-service -n default --type='json' -p='[
  {"op":"replace","path":"/spec/template/spec/containers/0/ports/0/containerPort","value":8000},
  {"op":"replace","path":"/spec/template/spec/containers/0/livenessProbe/httpGet/path","value":"/api/v1/categories/health"},
  {"op":"replace","path":"/spec/template/spec/containers/0/livenessProbe/httpGet/port","value":8000},
  {"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/api/v1/categories/health"},
  {"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/port","value":8000}
]'

# Product service target
kubectl patch svc product-service -n default --type='merge' -p='{"spec":{"selector":{"app":"product-service"},"ports":[{"name":"http","port":80,"protocol":"TCP","targetPort":8000}]}}'
~~~

### 6.2 User and Frontend Service Selectors

~~~bash
kubectl patch svc user-app -n default --type='merge' -p='{"spec":{"selector":{"app":"user-app"},"ports":[{"name":"http","port":80,"protocol":"TCP","targetPort":5000}]}}'

kubectl patch svc user-service-front -n default --type='merge' -p='{"spec":{"selector":{"app":"user-service-front"},"ports":[{"name":"http","port":80,"protocol":"TCP","targetPort":80}]}}'
~~~

### 6.3 Signed URL Environment

~~~bash
kubectl set env deployment/product-service -n default \
  GCS_SIGNED_URLS_ENABLED=true \
  GCS_SIGNED_URL_TTL_SECONDS=1800
~~~

## 7) Database Secret Validation

Product DB secret must not contain placeholders.

~~~bash
DB_URL=$(kubectl get secret product-service-db -n default -o jsonpath='{.data.database_url}' | base64 -d)
echo "$DB_URL" | sed -E 's#(postgresql://)[^:]+:[^@]+@#\1***:***@#'
~~~

Expected host format in output:

- Uses PSC IP, not placeholder text
- Example host used during debug: 100.96.9.216

If needed, replace product secret:

~~~bash
kubectl create secret generic product-service-db \
  -n default \
  --from-literal=database_url='postgresql://ECOMMERCEPOC:REPLACE_URLENCODED_PASSWORD@REPLACE_PSC_IP:5432/product_db?sslmode=require' \
  --dry-run=client -o yaml | kubectl apply -f -
~~~

## 8) Restart and Health Validation

~~~bash
kubectl rollout restart deployment/product-service -n default
kubectl rollout restart deployment/user-service -n default
kubectl rollout restart deployment/user-service-front -n default

kubectl rollout status deployment/product-service -n default --timeout=300s
kubectl rollout status deployment/user-service -n default --timeout=300s
kubectl rollout status deployment/user-service-front -n default --timeout=300s

kubectl get pods -n default
kubectl get svc -n default
~~~

## 9) Port Forward for Demo

Run each in separate terminal tabs.

Terminal A (frontend):

~~~bash
kubectl port-forward -n default svc/user-service-front 8080:80
~~~

Terminal B (product service direct check):

~~~bash
kubectl port-forward -n default svc/product-service 9001:80
~~~

If port conflict occurs:

~~~bash
pkill -f "kubectl port-forward" || true
~~~

## 10) Functional Checks Before Demo

### 10.1 Product Service Health

~~~bash
curl -i http://127.0.0.1:9001/api/v1/categories/health | head -n 20
~~~

Expected: HTTP 200

### 10.2 Categories Through Frontend Proxy

~~~bash
curl -i http://127.0.0.1:8080/product-api/api/v1/categories | head -n 30
~~~

Expected: HTTP 200 and application/json

### 10.3 Signed URL Presence

~~~bash
URL=$(curl -s http://127.0.0.1:8080/product-api/api/v1/categories | jq -r '.items[].sub_categories[]?.thumbnail_url // empty' | head -n 1)
echo "$URL"
echo "$URL" | egrep 'X-Goog-Algorithm|X-Goog-Credential|X-Goog-Signature' && echo "SIGNED URL OK" || echo "SIGNED URL MISSING"
~~~

Expected: SIGNED URL OK

## 11) UI Demo Flow

1. Open http://127.0.0.1:8080
2. Confirm category thumbnails render
3. Click any subcategory card
4. Confirm product modal opens with product images and prices
5. Open product details and verify similar product images

## 12) Fast Troubleshooting

### Problem: Category API returns 500

Checks:

~~~bash
kubectl logs -n default -l app=product-service --tail=300
~~~

Typical causes:

- DB secret has placeholder values
- PSC IP not reachable

### Problem: Images still blank but API is 200

Checks:

~~~bash
kubectl logs -n default -l app=product-service --tail=300 | egrep -i 'signed|getAccessToken|Unable to generate signed URL|403'
~~~

Fix:

- Ensure GCS_SIGNED_URLS_ENABLED=true
- Ensure Workload Identity and IAM bindings are correct for signing and object read

### Problem: Port forward fails

Fix:

~~~bash
pkill -f "kubectl port-forward" || true
~~~

Then restart forwards on 8080 and 9001.

## 13) Demo Day Quick Command Pack

~~~bash
kubectl get deploy,svc,pods -n default
kubectl rollout status deployment/product-service -n default --timeout=300s
kubectl rollout status deployment/user-service -n default --timeout=300s
kubectl rollout status deployment/user-service-front -n default --timeout=300s
kubectl port-forward -n default svc/user-service-front 8080:80
~~~

In another tab:

~~~bash
curl -i http://127.0.0.1:8080/product-api/api/v1/categories | head -n 20
~~~

If this is HTTP 200, you are demo ready.