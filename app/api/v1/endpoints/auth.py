from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, UserUpdateLevel, Token
from app.services import auth_service

router = APIRouter()

@router.post("/register", response_model=Token, summary="Đăng ký tài khoản học viên mới")
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Đăng ký tài khoản và tự động tạo Access Token đăng nhập"""
    user = auth_service.create_user(db, user_in)
    access_token = create_access_token(subject=user.id)
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )

@router.post("/login", response_model=Token, summary="Đăng nhập tài khoản (JSON hoặc Swagger Form)")
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    """Đăng nhập bằng Email và Password nhận JWT Access Token"""
    user = auth_service.authenticate_user(db, login_data.email, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(subject=user.id)
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )

@router.post("/token", response_model=Token, summary="Đăng nhập chuẩn OAuth2 Form (cho Swagger UI)")
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Hỗ trợ nút Authorize trực tiếp trên giao diện Swagger UI"""
    user = auth_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(subject=user.id)
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )

@router.get("/me", response_model=UserResponse, summary="Lấy thông tin tài khoản hiện tại")
def get_current_user_profile(
    current_user: User = Depends(auth_service.get_current_user)
):
    return current_user

@router.put("/target-level", response_model=UserResponse, summary="Cập nhật trình độ mục tiêu của học viên")
def update_target_level(
    level_in: UserUpdateLevel,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    current_user.target_level = level_in.target_level
    db.commit()
    db.refresh(current_user)
    return current_user

