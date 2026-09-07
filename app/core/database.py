from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.core.config import settings

# Cấu hình SSL cho MySQL Aiven Cloud
connect_args = {}
if settings.DB_SSL_MODE:
    connect_args["ssl"] = {"ssl_mode": settings.DB_SSL_MODE}

engine = create_engine(
    settings.SQLALCHEMY_DATABASE_URI,
    connect_args=connect_args,
    pool_pre_ping=True,      # Tự động ping và kiểm tra kết nối còn sống không
    pool_recycle=300,        # Tái chế kết nối sau mỗi 5 phút để tránh timeout từ cloud
    pool_size=10,
    max_overflow=20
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

