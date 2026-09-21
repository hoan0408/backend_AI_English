from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class DictionaryWord(Base):
    __tablename__ = "dictionary_words"

    id = Column(Integer, primary_key=True, autoincrement=True)
    word = Column(String(100), nullable=False, index=True)
    ipa = Column(String(100), nullable=True)
    part_of_speech = Column(String(50), nullable=True)
    meaning_vi = Column(Text, nullable=False)
    definition_en = Column(Text, nullable=True)
    example_sentence = Column(Text, nullable=True)
    example_translation = Column(Text, nullable=True)
    audio_url = Column(String(500), nullable=True)
    level = Column(String(10), default="A1")
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    search_histories = relationship("UserSearchHistory", back_populates="word", cascade="all, delete-orphan")

class UserSearchHistory(Base):
    __tablename__ = "user_search_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    word_id = Column(Integer, ForeignKey("dictionary_words.id", ondelete="CASCADE"), nullable=False)
    searched_at = Column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User")
    word = relationship("DictionaryWord", back_populates="search_histories")

