from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.schemas.progress import UserProgressDashboardResponse
from app.services import auth_service, progress_service

router = APIRouter()

@router.get("/dashboard", response_model=UserProgressDashboardResponse, summary="Dashboard theo dõi tiến độ và thành tích học viên")
def get_student_dashboard(
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Báo cáo tổng quan:
    - Kỹ năng Nói: tổng số phiên, điểm trung bình, cao độ F0
    - Kỹ năng Viết: tổng số bài luận, điểm trung bình, band IELTS dự kiến
    - Trợ lý Chat: tổng số lượt hội thoại, điểm lưu loát (fluency)
    - Dòng sự kiện hoạt động gần nhất
    """
    user = current_user or db.query(User).first()
    if not user:
        raise HTTPException(status_code=404, detail="Chưa có học viên nào trong hệ thống.")
    return progress_service.get_user_dashboard(db, user)


