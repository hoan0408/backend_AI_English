import os
import shutil
import tempfile
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.paths import RECORDINGS_DIR
from app.models.user import User
from app.models.curriculum import Lesson
from app.models.practice import PracticeSession, PronunciationResult
from app.schemas.pronunciation import (
    PronunciationAnalysisResponse,
    PracticeSessionResponse,
    PronunciationWordResult
)
from app.services import auth_service, pronunciation_service

router = APIRouter()

@router.post("/analyze", response_model=PronunciationAnalysisResponse, summary="Tải lên âm thanh & Phân tích chẩn đoán phát âm")
async def analyze_pronunciation(
    audio_file: UploadFile = File(..., description="File âm thanh giọng đọc của người dùng (.wav, .mp3, .m4a)"),
    target_text: str = Form(..., description="Câu mẫu chuẩn cần đọc"),
    lesson_id: Optional[int] = Form(None, description="ID bài học (nếu có)"),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    1. Nhận file âm thanh trực tiếp từ trình duyệt/app
    2. Sử dụng Whisper AI chuyển speech sang text (chống ảo giác, VAD lọc nhiễu)
    3. Phân tích ngữ âm từng từ (G2P IPA) & độ khớp âm vị (Xanh / Vàng / Đỏ)
    4. Đo cao độ trung bình (F0) với Librosa
    5. Lưu vào Database Aiven MySQL và trả kết quả chi tiết
    """
    # Kiểm tra lesson_id: Nếu <= 0 hoặc không tồn tại trong DB thì đặt là None để tránh lỗi khóa ngoại MySQL
    actual_lesson_id = None
    if lesson_id and lesson_id > 0:
        lesson_exists = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if lesson_exists:
            actual_lesson_id = lesson_id

    # Lưu file ghi âm của học viên vào static/audio/recordings/ để học viên có thể nghe lại bài nói của mình
    import uuid
    upload_dir = RECORDINGS_DIR
    os.makedirs(upload_dir, exist_ok=True)
    suffix = os.path.splitext(audio_file.filename)[1] if audio_file.filename else ".wav"
    rec_filename = f"user_rec_{uuid.uuid4().hex[:12]}{suffix}"
    rec_filepath = os.path.join(upload_dir, rec_filename)

    with open(rec_filepath, "wb") as f:
        shutil.copyfileobj(audio_file.file, f)

    audio_user_url = f"/static/audio/recordings/{rec_filename}"

    user_id = current_user.id if current_user else 1
    try:
        analysis = pronunciation_service.analyze_and_save_pronunciation(
            db=db,
            user_id=user_id,
            audio_path=rec_filepath,
            target_text=target_text,
            lesson_id=actual_lesson_id,
            audio_user_url=audio_user_url
        )
        return analysis
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi trong quá trình phân tích phát âm: {str(e)}"
        )

@router.get("/sessions/{session_id}", response_model=PracticeSessionResponse, summary="Xem chi tiết kết quả một phiên luyện nói")
def get_practice_session(
    session_id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    session_record = db.query(PracticeSession).filter(
        PracticeSession.id == session_id,
        PracticeSession.user_id == current_user.id
    ).first()
    
    if not session_record:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên luyện tập.")
        
    results = db.query(PronunciationResult).filter(
        PronunciationResult.session_id == session_id
    ).all()
    
    word_results = []
    for r in results:
        raw_status = r.status.value if hasattr(r.status, "value") else str(r.status)
        color = "#22c55e" if raw_status == "CORRECT" else ("#ef4444" if raw_status == "INCORRECT" else "#f59e0b")
        word_results.append(PronunciationWordResult(
            word=r.word,
            target_ipa=r.target_ipa,
            user_ipa=r.user_ipa,
            status=raw_status,
            color=color,
            error_type=r.error_type,
            audio_native_url=r.audio_native_url,
            start_time=r.start_time,
            end_time=r.end_time
        ))
        
    return PracticeSessionResponse(
        id=session_record.id,
        user_id=session_record.user_id,
        lesson_id=session_record.lesson_id,
        target_text=session_record.target_text,
        audio_user_url=session_record.audio_user_url,
        overall_score=session_record.overall_score,
        average_pitch=session_record.average_pitch,
        created_at=session_record.created_at,
        pronunciation_results=word_results
    )

@router.get("/history", response_model=List[PracticeSessionResponse], summary="Lịch sử các phiên luyện nói của học viên")
def get_practice_history(
    target_text: Optional[str] = Query(None, description="Lọc theo câu luyện tập cụ thể"),
    lesson_id: Optional[int] = Query(None, description="Lọc theo bài học"),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(PracticeSession).filter(
        PracticeSession.user_id == current_user.id
    )
    if target_text and target_text.strip():
        query = query.filter(PracticeSession.target_text == target_text.strip())
    if lesson_id:
        query = query.filter(PracticeSession.lesson_id == lesson_id)
        
    sessions = query.order_by(PracticeSession.created_at.desc()).limit(limit).all()
    
    output = []
    for s in sessions:
        output.append(PracticeSessionResponse(
            id=s.id,
            user_id=s.user_id,
            lesson_id=s.lesson_id,
            target_text=s.target_text,
            audio_user_url=s.audio_user_url,
            overall_score=s.overall_score,
            average_pitch=s.average_pitch,
            created_at=s.created_at,
            pronunciation_results=[]
        ))
    return output

