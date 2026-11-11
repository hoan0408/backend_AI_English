from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel
from app.models.flashcard import FlashcardStatusEnum

# --- FLASHCARD SCHEMAS ---
class FlashcardBase(BaseModel):
    word: str
    ipa: Optional[str] = None
    meaning: str
    hint_example: Optional[str] = None
    image_url: Optional[str] = None
    audio_url: Optional[str] = None

class FlashcardCreate(FlashcardBase):
    pass

class FlashcardResponse(FlashcardBase):
    id: int
    deck_id: int
    is_noted: bool = False
    created_at: Optional[datetime] = None
    status: Optional[str] = "LEARNING"
    has_reminder: Optional[bool] = False
    next_review_at: Optional[datetime] = None
    last_reviewed_at: Optional[datetime] = None
    box_level: Optional[int] = 1

    class Config:
        from_attributes = True

# --- FLASHCARD DECK SCHEMAS ---
class FlashcardDeckBase(BaseModel):
    title: str
    description: Optional[str] = None
    lesson_id: Optional[int] = None
    is_public: bool = True

class FlashcardDeckCreate(FlashcardDeckBase):
    pass

class FlashcardDeckResponse(FlashcardDeckBase):
    id: int
    user_id: Optional[int] = None
    total_cards: int = 0
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class FlashcardDeckDetailResponse(FlashcardDeckResponse):
    cards: List[FlashcardResponse] = []

# --- FLASHCARD PROGRESS / REVIEW SCHEMAS ---
class FlashcardNoteRequest(BaseModel):
    is_noted: bool


class FlashcardNoteResponse(BaseModel):
    flashcard_id: int
    is_noted: bool


class FlashcardReviewRequest(BaseModel):
    is_remembered: bool  # True nếu người học nhớ được, False nếu quên

class FlashcardReminderItem(BaseModel):
    card_id: int
    deck_id: int
    deck_title: Optional[str] = None
    word: str
    ipa: Optional[str] = None
    meaning: str
    hint_example: Optional[str] = None
    box_level: int = 1
    review_count: int = 0
    status: str = "LEARNING"
    due_type: str  # "TODAY" | "TOMORROW"
    due_date: str
    next_review_at: Optional[datetime] = None

class FlashcardRemindersResponse(BaseModel):
    total_due: int
    today_count: int
    tomorrow_count: int
    reminders: List[FlashcardReminderItem]

class UserFlashcardProgressResponse(BaseModel):
    id: int
    user_id: int
    flashcard_id: int
    box_level: int
    review_count: int
    next_review_at: Optional[datetime] = None
    last_reviewed_at: Optional[datetime] = None
    status: FlashcardStatusEnum
    flashcard: Optional[FlashcardResponse] = None

    class Config:
        from_attributes = True

