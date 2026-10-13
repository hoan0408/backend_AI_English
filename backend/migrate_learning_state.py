"""Add the learning-state table without changing existing tables or data."""
from app.core.database import engine
import app.models
from app.models.learning import LearningState

if __name__ == "__main__":
    LearningState.__table__.create(bind=engine, checkfirst=True)
    print("Learning-state table ready.")
