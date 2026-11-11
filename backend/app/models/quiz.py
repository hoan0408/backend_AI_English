import enum
from sqlalchemy import Column, Integer, String, Text, Boolean, Float, DateTime, ForeignKey, Enum, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class QuestionTypeEnum(str, enum.Enum):
    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    FILL_BLANK = "FILL_BLANK"
    LISTENING = "LISTENING"

class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True)
    time_limit_minutes = Column(Integer, nullable=True)
    pass_score = Column(Float, default=70.0)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    lesson = relationship("Lesson")
    topic = relationship("Topic")
    questions = relationship("QuizQuestion", back_populates="quiz", cascade="all, delete-orphan", order_by="QuizQuestion.order_index")
    attempts = relationship("UserQuizAttempt", back_populates="quiz", cascade="all, delete-orphan")

class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    question_text = Column(Text, nullable=False)
    question_type = Column(
        Enum("MULTIPLE_CHOICE", "FILL_BLANK", "LISTENING", name="question_type_enum"),
        default="MULTIPLE_CHOICE"
    )
    audio_url = Column(String(500), nullable=True)
    image_url = Column(String(500), nullable=True)
    explanation = Column(Text, nullable=True)
    order_index = Column(Integer, default=1)

    # Relationships
    quiz = relationship("Quiz", back_populates="questions")
    answers = relationship("QuizAnswer", back_populates="question", cascade="all, delete-orphan")

class QuizAnswer(Base):
    __tablename__ = "quiz_answers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    question_id = Column(Integer, ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False)
    answer_text = Column(Text, nullable=False)
    is_correct = Column(Boolean, default=False)

    # Relationships
    question = relationship("QuizQuestion", back_populates="answers")

class UserQuizAttempt(Base):
    __tablename__ = "user_quiz_attempts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    score = Column(Float, default=0.0)
    total_questions = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    time_spent_seconds = Column(Integer, default=0)
    completed_at = Column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User")
    quiz = relationship("Quiz", back_populates="attempts")
    details = relationship("UserQuizDetail", back_populates="attempt", cascade="all, delete-orphan")

    @property
    def is_passed(self) -> bool:
        threshold = self.quiz.pass_score if self.quiz and self.quiz.pass_score is not None else 70.0
        return (self.score or 0.0) >= threshold

class UserQuizDetail(Base):
    __tablename__ = "user_quiz_details"

    id = Column(Integer, primary_key=True, autoincrement=True)
    attempt_id = Column(Integer, ForeignKey("user_quiz_attempts.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False)
    selected_answer_id = Column(Integer, ForeignKey("quiz_answers.id", ondelete="SET NULL"), nullable=True)
    user_input_text = Column(Text, nullable=True)
    is_correct = Column(Boolean, default=False)

    # Relationships
    attempt = relationship("UserQuizAttempt", back_populates="details")
    question = relationship("QuizQuestion")
    selected_answer = relationship("QuizAnswer")

