# Jira Update - Intelligent Search (Day 1) Implementation Log

## Summary
Implemented and validated AI intent extraction for natural-language search queries in `product-service` using Vertex Gemini with deterministic fallback behavior.

---

## 1. Branch and Code Setup

### Branch creation
```bash
git checkout -B develop origin/develop
git checkout -b feature/ai-intelligent-search-mvp
```

### Files added/updated
- `backend/product-service/app/ai_intent.py` (new)
- `backend/product-service/app/routes/search_routes.py`
- `backend/product-service/app/schemas.py`
- `backend/product-service/requirements.txt`

### Commit and push
```bash
git add backend/product-service/app/ai_intent.py \
        backend/product-service/app/routes/search_routes.py \
        backend/product-service/app/schemas.py \
        backend/product-service/requirements.txt
git commit -m "feat(search): add AI intent endpoint with Vertex Gemini and fallback parser"
git push -u origin feature/ai-intelligent-search-mvp
```

---

## 2. API Added

### Endpoint
- `POST /api/v1/search/intent`

### Response contract
- `intent`
- `categories`
- `keywords`
- `price_hint`
- `source`
- `fallback_used`
- `latency_ms`

---

## 3. Local Smoke Test

### Start service
```bash
cd backend/product-service
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

### Test API
```bash
curl -s -X POST "http://127.0.0.1:8001/api/v1/search/intent" \
-H "Content-Type: application/json" \
-d '{"query":"I am going to move out from one place to another place"}'
```

---

## 4. Container Build and Deployment (Feature Branch)

### Update deployment image in GKE
```bash
kubectl -n default set image deployment/product-app \
product-service=infyartifactory.jfrog.io/docker-local/ai-shopping-platform/backend/product-service:<tag>
kubectl -n default rollout status deployment/product-app --timeout=300s
```

### Post-rollout checks
```bash
kubectl -n default get pods -l app=product-app
kubectl -n default logs deploy/product-app -c product-service --tail=100
kubectl -n default describe deploy product-app
```

---

## 5. Runtime Auth (Workload Identity + IAM)

### Check KSA used by deployment
```bash
kubectl -n default get deploy product-app -o jsonpath="{.spec.template.spec.serviceAccountName}"; echo
```
Result: `backend-ksa`

### Check KSA -> GSA mapping
```bash
kubectl -n default get sa backend-ksa -o yaml | grep iam.gke.io/gcp-service-account
```
Result: `ecommerce-backend-sa@pcs-gcp-cr-10055-prj-infy-hck.iam.gserviceaccount.com`

### Add workload identity binding
```bash
gcloud iam service-accounts add-iam-policy-binding \
ecommerce-backend-sa@pcs-gcp-cr-10055-prj-infy-hck.iam.gserviceaccount.com \
--project pcs-gcp-cr-10055-prj-infy-hck \
--role roles/iam.workloadIdentityUser \
--member "serviceAccount:pcs-gcp-cr-10055-prj-infy-hck.svc.id.goog[default/backend-ksa]"
```

### Grant Vertex role to runtime GSA
```bash
gcloud projects add-iam-policy-binding pcs-gcp-cr-10055-prj-infy-hck \
--member "serviceAccount:ecommerce-backend-sa@pcs-gcp-cr-10055-prj-infy-hck.iam.gserviceaccount.com" \
--role "roles/aiplatform.user"
```

---

## 6. Proxy/Network Fix in GKE

Initial fallback reason in logs showed proxy DNS failure for corporate proxy host.

### Clear proxy env vars on deployment
```bash
kubectl -n default set env deploy/product-app \
http_proxy= \
https_proxy= \
HTTP_PROXY= \
HTTPS_PROXY= \
NO_PROXY='*' \
no_proxy='*'

kubectl -n default rollout restart deploy/product-app
kubectl -n default rollout status deploy/product-app --timeout=300s
```

### Verify effective proxy env
```bash
kubectl -n default exec deploy/product-app -c product-service -- env | grep -i proxy
```

---

## 7. Vertex Runtime Configuration

### Set Vertex env vars on deployment
```bash
kubectl -n default set env deploy/product-app \
GOOGLE_CLOUD_PROJECT=pcs-gcp-cr-10055-prj-infy-hck \
VERTEX_PROJECT_ID=pcs-gcp-cr-10055-prj-infy-hck \
VERTEX_LOCATION=global \
VERTEX_INTENT_MODEL=gemini-3.5-flash

kubectl -n default rollout restart deploy/product-app
kubectl -n default rollout status deploy/product-app --timeout=300s
```

---

## 8. Final Validation

### API validation call
```bash
curl -s -X POST "http://127.0.0.1:8001/api/v1/search/intent" \
-H "Content-Type: application/json" \
-d '{"query":"I am going to move out from one place to another place"}'
```

### Final observed result
- `"source": "gemini"`
- `"fallback_used": false`

---

## 9. Outcome

1. Day 1 objective completed.
2. AI intent extraction endpoint is live and validated in GKE.
3. Vertex Gemini path is active.
4. Deterministic fallback path remains available for resiliency.
5. Existing service health and DB-backed product service behavior remain stable.

---

## 10. Pending Next Phase (Day 2/Day 3)

1. Integrate intent output into product retrieval/ranking flow.
2. Wire frontend search flow to use `/api/v1/search/intent`.
3. Return context-aware product results for sentence-based queries (not only raw lexical search).
