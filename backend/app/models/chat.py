import enum
from sqlalchemy import Column, Integer, String, Text, Float, Enum, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base

class ChatSenderEnum(str, enum.Enum):
    user = "user"
    bot = "bot"

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    scenario_title = Column(String(150), nullable=False)
    fluency_score = Column(Float, default=0.0)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="conversations")
    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    sender = Column(
        Enum("user", "bot", name="chat_sender_enum"),
        nullable=False
    )
    message_text = Column(Text, nullable=False)
    audio_url = Column(String(500), nullable=True)
    feedback_json = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")

