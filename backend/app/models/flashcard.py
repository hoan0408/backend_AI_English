import enum
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum, UniqueConstraint, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class FlashcardStatusEnum(str, enum.Enum):
    LEARNING = "LEARNING"
    MASTERED = "MASTERED"  # Legacy database value; no longer assigned by the application.

class FlashcardDeck(Base):
    __tablename__ = "flashcard_decks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    is_public = Column(Boolean, default=True)
    total_cards = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User")
    lesson = relationship("Lesson")
    cards = relationship("Flashcard", back_populates="deck", cascade="all, delete-orphan")

class Flashcard(Base):
    __tablename__ = "flashcards"

    id = Column(Integer, primary_key=True, autoincrement=True)
    deck_id = Column(Integer, ForeignKey("flashcard_decks.id", ondelete="CASCADE"), nullable=False)
    word = Column(String(100), nullable=False)
    ipa = Column(String(100), nullable=True)
    meaning = Column(Text, nullable=False)
    hint_example = Column(Text, nullable=True)
    image_url = Column(String(500), nullable=True)
    audio_url = Column(String(500), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    deck = relationship("FlashcardDeck", back_populates="cards")
    progress_records = relationship("UserFlashcardProgress", back_populates="flashcard", cascade="all, delete-orphan")

class UserFlashcardProgress(Base):
    __tablename__ = "user_flashcard_progress"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    flashcard_id = Column(Integer, ForeignKey("flashcards.id", ondelete="CASCADE"), nullable=False)
    box_level = Column(Integer, default=1)
    review_count = Column(Integer, default=0)
    next_review_at = Column(DateTime, nullable=True)
    last_reviewed_at = Column(DateTime, nullable=True)
    status = Column(
        Enum("LEARNING", "MASTERED", name="flashcard_status_enum"),
        default="LEARNING"
    )

    __table_args__ = (
        UniqueConstraint("user_id", "flashcard_id", name="uq_user_flashcard"),
    )

    # Relationships
    user = relationship("User")
    flashcard = relationship("Flashcard", back_populates="progress_records")

