from typing import Generator
import logging
from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, TimeoutError as DatabaseTimeoutError, SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.core.config import settings

# Cấu hình SSL và timeout cho MySQL Aiven Cloud
connect_args = {
    "connect_timeout": 10,
    "read_timeout": 30,
    "write_timeout": 30,
}
if settings.DB_SSL_MODE:
    connect_args["ssl"] = {"ssl_mode": settings.DB_SSL_MODE}

engine = create_engine(
    settings.SQLALCHEMY_DATABASE_URI,
    connect_args=connect_args,
    pool_pre_ping=True,      # Tự động ping (SELECT 1) để loại bỏ kết nối đứt trước khi dùng
    pool_recycle=60,         # Tái tạo kết nối sau mỗi 60 giây để chống rớt mạng do Aiven đóng socket
    pool_size=5,             # Phù hợp giới hạn kết nối của gói Aiven Cloud Free
    max_overflow=10,
    pool_timeout=30
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)

Base = declarative_base()
logger = logging.getLogger(__name__)

DATABASE_UNAVAILABLE_MESSAGE = (
    "Không kết nối được cơ sở dữ liệu. Vui lòng thử lại sau. "
    "Nếu lỗi tiếp diễn, kiểm tra kết nối mạng và DB_HOST/DB_PORT trong cấu hình backend."
)

def get_db() -> Generator[Session, None, None]:
    """Dependency cung cấp db session cho từng API request và tự động đóng sau khi xong"""
    db = SessionLocal()
    try:
        yield db
    except (OperationalError, DatabaseTimeoutError) as exc:
        # Only connectivity failures become 503; SQL/data errors must retain their original meaning.
        driver_code = exc.orig.args[0] if isinstance(exc, OperationalError) and exc.orig.args else None
        if not isinstance(exc, DatabaseTimeoutError) and driver_code not in {2002, 2003, 2006, 2013, 2055}:
            raise
        try:
            db.rollback()
        except SQLAlchemyError:
            logger.warning("Database rollback failed after a connection error")
        logger.warning("Database connection unavailable (driver code: %s)", driver_code)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=DATABASE_UNAVAILABLE_MESSAGE,
        ) from exc
    finally:
        db.close()

