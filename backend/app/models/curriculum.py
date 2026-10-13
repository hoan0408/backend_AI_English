import enum
from sqlalchemy import Column, Integer, String, Text, Enum, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class TopicLevelEnum(str, enum.Enum):
    Beginner = "Beginner"
    Intermediate = "Intermediate"
    Advanced = "Advanced"

class LessonTypeEnum(str, enum.Enum):
    SPEAKING = "SPEAKING"
    WRITING = "WRITING"

class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(150), nullable=False)
    level = Column(
        Enum("Beginner", "Intermediate", "Advanced", name="topic_level_enum"),
        nullable=False
    )
    description = Column(Text, nullable=True)
    icon_url = Column(String(500), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    lessons = relationship("Lesson", back_populates="topic", cascade="all, delete-orphan")

class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False)
    type = Column(
        Enum("SPEAKING", "WRITING", name="lesson_type_enum"),
        nullable=False
    )
    order_index = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    topic = relationship("Topic", back_populates="lessons")
    contents = relationship("LessonContent", back_populates="lesson", cascade="all, delete-orphan")
    practice_sessions = relationship("PracticeSession", back_populates="lesson")
    writing_results = relationship("WritingResult", back_populates="lesson")

class LessonContent(Base):
    __tablename__ = "lesson_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    target_text = Column(Text, nullable=False)
    task_guidance = Column(Text, nullable=True)
    sample_text = Column(Text, nullable=True)
    ipa_guide = Column(Text, nullable=True)
    hint_translation = Column(Text, nullable=True)
    audio_url = Column(String(500), nullable=True)

    # Relationships
    lesson = relationship("Lesson", back_populates="contents")


