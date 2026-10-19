import os
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.paths import STATIC_DIR, RECORDINGS_DIR
from app.api.v1.api import api_router

def warm_up_ai_models():
    """Tải trước các mô hình AI lên RAM/GPU ngay khi server khởi động để triệt tiêu hoàn toàn cold-start 10s"""
    try:
        from app.core.gop_engine import get_mms_pipeline
        get_mms_pipeline()
    except Exception as e:
        print(f"[Startup Warning] Warm-up MMS_FA failed: {e}")

    try:
        from app.services.pronunciation_service import get_whisper_model
        get_whisper_model()
    except Exception as e:
        print(f"[Startup Warning] Warm-up Whisper failed: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    threading.Thread(target=warm_up_ai_models, daemon=True).start()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend API hệ thống học tiếng Anh tích hợp AI (Pronunciation, Writing Assessment, Roleplay Chatbot)",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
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

# Phục vụ file tĩnh (audio giọng mẫu bản xứ, icons...)
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(RECORDINGS_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"Chào mừng bạn đến với {settings.PROJECT_NAME}",
        "docs": "/docs",
        "health_check": f"{settings.API_V1_STR}/health/db"
    }

