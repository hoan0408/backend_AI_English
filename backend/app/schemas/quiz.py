from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel
from app.models.quiz import QuestionTypeEnum

# --- ANSWERS ---
class QuizAnswerBase(BaseModel):
    answer_text: str
    is_correct: bool = False

class QuizAnswerCreate(QuizAnswerBase):
    pass

class QuizAnswerResponse(BaseModel):
    id: int
    answer_text: str

    class Config:
        from_attributes = True

class QuizAnswerDetailResponse(BaseModel):
    id: int
    answer_text: str
    is_correct: bool

    class Config:
        from_attributes = True

# --- QUESTIONS ---
class QuizQuestionBase(BaseModel):
    question_text: str
    question_type: QuestionTypeEnum = QuestionTypeEnum.MULTIPLE_CHOICE
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    explanation: Optional[str] = None
    order_index: int = 1

class QuizQuestionCreate(QuizQuestionBase):
    answers: List[QuizAnswerCreate] = []

class QuizQuestionResponse(BaseModel):
    id: int
    question_text: str
    question_type: QuestionTypeEnum
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    order_index: int
    answers: List[QuizAnswerResponse] = []

    class Config:
        from_attributes = True

class QuizQuestionDetailResponse(BaseModel):
    id: int
    question_text: str
    question_type: QuestionTypeEnum
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    explanation: Optional[str] = None
    order_index: int
    answers: List[QuizAnswerDetailResponse] = []

    class Config:
        from_attributes = True

# --- QUIZ ---
class QuizBase(BaseModel):
    title: str
    description: Optional[str] = None
    lesson_id: Optional[int] = None
    topic_id: Optional[int] = None
    time_limit_minutes: Optional[int] = None
    pass_score: float = 70.0

class QuizCreate(QuizBase):
    questions: List[QuizQuestionCreate] = []

class QuizGenerateRequest(BaseModel):
    topic: str
    num_questions: int = 3
    time_limit_minutes: int = 10
    pass_score: float = 70.0
    lesson_id: Optional[int] = None
    topic_id: Optional[int] = None

class QuizUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    lesson_id: Optional[int] = None
    topic_id: Optional[int] = None
    time_limit_minutes: Optional[int] = None
    pass_score: Optional[float] = None

class QuizResponse(QuizBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class QuizDetailResponse(QuizResponse):
    questions: List[QuizQuestionResponse] = []

class QuizAdminDetailResponse(QuizResponse):
    questions: List[QuizQuestionDetailResponse] = []


# --- SUBMISSION & RESULTS ---
class QuizSubmitAnswerItem(BaseModel):
    question_id: int
    selected_answer_id: Optional[int] = None
    user_input_text: Optional[str] = None

class QuizSubmitRequest(BaseModel):
    answers: List[QuizSubmitAnswerItem]
    time_spent_seconds: int = 0

class QuestionResultDetail(BaseModel):
    question_id: int
    question_text: str
    selected_answer_id: Optional[int] = None
    selected_answer_text: Optional[str] = None
    correct_answer_text: Optional[str] = None
    correct_answer_id: Optional[int] = None
    is_correct: bool
    explanation: Optional[str] = None

class QuizResultResponse(BaseModel):
    attempt_id: int
    quiz_id: int
    score: float
    is_passed: bool
    total_questions: int
    correct_answers: int
    time_spent_seconds: int
    completed_at: Optional[datetime] = None
    details: List[QuestionResultDetail] = []

class QuizAttemptHistoryResponse(BaseModel):
    id: int
    quiz_id: int
    quiz_title: str
    score: float
    total_questions: int
    correct_answers: int
    time_spent_seconds: int
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

