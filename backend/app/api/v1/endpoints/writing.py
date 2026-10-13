from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.models.writing import WritingResult
from app.schemas.writing import WritingSubmitRequest, WritingResultResponse, WritingErrorDetail
from app.services import auth_service, writing_service

router = APIRouter()

def writing_metadata(record):
    data = record.errors_json if isinstance(record.errors_json, dict) else {}
    return {name: data.get(name, 'unknown' if name != 'task_feedback' else None)
            for name in ('assessment_method', 'task_type', 'task_feedback')}

@router.post("/evaluate", response_model=WritingResultResponse, summary="Chấm & Sửa lỗi bài viết (GEC & IELTS)")
def evaluate_essay(
    request: WritingSubmitRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    """
    1. Tiếp nhận bài viết của người dùng (chấp nhận `original_text` hoặc `content`)
    2. Đánh giá ngữ pháp, từ vựng, chấm điểm tổng quan & band IELTS
    3. Trả về chi tiết các lỗi, giải thích lỗi bằng tiếng Việt và phiên bản viết lại chuẩn
    4. Lưu vào cơ sở dữ liệu MySQL
    """
    text_to_eval = (request.original_text or request.content or "").strip()
    if not text_to_eval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bài viết không được để trống (nhập trường 'original_text' hoặc 'content')."
        )
    try:
        return writing_service.analyze_and_save_writing(
            db=db, user_id=current_user.id, original_text=text_to_eval,
            lesson_id=request.lesson_id, prompt=request.prompt
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/history", response_model=List[WritingResultResponse], summary="Lịch sử các bài viết đã nộp")
def get_writing_history(
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    records = db.query(WritingResult).filter(
        WritingResult.user_id == current_user.id
    ).order_by(WritingResult.created_at.desc()).limit(20).all()

    output = []
    for r in records:
        errors = []
        suggestions = []
        if isinstance(r.errors_json, dict):
            errors = [WritingErrorDetail(**e) for e in r.errors_json.get("errors", [])]
            suggestions = r.errors_json.get("vocabulary_suggestions", [])

        output.append(WritingResultResponse(
            id=r.id,
            user_id=r.user_id,
            lesson_id=r.lesson_id,
            original_text=r.original_text,
            corrected_text=r.corrected_text,
            overall_score=r.overall_score,
            estimated_band=r.estimated_band,
            **writing_metadata(r),
            errors=errors,
            vocabulary_suggestions=suggestions,
            created_at=r.created_at
        ))
    return output

@router.get("/{id}", response_model=WritingResultResponse, summary="Xem chi tiết một bài viết đã chấm")
def get_writing_detail(
    id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    record = db.query(WritingResult).filter(
        WritingResult.id == id,
        WritingResult.user_id == current_user.id
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài viết.")

    errors = []
    suggestions = []
    if isinstance(record.errors_json, dict):
        errors = [WritingErrorDetail(**e) for e in record.errors_json.get("errors", [])]
        suggestions = record.errors_json.get("vocabulary_suggestions", [])

    return WritingResultResponse(
        id=record.id,
        user_id=record.user_id,
        lesson_id=record.lesson_id,
        original_text=record.original_text,
        corrected_text=record.corrected_text,
        overall_score=record.overall_score,
        estimated_band=record.estimated_band,
        **writing_metadata(record),
        errors=errors,
        vocabulary_suggestions=suggestions,
        created_at=record.created_at
    )

