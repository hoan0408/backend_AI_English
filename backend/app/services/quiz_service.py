from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.quiz import Quiz, QuizQuestion, QuizAnswer, UserQuizAttempt, UserQuizDetail
from app.schemas.quiz import (
    QuizCreate,
    QuizGenerateRequest,
    QuizUpdate,
    QuizQuestionCreate,
    QuizAnswerCreate,
    QuizSubmitRequest,
    QuizResultResponse,
    QuestionResultDetail,
    QuizAttemptHistoryResponse
)

def get_quizzes(
    db: Session,
    lesson_id: Optional[int] = None,
    topic_id: Optional[int] = None
) -> List[Quiz]:
    query = db.query(Quiz)
    if lesson_id:
        query = query.filter(Quiz.lesson_id == lesson_id)
    if topic_id:
        query = query.filter(Quiz.topic_id == topic_id)
    return query.order_by(Quiz.id.asc()).all()

def get_quiz_by_id(db: Session, quiz_id: int) -> Optional[Quiz]:
    return db.query(Quiz).filter(Quiz.id == quiz_id).first()

def create_quiz(db: Session, quiz_in: QuizCreate) -> Quiz:
    lesson_id = quiz_in.lesson_id if quiz_in.lesson_id and quiz_in.lesson_id > 0 else None
    topic_id = quiz_in.topic_id if quiz_in.topic_id and quiz_in.topic_id > 0 else None

    quiz = Quiz(
        title=quiz_in.title,
        description=quiz_in.description,
        lesson_id=lesson_id,
        topic_id=topic_id,
        time_limit_minutes=quiz_in.time_limit_minutes,
        pass_score=quiz_in.pass_score
    )
    db.add(quiz)
    db.flush()

    if quiz_in.questions:
        for q_idx, q_data in enumerate(quiz_in.questions):
            order = q_data.order_index if q_data.order_index else (q_idx + 1)
            q_type = q_data.question_type.value if hasattr(q_data.question_type, 'value') else str(q_data.question_type)
            question = QuizQuestion(
                quiz_id=quiz.id,
                question_text=q_data.question_text,
                question_type=q_type,
                audio_url=q_data.audio_url,
                image_url=q_data.image_url,
                explanation=q_data.explanation,
                order_index=order
            )
            db.add(question)
            db.flush()

            if q_data.answers:
                for a_data in q_data.answers:
                    answer = QuizAnswer(
                        question_id=question.id,
                        answer_text=a_data.answer_text,
                        is_correct=a_data.is_correct
                    )
                    db.add(answer)

    db.commit()
    db.refresh(quiz)
    return quiz

def add_question_to_quiz(db: Session, quiz_id: int, question_in: QuizQuestionCreate) -> QuizQuestion:
    quiz = get_quiz_by_id(db, quiz_id)
    if not quiz:
        raise ValueError(f"Bài kiểm tra với ID {quiz_id} không tồn tại.")

    order = question_in.order_index
    if not order or order == 1:
        current_count = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz_id).count()
        order = current_count + 1

    q_type = question_in.question_type.value if hasattr(question_in.question_type, 'value') else str(question_in.question_type)
    question = QuizQuestion(
        quiz_id=quiz_id,
        question_text=question_in.question_text,
        question_type=q_type,
        audio_url=question_in.audio_url,
        image_url=question_in.image_url,
        explanation=question_in.explanation,
        order_index=order
    )
    db.add(question)
    db.flush()

    if question_in.answers:
        for a_data in question_in.answers:
            ans = QuizAnswer(
                question_id=question.id,
                answer_text=a_data.answer_text,
                is_correct=a_data.is_correct
            )
            db.add(ans)

    db.commit()
    db.refresh(question)
    return question

def update_quiz(db: Session, quiz_id: int, quiz_in: QuizUpdate) -> Optional[Quiz]:
    quiz = get_quiz_by_id(db, quiz_id)
    if not quiz:
        return None

    update_data = quiz_in.dict(exclude_unset=True)
    if "lesson_id" in update_data and update_data["lesson_id"] is not None and update_data["lesson_id"] <= 0:
        update_data["lesson_id"] = None
    if "topic_id" in update_data and update_data["topic_id"] is not None and update_data["topic_id"] <= 0:
        update_data["topic_id"] = None

    for field, value in update_data.items():
        setattr(quiz, field, value)

    db.commit()
    db.refresh(quiz)
    return quiz

