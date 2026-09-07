from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.api import api_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend API hệ thống học tiếng Anh tích hợp AI (Pronunciation, Writing Assessment, Roleplay Chatbot)",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Cấu hình CORS cho phép frontend kết nối (Web / Mobile)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Tích hợp Router API v1
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"Chào mừng bạn đến với {settings.PROJECT_NAME}",
        "docs": "/docs",
        "health_check": f"{settings.API_V1_STR}/health/db"
    }

