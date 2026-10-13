from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text, inspect
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, TimeoutError as DatabaseTimeoutError
from app.core.database import get_db, engine
from app.core.config import settings
from app.schemas.health import HealthResponse, DatabaseStatusResponse

router = APIRouter()

@router.get("/", response_model=HealthResponse, summary="Kiểm tra trạng thái máy chủ")
def check_api_health():
    """Kiểm tra xem FastAPI backend có đang hoạt động bình thường không."""
    return HealthResponse(
        status="healthy",
        app_name=settings.PROJECT_NAME,
        version="1.0.0"
    )

@router.get("/db", response_model=DatabaseStatusResponse, summary="Kiểm tra kết nối MySQL Database")
def check_db_health(db: Session = Depends(get_db)):
    """
    Thực hiện ping trực tiếp đến MySQL Aiven Cloud:
    - Chạy truy vấn SELECT VERSION()
    - Liệt kê các bảng hiện có trong database
    """
    try:
        # Kiểm tra phiên bản MySQL
        result = db.execute(text("SELECT VERSION();")).scalar()
        
        # Lấy danh sách các bảng
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        return DatabaseStatusResponse(
            status="connected",
            database=settings.DB_NAME,
            mysql_version=str(result),
            tables=tables,
            message="Kết nối MySQL Aiven Cloud thành công!"
        )
    except (OperationalError, DatabaseTimeoutError):
        # Let the database dependency return the same 503 used by other endpoints.
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Không kiểm tra được trạng thái cơ sở dữ liệu."
        )

