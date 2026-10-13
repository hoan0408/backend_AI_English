from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.learning import LearningState
from app.models.user import User
from app.schemas.learning import LearningStatePayload
from app.services.auth_service import get_current_user

router = APIRouter()


@router.get("/me", response_model=LearningStatePayload)
def get_learning_state(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = db.get(LearningState, user.id)
    return record.state if record else LearningStatePayload()


@router.put("/me", response_model=LearningStatePayload)
def save_learning_state(payload: LearningStatePayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # This is the learner's own workspace, not a certified assessment or an unlock condition.
    record = db.get(LearningState, user.id)
    if record is None:
        record = LearningState(user_id=user.id)
        db.add(record)
    record.state = payload.model_dump()
    db.commit()
    return record.state
