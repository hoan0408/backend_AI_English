from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, UserUpdateLevel, Token, UserPreferencesUpdate, UserPreferencesResponse
from app.models.learning import LearningState
from app.schemas.learning import LearningStatePayload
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

from fastapi import Request

@router.post("/login", response_model=Token, summary="Đăng nhập tài khoản (Hỗ trợ cả JSON và Swagger Form)")
async def login(
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Đăng nhập linh hoạt:
    - Hỗ trợ JSON Body: {"email": "...", "password": "..."} cho Frontend/App
    - Hỗ trợ Form Data: username=...&password=... cho nút Authorize trên Swagger UI
    """
    content_type = request.headers.get("content-type", "")
    email = ""
    password = ""

    if "application/json" in content_type:
        try:
            body = await request.json()
            email = body.get("email") or body.get("username", "")
            password = body.get("password", "")
        except Exception:
            pass
    else:
        try:
            form = await request.form()
            email = form.get("username") or form.get("email", "")
            password = form.get("password", "")
        except Exception:
            pass

    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng cung cấp đầy đủ email/username và mật khẩu."
        )

    user = auth_service.authenticate_user(db, email, password)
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


@router.put("/preferences", response_model=UserPreferencesResponse, summary="Lưu thông tin cá nhân và cài đặt học tập")
def update_preferences(
    preferences: UserPreferencesUpdate,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    db.query(User).filter(User.id == current_user.id).with_for_update().one()
    record = db.query(LearningState).filter_by(user_id=current_user.id).populate_existing().with_for_update().first()
    state = dict(record.state) if record else LearningStatePayload().model_dump()
    state.update(goal=preferences.goal, daily_minutes=preferences.daily_minutes, onboarded=True)
    if record is None:
        record = LearningState(user_id=current_user.id)
        db.add(record)
    record.state = state
    current_user.full_name = preferences.full_name
    current_user.target_level = preferences.target_level
    # Save both tables in the same transaction without replacing progress or drafts.
    db.commit()
    db.refresh(current_user)
    return UserPreferencesResponse(
        user=UserResponse.model_validate(current_user),
        goal=preferences.goal,
        daily_minutes=preferences.daily_minutes
    )