def delete_quiz(db: Session, quiz_id: int) -> bool:
    quiz = get_quiz_by_id(db, quiz_id)
    if not quiz:
        return False
    db.delete(quiz)
    db.commit()
    return True

def delete_question(db: Session, question_id: int) -> bool:
    question = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not question:
        return False
    db.delete(question)
    db.commit()
    return True

def check_answer(db: Session, quiz_id: int, answer) -> QuestionResultDetail:
    """Practice feedback only: never create an attempt or update learning history."""
    question = db.query(QuizQuestion).filter(
        QuizQuestion.quiz_id == quiz_id, QuizQuestion.id == answer.question_id
    ).first()
    if not question:
        raise LookupError("Câu hỏi không thuộc bài kiểm tra này.")
    selected = None
    if question.question_type == "FILL_BLANK":
        if answer.selected_answer_id is not None or not (answer.user_input_text or '').strip():
            raise ValueError("Nhập từ hoặc cụm từ để kiểm tra đáp án.")
        selected_text = answer.user_input_text.strip()
    else:
        if answer.user_input_text is not None:
            raise ValueError("Chọn một đáp án trong câu hỏi.")
        selected = next((item for item in question.answers if item.id == answer.selected_answer_id), None)
        if selected is None:
            raise ValueError("Đáp án không thuộc câu hỏi này.")
        selected_text = selected.answer_text
    correct = next((item for item in question.answers if item.is_correct), None)
    if correct is None:
        raise ValueError("Câu hỏi chưa có đáp án chuẩn.")
    is_correct = bool(selected.is_correct) if selected else selected_text.lower() == correct.answer_text.strip().lower()
    return QuestionResultDetail(
        question_id=question.id, question_text=question.question_text,
        selected_answer_id=selected.id if selected else None, selected_answer_text=selected_text,
        correct_answer_id=correct.id, correct_answer_text=correct.answer_text,
        is_correct=is_correct, explanation=question.explanation
    )


