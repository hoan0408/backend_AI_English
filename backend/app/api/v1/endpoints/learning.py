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
    db.query(User).filter(User.id == user.id).with_for_update().one()
    record = db.query(LearningState).filter_by(user_id=user.id).populate_existing().with_for_update().first()
    notes = (record.state or {}).get("_noted_flashcard_ids", []) if record else []
    if record is None:
        record = LearningState(user_id=user.id)
        db.add(record)
    record.state = {**payload.model_dump(), "_noted_flashcard_ids": notes}
    db.commit()
    return record.state
