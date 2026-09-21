from typing import Generator
from sqlalchemy import create_engine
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

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db() -> Generator[Session, None, None]:
    """Dependency cung cấp db session cho từng API request và tự động đóng sau khi xong"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