def submit_quiz(
    db: Session,
    user_id: int,
    quiz_id: int,
    submit_data: QuizSubmitRequest
) -> QuizResultResponse:
    quiz = get_quiz_by_id(db, quiz_id)
    if not quiz:
        raise ValueError("Bài kiểm tra không tồn tại.")

    # Tạo bản đồ câu hỏi và đáp án
    questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz_id).all()
    question_map = {q.id: q for q in questions}
    total_questions = len(questions)

    # Chấm bài từng câu
    details: List[QuestionResultDetail] = []
    correct_count = 0

    user_answers_map = {a.question_id: a for a in submit_data.answers}

    attempt = UserQuizAttempt(
        user_id=user_id,
        quiz_id=quiz_id,
        time_spent_seconds=submit_data.time_spent_seconds,
        total_questions=total_questions
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    for q in questions:
        user_ans = user_answers_map.get(q.id)
        selected_id = user_ans.selected_answer_id if user_ans else None
        user_text = user_ans.user_input_text if user_ans else None

        # Tìm đáp án đúng
        correct_answer = next((ans for ans in q.answers if ans.is_correct), None)
        correct_text = correct_answer.answer_text if correct_answer else "N/A"

        # Đánh giá đúng / sai
        is_correct = False
        selected_text = None

        if selected_id:
            user_selected_obj = next((ans for ans in q.answers if ans.id == selected_id), None)
            if user_selected_obj:
                selected_text = user_selected_obj.answer_text
                is_correct = user_selected_obj.is_correct
        elif user_text and correct_answer:
            selected_text = user_text.strip()
            is_correct = (user_text.strip().lower() == correct_answer.answer_text.strip().lower())

        if is_correct:
            correct_count += 1

        # Lưu chi tiết vào bảng user_quiz_details
        detail_record = UserQuizDetail(
            attempt_id=attempt.id,
            question_id=q.id,
            selected_answer_id=selected_id,
            user_input_text=user_text,
            is_correct=is_correct
        )
        db.add(detail_record)

        details.append(QuestionResultDetail(
            question_id=q.id,
            question_text=q.question_text,
            selected_answer_id=selected_id,
            selected_answer_text=selected_text,
            correct_answer_text=correct_text,
            correct_answer_id=correct_answer.id if correct_answer else None,
            is_correct=is_correct,
            explanation=q.explanation
        ))

    # Tính điểm
    score = round((correct_count / total_questions * 100), 1) if total_questions > 0 else 0.0
    attempt.score = score
    attempt.correct_answers = correct_count
    db.commit()

    is_passed = score >= quiz.pass_score

    return QuizResultResponse(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        score=score,
        is_passed=is_passed,
        total_questions=total_questions,
        correct_answers=correct_count,
        time_spent_seconds=submit_data.time_spent_seconds,
        completed_at=attempt.completed_at,
        details=details
    )

def get_user_attempts(db: Session, user_id: int) -> List[QuizAttemptHistoryResponse]:
    attempts = (
        db.query(UserQuizAttempt)
        .filter(UserQuizAttempt.user_id == user_id)
        .order_by(UserQuizAttempt.completed_at.desc())
        .all()
    )
    history = []
    for att in attempts:
        quiz_title = att.quiz.title if att.quiz else "Bài kiểm tra"
        history.append(QuizAttemptHistoryResponse(
            id=att.id,
            quiz_id=att.quiz_id,
            quiz_title=quiz_title,
            score=att.score,
            total_questions=att.total_questions,
            correct_answers=att.correct_answers,
            time_spent_seconds=att.time_spent_seconds,
            completed_at=att.completed_at
        ))
    return history

def generate_quiz_with_ai(db: Session, req: QuizGenerateRequest) -> Quiz:
    """Tự động sinh đề thi trắc nghiệm và câu hỏi theo chủ đề bằng AI Gemini"""
    if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
        raise ValueError("Chưa cấu hình GEMINI_API_KEY để sử dụng tính năng tạo đề thi tự động.")

    import json
    from google import genai
    client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

    num_q = max(1, min(10, req.num_questions))
    prompt = f"""You are an English language assessment and curriculum design expert.
Generate an English quiz with {num_q} questions for the following topic or skill:
Topic: "{req.topic}"

Requirements:
- Each question must be multiple-choice with exactly 4 options.
- Exactly 1 option must have "is_correct": true, and 3 must have "is_correct": false.
- Include a clear explanation in Vietnamese for each question explaining why the correct choice is right.

Return ONLY a valid JSON object matching this schema:
{{
  "title": "<A concise Vietnamese quiz title e.g. Bài kiểm tra: ...>",
  "description": "<A helpful Vietnamese description of the quiz>",
  "questions": [
    {{
      "question_text": "<The question in English or Vietnamese>",
      "explanation": "<Vietnamese explanation>",
      "order_index": 1,
      "answers": [
        {{"answer_text": "<Option A>", "is_correct": false}},
        {{"answer_text": "<Option B>", "is_correct": true}},
        {{"answer_text": "<Option C>", "is_correct": false}},
        {{"answer_text": "<Option D>", "is_correct": false}}
      ]
    }}
  ]
}}"""

    quiz_data = None
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]:

        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            if res and res.text:
                quiz_data = json.loads(res.text)
                break
        except Exception:
            continue

    if not quiz_data:
        raise ValueError("Không thể sinh đề thi từ AI Gemini vào lúc này. Vui lòng thử lại sau.")

    questions_in = []
    for idx, q in enumerate(quiz_data.get("questions", [])):
        answers_in = [
            QuizAnswerCreate(
                answer_text=ans.get("answer_text", ""),
                is_correct=ans.get("is_correct", False)
            )
            for ans in q.get("answers", [])
        ]
        questions_in.append(
            QuizQuestionCreate(
                question_text=q.get("question_text", f"Câu hỏi {idx+1}"),
                explanation=q.get("explanation"),
                order_index=idx + 1,
                answers=answers_in
            )
        )

    quiz_create = QuizCreate(
        title=quiz_data.get("title", f"Bài kiểm tra: {req.topic}"),
        description=quiz_data.get("description", f"Đề thi tự động cho chủ đề {req.topic}"),
        lesson_id=req.lesson_id,
        topic_id=req.topic_id,
        time_limit_minutes=req.time_limit_minutes,
        pass_score=req.pass_score,
        questions=questions_in
    )

    return create_quiz(db, quiz_create)

