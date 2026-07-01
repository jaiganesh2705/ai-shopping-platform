# Local Development Setup Guide

## Quick Start (5 minutes)

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### 1. Clone Repository
```bash
git clone https://github.com/Infosys-GithubCopilot-backup/ai-shopping-platform.git
cd ai-shopping-platform
```

### 2. Setup Frontend
```bash
cd frontend
npm install
npm run dev
# Frontend runs on http://localhost:5175
```

### 3. Setup User Service
```bash
cd backend/user-service
python -m venv venv
# On Windows:
.\venv\Scripts\Activate.ps1
# On Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# User Service runs on http://localhost:8000
```

### 4. Setup Product Service
```bash
cd backend/product-service
set PYTHONPATH=C:\Project\ai-shopping-platform\backend\product-service
# (On Mac/Linux: export PYTHONPATH=...)

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
# Product Service runs on http://localhost:8001
```

### 5. Create .env File
```bash
# Copy template
cp .env.example .env

# Edit .env - leave most settings blank for local development
# Key settings for local:
ENVIRONMENT=local
# Leave DATABASE_URL empty (uses SQLite)
# Leave SMTP_HOST empty (uses mock email)
SMS_PROVIDER=mock
```

### 6. Access Application
- **Frontend**: http://localhost:5175
- **User Service Docs**: http://localhost:8000/docs
- **Product Service Docs**: http://localhost:8001/docs

## OTP Testing

### Getting OTP Code
When you request OTP in login, check the **user-service terminal**:

```
[MOCK EMAIL] OTP for jaiganesh.j@infosys.com: 670852
```

Copy the 6-digit code and enter it in the login form.

## Database

### User Database (users.db)
- Location: `backend/user-service/users.db`
- Type: SQLite
- Tables: users, user_sessions, user_addresses, user_otps
- Reset: Delete the file and restart user-service

### Product Database (products.db)
- Location: `backend/product-service/products.db`
- Type: SQLite
- Pre-populated with 60 furniture products
- Reset: Delete the file, restart product-service, run seed scripts

## Common Issues

### Port Already In Use
```bash
# Windows - find and kill process on port
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Mac/Linux
lsof -i :8000
kill -9 <PID>
```

### Module Not Found
```bash
# Make sure virtual environment is activated
python --version  # Should match 3.11+
pip list | grep fastapi  # Should see packages

# Reinstall if needed
pip install -r requirements.txt
```

### CORS Errors
- Frontend on :5175 → Microservices on :8000, :8001
- CORS already configured in `backend/*/app/main.py`
- If new endpoint added, update CORS origins

## Project Structure

```
ai-shopping-platform/
├── frontend/                    # React + Vite
│   ├── src/
│   │   ├── components/         # Auth components
│   │   ├── pages/              # Home, Search, Category
│   │   ├── services/           # API client
│   │   └── App.jsx             # Entry point
│   └── package.json
│
├── backend/
│   ├── user-service/           # FastAPI (port 8000)
│   │   ├── app/
│   │   │   ├── main.py         # FastAPI app
│   │   │   ├── models.py       # Database models
│   │   │   ├── routes/         # Endpoints
│   │   │   └── database.py     # SQLite/PostgreSQL
│   │   └── requirements.txt
│   │
│   └── product-service/        # FastAPI (port 8001)
│       ├── app/
│       │   ├── main.py         # FastAPI app
│       │   ├── models.py       # Product models
│       │   └── routes/         # Search, categories
│       └── requirements.txt
│
└── docs/
    ├── GKE_DEPLOYMENT_GUIDE.md
    ├── DEVELOPMENT_SETUP.md
    └── API_DOCUMENTATION.md
```

## Development Workflow

### Feature Branch
```bash
git checkout -b feature/your-feature
# Make changes
git add .
git commit -m "feat: description"
git push origin feature/your-feature
```

### Code Changes
1. **Frontend changes** → Auto-reload via Vite dev server
2. **Backend changes** → Auto-reload via uvicorn --reload
3. **Database changes** → Alembic migrations in `alembic/versions/`

### Testing
```bash
# User Service API
curl http://localhost:8000/docs

# Product Service API
curl http://localhost:8001/docs

# Frontend
http://localhost:5175
```

## Next Development

When you're ready to deploy to GKE:

1. Ensure feature branch is merged to `main`
2. Create separate `feature/gke-cloud-config` branch
3. Update configs for Cloud SQL, GCS, etc.
4. Follow `docs/GKE_DEPLOYMENT_GUIDE.md`
5. Test in GKE staging environment
6. Merge GKE config branch to `main`

## Useful Commands

### Reset Everything
```bash
# Stop all services (Ctrl+C in each terminal)

# Clean databases
rm backend/user-service/users.db
rm backend/product-service/products.db

# Restart services
# Terminal 1:
cd frontend && npm run dev

# Terminal 2:
cd backend/user-service && uvicorn app.main:app --reload --port 8000

# Terminal 3:
cd backend/product-service && uvicorn app.main:app --reload --port 8001
```

### View Logs
```bash
# Frontend (Vite terminal) - shows build warnings, HMR updates
# User Service - shows OTP codes, database queries
# Product Service - shows search queries, API requests
```

### Database Reset (Migrations)
```bash
cd backend/user-service
alembic upgrade head  # Apply migrations
```

## Support

- **Frontend Issues**: Check browser console (F12)
- **Backend Issues**: Check service terminal output
- **Database Issues**: Check .db file permissions
- **API Issues**: Visit `/docs` endpoint for Swagger UI
