import enum
from sqlalchemy import Column, Integer, String, Text, Float, Enum, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class PronunciationStatusEnum(str, enum.Enum):
    CORRECT = "CORRECT"
    INCORRECT = "INCORRECT"
    WEAK = "WEAK"

class PracticeSession(Base):
    __tablename__ = "practice_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True)
    target_text = Column(Text, nullable=False)
    audio_user_url = Column(String(500), nullable=True)
    overall_score = Column(Float, default=0.0)
    average_pitch = Column(Float, default=0.0)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="practice_sessions")
    lesson = relationship("Lesson", back_populates="practice_sessions")
    pronunciation_results = relationship("PronunciationResult", back_populates="session", cascade="all, delete-orphan")

class PronunciationResult(Base):
    __tablename__ = "pronunciation_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("practice_sessions.id", ondelete="CASCADE"), nullable=False)
    word = Column(String(100), nullable=False)
    target_ipa = Column(String(100), nullable=True)
    user_ipa = Column(String(100), nullable=True)
    status = Column(
        Enum("CORRECT", "INCORRECT", "WEAK", name="pronunciation_status_enum"),
        nullable=False
    )
    error_type = Column(String(100), nullable=True)
    audio_native_url = Column(String(500), nullable=True)
    start_time = Column(Float, nullable=True)
    end_time = Column(Float, nullable=True)

    # Relationships
    session = relationship("PracticeSession", back_populates="pronunciation_results")

