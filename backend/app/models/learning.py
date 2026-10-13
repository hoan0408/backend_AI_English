from sqlalchemy import Column, Integer, ForeignKey, JSON, DateTime, func
from app.core.database import Base


class LearningState(Base):
    __tablename__ = "user_learning_states"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    state = Column(JSON, nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
