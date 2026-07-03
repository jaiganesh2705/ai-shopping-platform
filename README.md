# AI Shopping Agent – POC Project

## 📌 Overview
This project is a Proof of Concept (POC) for an AI-driven shopping platform built using:

- Frontend: React
- Backend: FastAPI (Microservices)
- Containerization: Docker
- CI/CD: Cloud Build
- Image Registry: JFrog Artifactory
- Deployment: Google Kubernetes Engine (GKE)
- API Gateway: Apigee
- Database: Cloud SQL (later phase)

---

## 🏗️ Architecture (High Level)

Frontend → Apigee → GKE Microservices → Cloud SQL

---

## 🚀 Features (Phase 1)
- User Registration
- User Login
- Basic UI Integration

---

## ⚙️ Tech Stack

| Layer | Technology |
|------|------------|
| Frontend | React |
| Backend | FastAPI |
| CI/CD | Cloud Build |
| Container | Docker |
| Registry | JFrog |
| Deployment | GKE |
| Gateway | Apigee |

---

## 📦 Project Structure
project-root/
│
├── frontend/
├── backend/
│   └── user-service/
├── README.md
├── architecture.md
└── plan.md

---

## 🧠 Development Approach

1. Build locally (frontend + backend)
2. Add Docker
3. Push image to JFrog
4. Deploy in GKE
5. Integrate Apigee
6. Add Cloud SQL (later)

---

## ✅ Status

POC in progress 🚀

---

## 📘 Recommendation MVP Documentation

Implementation and rollout guide for Phase 2 event-driven recommendations:
1. [backend/product-service/RECOMMENDATIONS_MVP_README.md](backend/product-service/RECOMMENDATIONS_MVP_README.md)

---

## 🐳 Day 6-7: Docker Build & Push to JFrog

### Prerequisites on Ubuntu VM
- Docker installed (`docker --version`)
- Git installed & repo cloned
- JFrog Artifactory access configured

### Steps

**1. Push code from Windows (develop branch):**
```bash
git push origin develop
```

**2. SSH into Ubuntu VM and pull latest:**
```bash
git pull origin develop
```

**3. Build Docker image:**
```bash
docker build -t user-service:v1.0.0 ./backend/user-service
```

**4. Tag for JFrog:**
```bash
docker tag user-service:v1.0.0 <jfrog-url>/docker-local/user-service:v1.0.0
```

**5. Login to JFrog:**
```bash
docker login <jfrog-url>
```

**6. Push image:**
```bash
docker push <jfrog-url>/docker-local/user-service:v1.0.0
```

> Started: June 4, 2026 — 10:30 AM