# 🏗️ System Architecture

## 🔷 High-Level Architecture
User → Frontend → Apigee → GKE → Microservices → Cloud SQL
---

## 🔷 Components

### ✅ Frontend
- React application
- Hosted externally (Vercel / Firebase)
- Calls APIs via Apigee

---

### ✅ API Gateway (Apigee)
- Routes APIs
- Handles authentication
- Provides security and monitoring

---

### ✅ Microservices (GKE)

- User Service
- Product Service (future)
- Cart Service (future)
- Payment Service (future)

Each service runs as a container in GKE.

---

### ✅ CI/CD Flow


Developer → Git → Cloud Build → Docker Image → JFrog → GKE

---

### ✅ Docker

- Each microservice has a Dockerfile
- Built using Ubuntu VM (initially)
- Later automated via Cloud Build

---

### ✅ JFrog Artifactory

- Stores Docker images
- GKE pulls images from here

---

### ✅ Database

- Phase 1 → Local DB
- Phase 2 → Cloud SQL

---

## 🔷 Key Design Principles

- Microservices-based architecture
- API-first design
- Separation of concerns
- Gradual cloud integration

---

## 🔷 Future Enhancements

- AI recommendation engine
- Vector DB integration
- Full microservices expansion