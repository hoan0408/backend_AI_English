from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.schemas.quiz import (
    QuizCreate,
    QuizGenerateRequest,
    QuizUpdate,
    QuizResponse,
    QuizDetailResponse,
    QuizAdminDetailResponse,
    QuizQuestionCreate,
    QuizQuestionDetailResponse,
    QuizSubmitRequest,
    QuizSubmitAnswerItem,
    QuestionResultDetail,
    QuizResultResponse,
    QuizAttemptHistoryResponse
)
from app.services import auth_service, quiz_service

router = APIRouter()

@router.get("", response_model=List[QuizResponse], summary="Lấy danh sách các bài kiểm tra")
def list_quizzes(
    lesson_id: Optional[int] = Query(None, description="Lọc bài kiểm tra theo bài học"),
    topic_id: Optional[int] = Query(None, description="Lọc bài kiểm tra theo chủ đề"),
    db: Session = Depends(get_db)
):
    return quiz_service.get_quizzes(db, lesson_id=lesson_id, topic_id=topic_id)

@router.post("", response_model=QuizAdminDetailResponse, status_code=status.HTTP_201_CREATED, summary="Tạo bài kiểm tra mới (kèm câu hỏi & đáp án)")
def create_quiz(
    quiz_in: QuizCreate,
    db: Session = Depends(get_db)
):
    """
    Tạo bài kiểm tra mới.
    Hỗ trợ tạo đề thi rỗng hoặc tạo trọn gói kèm danh sách câu hỏi (`questions`) và đáp án (`answers`).
    """
    return quiz_service.create_quiz(db=db, quiz_in=quiz_in)

@router.post("/generate", response_model=QuizAdminDetailResponse, status_code=status.HTTP_201_CREATED, summary="Tự động tạo bài kiểm tra bằng AI Gemini")
def generate_quiz_ai(
    req: QuizGenerateRequest,
    db: Session = Depends(get_db)
):
    """
    Sử dụng AI Gemini để tự động tạo một bài kiểm tra hoàn chỉnh theo chủ đề:
    - Tự động sinh câu hỏi trắc nghiệm kèm 4 lựa chọn
    - Tự động gán đáp án đúng và giải thích cặn kẽ bằng tiếng Việt
    - Lưu trực tiếp vào CSDL và trả về đề thi hoàn chỉnh
    """
    try:
        return quiz_service.generate_quiz_with_ai(db=db, req=req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo đề thi qua AI: {str(e)}")

@router.get("/history/my", response_model=List[QuizAttemptHistoryResponse], summary="Lấy lịch sử các lần làm bài kiểm tra của học viên")
def get_my_quiz_history(
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else 1
    return quiz_service.get_user_attempts(db, user_id=user_id)


@router.delete("/questions/{question_id}", summary="Xóa một câu hỏi cụ thể")
def delete_question(
    question_id: int,
    db: Session = Depends(get_db)
):
    """
    Xóa một câu hỏi khỏi bài kiểm tra. Tự động xóa tất cả các đáp án liên quan.
    """
    success = quiz_service.delete_question(db, question_id=question_id)
    if not success:
        raise HTTPException(status_code=404, detail="Không tìm thấy câu hỏi để xóa.")
    return {"message": "Đã xóa câu hỏi thành công.", "question_id": question_id}

@router.get("/{quiz_id}", response_model=QuizDetailResponse, summary="Lấy chi tiết đề thi và câu hỏi để bắt đầu làm bài (ẩn đáp án đúng)")
def get_quiz_detail(
    quiz_id: int,
    db: Session = Depends(get_db)
):
    """
    Lấy đề thi cho học viên làm bài: danh sách các câu hỏi và lựa chọn đáp án (ẩn trường `is_correct` để chống gian lận).
    """
    quiz = quiz_service.get_quiz_by_id(db, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
    return quiz

@router.get("/{quiz_id}/admin", response_model=QuizAdminDetailResponse, summary="Lấy toàn bộ chi tiết đề thi dành cho giáo viên/quản trị (hiện đáp án đúng & giải thích)")
def get_quiz_admin_detail(
    quiz_id: int,
    db: Session = Depends(get_db)
):
    """
    Dành cho người tạo đề hoặc xem đáp án: Trả về đầy đủ câu hỏi, danh sách đáp án kèm cờ `is_correct` và lời giải thích (`explanation`).
    """
    quiz = quiz_service.get_quiz_by_id(db, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
    return quiz

@router.put("/{quiz_id}", response_model=QuizResponse, summary="Cập nhật thông tin bài kiểm tra")
def update_quiz(
    quiz_id: int,
    quiz_in: QuizUpdate,
    db: Session = Depends(get_db)
):
    """
    Cập nhật tiêu đề, mô tả, thời gian làm bài, điểm đậu, bài học hoặc chủ đề liên kết.
    """
    updated_quiz = quiz_service.update_quiz(db, quiz_id=quiz_id, quiz_in=quiz_in)
    if not updated_quiz:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra để cập nhật.")
    return updated_quiz

@router.delete("/{quiz_id}", summary="Xóa bài kiểm tra")
def delete_quiz(
    quiz_id: int,
    db: Session = Depends(get_db)
):
    """
    Xóa một bài kiểm tra cùng toàn bộ câu hỏi và đáp án của bài kiểm tra đó.
    """
    success = quiz_service.delete_quiz(db, quiz_id=quiz_id)
    if not success:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra để xóa.")
    return {"message": "Đã xóa bài kiểm tra thành công.", "quiz_id": quiz_id}

@router.post("/{quiz_id}/questions", response_model=QuizQuestionDetailResponse, status_code=status.HTTP_201_CREATED, summary="Thêm câu hỏi mới vào bài kiểm tra")
def add_question(
    quiz_id: int,
    question_in: QuizQuestionCreate,
    db: Session = Depends(get_db)
):
    """
    Thêm một câu hỏi và các lựa chọn đáp án vào bài kiểm tra đã có.
    """
    try:
        return quiz_service.add_question_to_quiz(db=db, quiz_id=quiz_id, question_in=question_in)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi thêm câu hỏi: {str(e)}")

@router.post("/{quiz_id}/check", response_model=QuestionResultDetail, summary="Kiểm tra một câu khi luyện tập, không lưu lần làm bài")
def check_answer(
    quiz_id: int,
    answer: QuizSubmitAnswerItem,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return quiz_service.check_answer(db, quiz_id, answer)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{quiz_id}/submit", response_model=QuizResultResponse, summary="Nộp bài kiểm tra và nhận kết quả chấm điểm tức thì")
def submit_quiz(
    quiz_id: int,
    submit_in: QuizSubmitRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Tự động chấm điểm trắc nghiệm & điền từ:
    - Tính điểm thang 100
    - Đánh giá Đạt (Pass) hay Chưa đạt theo pass_score
    - Trả về chi tiết câu nào đúng, câu nào sai, đáp án chuẩn và lời giải thích (explanation)
    - Lưu lịch sử vào bảng user_quiz_attempts
    """
    try:
        user_id = current_user.id if current_user else 1
        result = quiz_service.submit_quiz(
            db=db,
            user_id=user_id,
            quiz_id=quiz_id,
            submit_data=submit_in
        )
        return result

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi chấm bài kiểm tra: {str(e)}")

