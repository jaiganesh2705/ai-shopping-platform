# Local Dev Branch Guide (OTP + Images + SQLite)

This guide is for branch **feature/otp-authentication-login-profile**.
Follow these steps every time you switch back to this branch so data/images/auth work consistently.

## 0) One-command restore (recommended)

```powershell
./scripts/restore-local-dev.ps1 -Force
```

Optional flags:

- `-SkipDbRestore` : restore only `.env` files
- `-Force` : overwrite existing targets

## 1) Use branch

```powershell
git checkout feature/otp-authentication-login-profile
```

## 2) Restore local env files

```powershell
Copy-Item backend/user-service/.env.local-dev backend/user-service/.env -Force
Copy-Item backend/product-service/.env.local-dev backend/product-service/.env -Force
```

## 3) Start services (three terminals)

Terminal A (user-service):

```powershell
cd backend/user-service
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal B (product-service):

```powershell
cd backend/product-service
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Terminal C (frontend):

```powershell
cd frontend
npx vite --host 127.0.0.1 --port 5175 --strictPort
```

## 4) Health checks

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8000/" -UseBasicParsing | Select-Object -ExpandProperty StatusCode
Invoke-WebRequest -Uri "http://127.0.0.1:8001/api/v1/categories/health" -UseBasicParsing | Select-Object -ExpandProperty StatusCode
Invoke-WebRequest -Uri "http://127.0.0.1:5175/" -UseBasicParsing | Select-Object -ExpandProperty StatusCode
```

Expected result: all should print `200`.

## 5) Why this branch is stable now

- Product/User services use deterministic SQLite defaults (service-local DB files).
- Product service serves local images from `LOCAL_IMAGE_PATH` via `/images/...`.
- OTP login is resilient for quick double-submit behavior in demo flow.
- Profile menu is click-based and Sign out returns to home.

## 6) If data looks missing after branch switch

Check these files exist and have non-zero size:

- `backend/user-service/users.db`
- `backend/product-service/products.db`

If needed, restore from backup:

```powershell
Copy-Item backups/latest/backend/user-service/users.db backend/user-service/users.db -Force
Copy-Item backups/latest/backend/product-service/products.db backend/product-service/products.db -Force
```
