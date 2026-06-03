from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.routes.user_routes import router as user_router

# Create DB tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Shopping Platform — User Service",
    description="Handles user registration and authentication",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow React frontend (localhost:5173 in dev)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(user_router)


@app.get("/")
def root():
    return {"service": "user-service", "version": "1.0.0", "status": "running"}
